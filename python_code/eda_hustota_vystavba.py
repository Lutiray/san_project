# %% [markdown]
# TITLE

# %%
import json
import os
import warnings

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
import statsmodels.api as sm
import statsmodels.formula.api as smf
from IPython.display import display
from matplotlib.collections import PatchCollection
from matplotlib.colors import LinearSegmentedColormap, LogNorm, Normalize
from matplotlib.patches import Polygon
from scipy import stats
from scipy.cluster.hierarchy import dendrogram, fcluster, linkage
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import adjusted_rand_score, silhouette_score
from statsmodels.stats.diagnostic import het_breuschpagan

# summary() u malého vzorku varuje kvůli testu špičatosti, ten nepoužíváme
warnings.filterwarnings("ignore", message=".*kurtosistest.*")

# notebook leží v report/, cesty ale počítáme od kořene projektu
if not os.path.isdir("data"):
    os.chdir("..")
os.makedirs("report/figures", exist_ok=True)

# nastavení grafů
MODRA = "#1f77b4"    # barvy jako v ostatních obrázcích reportu
CERVENA = "#d62728"  # Praha
ZELENA = "#008300"
RUZOVA = "#e87ba4"
SEDA = "#52514e"
SVETLE_SEDA = "#898781"
skala_mapa = LinearSegmentedColormap.from_list("mapa", ["#cde2fb", "#6da7ec", "#2a78d6", "#0d366b"])
skala_korelace = LinearSegmentedColormap.from_list("korelace", ["#d62728", "#f0efec", "#1f77b4"])

plt.rcParams["figure.dpi"] = 110
plt.rcParams["savefig.dpi"] = 200
plt.rcParams["savefig.bbox"] = "tight"
plt.rcParams["axes.spines.top"] = False
plt.rcParams["axes.spines.right"] = False
plt.rcParams["axes.grid"] = True
plt.rcParams["grid.color"] = "#e8e7e3"
plt.rcParams["axes.axisbelow"] = True

NAZVY = {
    "CZ010": "Praha",
    "CZ020": "Středočeský",
    "CZ031": "Jihočeský",
    "CZ032": "Plzeňský",
    "CZ041": "Karlovarský",
    "CZ042": "Ústecký",
    "CZ051": "Liberecký",
    "CZ052": "Královéhradecký",
    "CZ053": "Pardubický",
    "CZ063": "Vysočina",
    "CZ064": "Jihomoravský",
    "CZ071": "Olomoucký",
    "CZ072": "Zlínský",
    "CZ080": "Moravskoslezský",
}

# popisky os v grafech
POPISKY = {
    "cena_m2": "cena bytu (Kč/m²)",
    "mzda": "průměrná mzda (Kč)",
    "dostupnost": "dostupnost (roční mzdy za 70 m²)",
    "hustota": "hustota (obyv./km²)",
    "vystavba_1000": "dokončené byty na 1000 obyv.",
    "zahajene_1000": "zahájené byty na 1000 obyv.",
}


def uloz(nazev):
    plt.savefig(f"report/figures/{nazev}.png")
    plt.show()


def p_text(p):
    if p < 0.001:
        return "<0,001"
    return f"{p:.3f}".replace(".", ",")


# %% [markdown]
# DATA

# %%
# společná data z části A
df = pd.read_csv("data/master.csv")
df["kraj"] = df["kraj_kod"].map(NAZVY)

# odvozené ukazatele
df["hustota"] = df["obyv"] / df["plocha_km2"]
df["vystavba_1000"] = df["dokonc_byty"] / df["obyv"] * 1000
df["zahajene_1000"] = df["zahaj_byty"] / df["obyv"] * 1000
df["dostupnost"] = df["cena_m2"] * 70 / (df["mzda"] * 12)
df["prenoc_na_obyv"] = df["prenocovani"] / df["obyv"]

PROMENNE = ["cena_m2", "mzda", "dostupnost", "hustota", "vystavba_1000", "zahajene_1000",
            "nezam", "prenoc_na_obyv"]
ROKY = sorted(df["rok"].unique())

# kontrola, že každý kraj je v každém roce právě jednou
assert len(df) == 14 * len(ROKY)
assert not df.duplicated(["kraj_kod", "rok"]).any()

print(f"Zdroj dat: master.csv (část A), roky {ROKY[0]}-{ROKY[-1]}")
chybi = df[PROMENNE].isna().sum()
print("Chybějící hodnoty:", chybi[chybi > 0].to_dict())

# rok 2025 se všemi kraji a bez Prahy, budeme je porovnávat v celé kapitole
d25 = df[df["rok"] == 2025].set_index("kraj")
bez_prahy = d25.drop("Praha")
vzorky = {"14 krajů": d25, "bez Prahy": bez_prahy}

# %% [markdown]
# EDA1

# %%
display(d25[["obyv", "plocha_km2", "dokonc_byty", "zahaj_byty"] + PROMENNE].round(2))

print("Rozdíly mezi kraji v roce 2025")
popis = d25[PROMENNE].agg(["mean", "median", "std", "min", "max"]).T
popis["var. koef. (%)"] = popis["std"] / popis["mean"] * 100
display(popis.round(2))

print("Bez Prahy")
display(bez_prahy[PROMENNE].agg(["mean", "median", "std"]).T.round(2))

print("Jednotlivé kraje v čase: průměr, medián a směrodatná odchylka za dostupné roky")
sloupce = ["cena_m2", "mzda", "dostupnost", "vystavba_1000", "zahajene_1000"]
display(df.groupby("kraj")[sloupce].agg(["mean", "median", "std"]).round(1))

# %% [markdown]
# MAPY

# %%
# hranice krajů, některé kraje se skládají z více částí
with open("data/raw/kraje.geojson", encoding="utf-8") as f:
    geo = json.load(f)

obrysy = {}
for kraj in geo["features"]:
    kod = kraj["properties"]["nutslau"]
    souradnice = kraj["geometry"]["coordinates"]
    if kraj["geometry"]["type"] == "Polygon":
        souradnice = [souradnice]
    # první prvek je vnější hranice, díry nepotřebujeme
    obrysy[kod] = [np.array(cast[0]) for cast in souradnice]


def mapa(ax, hodnoty, titulek, log=False, desetinna=1):
    if log:
        norm = LogNorm(hodnoty.min(), hodnoty.max())
    else:
        norm = Normalize(hodnoty.min(), hodnoty.max())

    # Prahu kreslíme až nakonec, protože leží uvnitř Středočeského kraje
    kody = [kod for kod in obrysy if kod != "CZ010"] + ["CZ010"]
    for kod in kody:
        hodnota = hodnoty[NAZVY[kod]]
        plochy = [Polygon(cast) for cast in obrysy[kod]]
        ax.add_collection(PatchCollection(plochy, facecolor=skala_mapa(norm(hodnota)),
                                          edgecolor="white", linewidth=1.2))

        # číslo dáme doprostřed největší části kraje
        nejvetsi = max(obrysy[kod], key=len)
        x, y = (nejvetsi.max(axis=0) + nejvetsi.min(axis=0)) / 2
        if kod == "CZ020":  # aby se nekrylo s Prahou
            y -= 38000
        if kod == "CZ071":  # jinak by číslo leželo na hranici
            x -= 9000
            y += 12000
        barva = "white" if norm(hodnota) > 0.45 else "#0b0b0b"
        ax.text(x, y, f"{hodnota:.{desetinna}f}", ha="center", va="center", fontsize=7, color=barva)

    ax.autoscale_view()
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title(titulek, fontsize=10)


fig, axs = plt.subplots(3, 2, figsize=(11, 10))
mapa(axs[0, 0], d25["hustota"], "Hustota zalidnění (obyv./km², log. škála)", log=True, desetinna=0)
mapa(axs[0, 1], d25["cena_m2"] / 1000, "Cena bytu (tis. Kč/m²)", desetinna=0)
mapa(axs[1, 0], d25["vystavba_1000"], "Dokončené byty na 1000 obyvatel")
mapa(axs[1, 1], d25["zahajene_1000"], "Zahájené byty na 1000 obyvatel")
mapa(axs[2, 0], d25["mzda"] / 1000, "Průměrná hrubá mzda (tis. Kč)")
mapa(axs[2, 1], d25["dostupnost"], "Dostupnost: roční mzdy na byt 70 m²")
fig.suptitle("Kraje ČR v roce 2025 (tmavší = vyšší hodnota)")
plt.tight_layout()
uloz("mapy_kraju_2025")

# %% [markdown]
# CAS

# %%
# kraje seřadíme podle průměrné výstavby
prumerna_vystavba = df.groupby("kraj")["vystavba_1000"].mean().sort_values(ascending=False)

# celá ČR pro srovnání
cr = df.groupby("rok")[["dokonc_byty", "obyv"]].sum()
cr["vystavba_1000"] = cr["dokonc_byty"] / cr["obyv"] * 1000

fig, axs = plt.subplots(3, 5, figsize=(13, 7), sharex=True, sharey=True)
axs = axs.flatten()
for ax, kraj in zip(axs, prumerna_vystavba.index):
    data = df[df["kraj"] == kraj]
    ax.plot(cr.index, cr["vystavba_1000"], color="#a5a49f", lw=1.5, label="ČR")
    ax.plot(data["rok"], data["vystavba_1000"], color=MODRA, lw=2, label="dokončené")
    ax.plot(data["rok"], data["zahajene_1000"], color=ZELENA, lw=2, ls="--", label="zahájené")
    ax.set_title(kraj, fontsize=9)
    ax.set_xticks([2019, 2022, 2025])

# krajů je 14, do posledního políčka dáme legendu
cary, nazvy_car = axs[0].get_legend_handles_labels()
axs[-1].axis("off")
axs[-1].legend(cary, nazvy_car, loc="center", frameon=False,
               title="byty na 1000 obyv.\n(ČR = dokončené)")
plt.tight_layout()
uloz("vystavba_v_case")

# %% [markdown]
# KORELACE

# %%
fig, axs = plt.subplots(1, 2, figsize=(15, 6.2))
sns.heatmap(d25[PROMENNE].corr("spearman"), ax=axs[0], annot=True, fmt=".2f", cmap=skala_korelace,
            vmin=-1, vmax=1, square=True, linewidths=1, cbar=False)
axs[0].set_title("Všech 14 krajů (Spearman, 2025)")
axs[0].grid(False)
sns.heatmap(bez_prahy[PROMENNE].corr("spearman"), ax=axs[1], annot=True, fmt=".2f", cmap=skala_korelace,
            vmin=-1, vmax=1, square=True, linewidths=1, yticklabels=False)
axs[1].set_title("Bez Prahy (Spearman, 2025)")
axs[1].grid(False)
plt.tight_layout()
uloz("korelacni_matice")

# pro srovnání i Pearson
print("Pearsonovy korelace, všech 14 krajů")
display(d25[PROMENNE].corr().round(2))
print("Pearsonovy korelace, bez Prahy")
display(bez_prahy[PROMENNE].corr().round(2))


# %%
def bodovy_graf(ax, x, y, kraje, log_x=False, posuny=None):
    """Bodový graf za rok 2025, popíše jen vybrané kraje. Posuny jsou ruční úpravy popisků."""
    if posuny is None:
        posuny = {}
    barvy = [CERVENA if kraj == "Praha" else MODRA for kraj in d25.index]
    ax.scatter(d25[x], d25[y], s=55, c=barvy, edgecolor="white", zorder=3)
    for kraj in kraje:
        ax.annotate(kraj, (d25.loc[kraj, x], d25.loc[kraj, y]), xytext=posuny.get(kraj, (4, 3)),
                    textcoords="offset points", fontsize=7, color=SEDA)
    ax.set_xlabel(POPISKY[x])
    ax.set_ylabel(POPISKY[y])
    if log_x:
        ax.set_xscale("log")
        ax.set_xlabel(POPISKY[x] + " – log. škála")


# ostatní kraje jsou blízko u sebe (kolem 55-60 tis. Kč) a popisky by se překrývaly
odlehle = ["Praha", "Středočeský", "Plzeňský", "Karlovarský", "Ústecký", "Jihomoravský", "Moravskoslezský"]

fig, axs = plt.subplots(2, 2, figsize=(13, 10))
bodovy_graf(axs[0, 0], "mzda", "cena_m2", odlehle)
bodovy_graf(axs[0, 1], "hustota", "cena_m2", odlehle, log_x=True)
bodovy_graf(axs[1, 0], "hustota", "dostupnost", odlehle, log_x=True)
bodovy_graf(axs[1, 1], "vystavba_1000", "cena_m2", odlehle)
plt.tight_layout()
uloz("scatter_ceny")

# %% [markdown]
# Q2

# %%
# korelace hustoty s výstavbou pro různé výběry krajů a pro průměr všech let
prumer = df.groupby("kraj")[["hustota", "vystavba_1000", "zahajene_1000"]].mean()
vzorky_korelace = {
    "2025, 14 krajů": d25,
    "2025, bez Prahy": bez_prahy,
    "2025, bez Prahy a Středočeského": d25.drop(["Praha", "Středočeský"]),
    "průměr 2019–2025, 14 krajů": prumer,
    "průměr 2019–2025, bez Prahy": prumer.drop("Praha"),
}

radky = []
for nazev, data in vzorky_korelace.items():
    for y in ["vystavba_1000", "zahajene_1000"]:
        r, p_r = stats.pearsonr(np.log10(data["hustota"]), data[y])
        rho, p_rho = stats.spearmanr(data["hustota"], data[y])
        radky.append({"vzorek": nazev, "závislá": y, "n": len(data),
                      "Pearson r (log hustota)": r, "p": p_r,
                      "Spearman ρ": rho, "p (ρ)": p_rho})
display(pd.DataFrame(radky).set_index(["vzorek", "závislá"]).round(3))


def regresni_primka(ax, data, y, styl, popisek):
    model = smf.ols(f"{y} ~ np.log10(hustota)", data).fit()
    osa_x = pd.DataFrame({"hustota": np.geomspace(data["hustota"].min(), data["hustota"].max(), 100)})
    ax.plot(osa_x["hustota"], model.predict(osa_x), styl, color=SEDA, lw=1.5, label=popisek)


# ruční posuny popisků, aby se nepřekrývaly
posuny_dokoncene = {"Liberecký": (7, -3), "Pardubický": (-52, 0), "Královéhradecký": (-70, -6),
                    "Praha": (-26, 5)}
posuny_zahajene = {"Plzeňský": (-39, -2), "Vysočina": (-14, -13), "Karlovarský": (-30, 12),
                   "Praha": (-26, 5)}

fig, axs = plt.subplots(1, 2, figsize=(13, 5), sharey=True)
bodovy_graf(axs[0], "hustota", "vystavba_1000", d25.index, log_x=True, posuny=posuny_dokoncene)
regresni_primka(axs[0], d25, "vystavba_1000", "-", "všechny kraje")
regresni_primka(axs[0], bez_prahy, "vystavba_1000", "--", "bez Prahy")
axs[0].legend(frameon=False)
bodovy_graf(axs[1], "hustota", "zahajene_1000", d25.index, log_x=True, posuny=posuny_zahajene)
regresni_primka(axs[1], d25, "zahajene_1000", "-", "všechny kraje")
regresni_primka(axs[1], bez_prahy, "zahajene_1000", "--", "bez Prahy")
axs[1].legend(frameon=False)
plt.tight_layout()
uloz("q2_hustota_vystavba")

# %%
print("Hustota × dostupnost (2025)")
for nazev, data in vzorky.items():
    rho, p = stats.spearmanr(data["hustota"], data["dostupnost"])
    print(f"  {nazev}: Spearman ρ = {rho:+.2f} (p = {p_text(p)})")

# %%
# regrese pro obě závislé proměnné, s Prahou i bez ní, hustota lineárně i logaritmovaná
klice = []
radky = []
for y in ["vystavba_1000", "zahajene_1000"]:
    for nazev, data in vzorky.items():
        for x in ["hustota", "np.log10(hustota)"]:
            model = smf.ols(f"{y} ~ {x}", data).fit()
            interval = model.conf_int().iloc[1]
            cook = pd.Series(model.get_influence().cooks_distance[0], index=data.index)
            klice.append((y, nazev, x))
            radky.append({
                "koef.": model.params.iloc[1],
                "95% IS dolní": interval[0],
                "95% IS horní": interval[1],
                "p": model.pvalues.iloc[1],
                "R²": model.rsquared,
                "adj. R²": model.rsquared_adj,
                "AIC": model.aic,
                "Shapiro p": stats.shapiro(model.resid).pvalue,
                "Breusch–Pagan p": het_breuschpagan(model.resid, model.model.exog)[1],
                "max Cook": cook.max(),
                "nejvlivnější": cook.idxmax(),
            })
display(pd.DataFrame(radky, index=pd.MultiIndex.from_tuples(klice)).round(4))

# %%
# podrobněji hlavní model: dokončené byty, log hustoty, všech 14 krajů
model = smf.ols("vystavba_1000 ~ np.log10(hustota)", d25).fit()
print(model.summary())

fig, axs = plt.subplots(1, 3, figsize=(14, 4))

axs[0].scatter(model.fittedvalues, model.resid, color=MODRA)
axs[0].axhline(0, color=SEDA, lw=1)
axs[0].set_title("Rezidua vs. vyrovnané hodnoty")
axs[0].set_xlabel("vyrovnaná hodnota")
axs[0].set_ylabel("reziduum")
# popíšeme tři kraje s největším reziduem
for kraj in model.resid.abs().nlargest(3).index:
    axs[0].annotate(kraj, (model.fittedvalues[kraj], model.resid[kraj]), fontsize=7)

sm.qqplot(model.resid, line="s", ax=axs[1], markerfacecolor=MODRA, markeredgecolor=MODRA)
axs[1].set_title("Q–Q graf reziduí")
axs[1].set_xlabel("teoretické kvantily")
axs[1].set_ylabel("kvantily reziduí")

cook = pd.Series(model.get_influence().cooks_distance[0], index=d25.index).sort_values()
axs[2].barh(cook.index, cook, color=MODRA)
axs[2].axvline(4 / len(d25), color=SEDA, ls="--", lw=1)
axs[2].set_title("Cookova vzdálenost (čára = 4/n)")
axs[2].tick_params(axis="y", labelsize=7)
plt.tight_layout()
uloz("q2_diagnostika")

# robustní regrese (Huber) pro kontrolu vlivu odlehlých krajů
for y in ["vystavba_1000", "zahajene_1000"]:
    for nazev, data in vzorky.items():
        rlm = smf.rlm(f"{y} ~ np.log10(hustota)", data).fit()
        print(f"RLM {y}, {nazev}: koef. = {rlm.params.iloc[1]:.2f}, p = {p_text(rlm.pvalues.iloc[1])}")

# %%
# jak moc se korelace změní, když vynecháme vždy jeden kraj
for y in ["vystavba_1000", "zahajene_1000"]:
    korelace = []
    for kraj in d25.index:
        data = d25.drop(kraj)
        rho, p = stats.spearmanr(data["hustota"], data[y])
        korelace.append(rho)
    print(f"Vynechání po jednom kraji, {y}: Spearman ρ od {min(korelace):+.2f} do {max(korelace):+.2f}")

# %% [markdown]
# Q3

# %%
# pořadí krajů, 1 = nejvyšší hodnota
poradi = pd.DataFrame()
poradi["hustota"] = d25["hustota"].rank(ascending=False).astype(int)
poradi["dokončené / 1000"] = d25["vystavba_1000"].rank(ascending=False).astype(int)
poradi["zahájené / 1000"] = d25["zahajene_1000"].rank(ascending=False).astype(int)
poradi["rozdíl (hustota − dokončené)"] = poradi["hustota"] - poradi["dokončené / 1000"]
display(poradi.sort_values("hustota"))

for nazev, data in vzorky.items():
    for y in ["vystavba_1000", "zahajene_1000"]:
        rho, p_rho = stats.spearmanr(data["hustota"], data[y])
        tau, p_tau = stats.kendalltau(data["hustota"], data[y])
        print(f"{nazev:10s} {y:14s} Spearman ρ = {rho:+.2f} (p = {p_text(p_rho)}), "
              f"Kendall τ = {tau:+.2f} (p = {p_text(p_tau)})")

# totéž pro každý rok zvlášť
radky = []
for rok in ROKY:
    data = df[df["rok"] == rok]
    data_bez = data[data["kraj"] != "Praha"]
    radek = {}
    for y in ["vystavba_1000", "zahajene_1000"]:
        radek[y] = stats.spearmanr(data["hustota"], data[y])[0]
        radek[y + ", bez Prahy"] = stats.spearmanr(data_bez["hustota"], data_bez[y])[0]
    radky.append(radek)
print("Spearmanova korelace s hustotou po jednotlivých letech")
display(pd.DataFrame(radky, index=ROKY).round(2))

# %% [markdown]
# SHLUKY

# %%
ZNAKY = ["log_hustota", "vystavba_1000", "zahajene_1000"]


def standardizuj(data):
    X = data.copy()
    X["log_hustota"] = np.log10(X["hustota"])
    X = X[ZNAKY]
    return (X - X.mean()) / X.std()


def shlukuj(data, k):
    """Wardovo hierarchické shlukování, vrátí číslo shluku pro každý kraj."""
    strom = linkage(standardizuj(data), "ward")
    return pd.Series(fcluster(strom, k, "maxclust"), index=data.index)


# kolik shluků zvolit
for nazev, data in vzorky.items():
    X = standardizuj(data)
    for k in range(2, 6):
        ward = shlukuj(data, k)
        kmeans = KMeans(k, n_init=50, random_state=1).fit_predict(X)
        velikosti = sorted(ward.value_counts(), reverse=True)
        print(f"{nazev:10s} k={k}: silhouette Ward = {silhouette_score(X, ward):.2f}, "
              f"k-means = {silhouette_score(X, kmeans):.2f}, "
              f"shoda (ARI) = {adjusted_rand_score(ward, kmeans):.2f}, velikosti = {velikosti}")

# %%
# dál pracujeme se třemi shluky
shluky = shlukuj(d25, 3)
shluky_bez = shlukuj(bez_prahy, 3)

fig, ax = plt.subplots(figsize=(8, 5))
dendrogram(linkage(standardizuj(d25), "ward"), labels=list(d25.index), ax=ax, orientation="right",
           color_threshold=0, above_threshold_color=SEDA)
ax.set_title("Hierarchické shlukování (Ward), 14 krajů")
ax.grid(False)
uloz("q3_dendrogram")


def graf_pca(ax, data, cisla_shluku, nazev, posuny):
    X = standardizuj(data)
    pca = PCA(2).fit(X)
    body = pca.transform(X)
    zateze = pd.DataFrame(pca.components_.T, index=ZNAKY, columns=["PC1", "PC2"])
    pc1, pc2 = pca.explained_variance_ratio_ * 100
    print(f"{nazev}: vysvětlená variabilita PC1 = {pc1:.0f} %, PC2 = {pc2:.0f} %")
    display(zateze.round(2))

    # kraje, každý shluk má svou barvu a značku
    for cislo, barva, znacka in [(1, MODRA, "o"), (2, ZELENA, "s"), (3, RUZOVA, "^")]:
        ve_shluku = (cisla_shluku == cislo).values
        if "Praha" in data.index[ve_shluku]:
            barva = CERVENA
        ax.scatter(body[ve_shluku, 0], body[ve_shluku, 1], s=70, color=barva, marker=znacka,
                   label=f"shluk {cislo}", zorder=3)
    for kraj, (x, y) in zip(data.index, body):
        posun = posuny.get(kraj, (4, 3))
        cara = None
        if abs(posun[1]) > 20:  # vzdálený popisek spojíme s bodem čárou
            cara = {"arrowstyle": "-", "color": SVETLE_SEDA, "lw": 0.6}
        ax.annotate(kraj, (x, y), xytext=posun, textcoords="offset points", fontsize=7, arrowprops=cara)

    # šipky znaků, 1,6krát prodloužené, aby byly v grafu vidět
    for znak in ZNAKY:
        x = zateze.loc[znak, "PC1"] * 1.6
        y = zateze.loc[znak, "PC2"] * 1.6
        ax.annotate("", (x, y), (0, 0), arrowprops={"arrowstyle": "->", "color": SVETLE_SEDA})
        y_popisku = y * 1.12
        if znak == "zahajene_1000":
            y_popisku -= 0.12
        ax.text(x * 1.08, y_popisku, znak, fontsize=8, color=SEDA)

    ax.set_title(f"PCA (biplot), {nazev}")
    ax.set_xlabel(f"PC1 ({pc1:.0f} %)")
    ax.set_ylabel(f"PC2 ({pc2:.0f} %)")
    ax.legend(frameon=False)


posuny_vse = {"Plzeňský": (-20, -12), "Karlovarský": (-52, -10), "Pardubický": (-62, -30),
              "Středočeský": (6, -10), "Praha": (-30, 3), "Jihomoravský": (4, 8),
              "Zlínský": (6, -9), "Olomoucký": (-20, -13)}
posuny_bez = {"Pardubický": (-50, -4), "Olomoucký": (4, -9), "Královéhradecký": (4, 4)}

fig, axs = plt.subplots(1, 2, figsize=(14, 5.8))
graf_pca(axs[0], d25, shluky, "14 krajů", posuny_vse)
graf_pca(axs[1], bez_prahy, shluky_bez, "bez Prahy", posuny_bez)
plt.tight_layout()
uloz("q3_shluky_pca")

# které kraje jsou ve kterém shluku a jaké mají průměry
for cislo in [1, 2, 3]:
    print(f"Shluk {cislo}: {', '.join(shluky[shluky == cislo].index)}")
sloupce = ["hustota", "vystavba_1000", "zahajene_1000", "cena_m2", "mzda", "dostupnost"]
display(d25.assign(shluk=shluky).groupby("shluk")[sloupce].mean().round(1))

# stabilita: porovnání se shluky z průměru všech let a se shluky bez Prahy
# (prumer má kraje podle abecedy, proto je srovnáme do stejného pořadí)
shluky_prumer = shlukuj(prumer, 3)[shluky.index]
ari_prumer = adjusted_rand_score(shluky, shluky_prumer)
ari_bez = adjusted_rand_score(shluky.drop("Praha"), shluky_bez)
print(f"Stabilita: shoda shluků 2025 a průměru všech let (ARI) = {ari_prumer:.2f}")
print(f"Stabilita: shoda shluků s Prahou a bez ní (13 společných krajů, ARI) = {ari_bez:.2f}")
for cislo in [1, 2, 3]:
    print(f"  bez Prahy, shluk {cislo}: {', '.join(shluky_bez[shluky_bez == cislo].index)}")


# %% [markdown]
# TESTY

# %%
def porovnej(data, cisla_shluku, promenna):
    """Porovná shluky v jedné proměnné, test vybere podle předpokladů."""
    # shluk s jedním krajem (Praha) testovat nejde
    skupiny = []
    for cislo in [1, 2, 3]:
        hodnoty = data.loc[cisla_shluku == cislo, promenna]
        if len(hodnoty) >= 2:
            skupiny.append(hodnoty)

    # Shapirův-Wilkův test potřebuje aspoň 3 hodnoty
    shapiro_p = min(stats.shapiro(s).pvalue for s in skupiny if len(s) >= 3)
    levene_p = stats.levene(*skupiny).pvalue
    kruskal_p = stats.kruskal(*skupiny).pvalue
    welch_p = np.nan  # Welchův test jde jen pro dvě skupiny

    if len(skupiny) == 2:
        welch_p = stats.ttest_ind(skupiny[0], skupiny[1], equal_var=False).pvalue
        if shapiro_p > 0.05:
            test = "Welchův t-test"
            p = welch_p
        else:
            test = "Mann–Whitney"
            p = stats.mannwhitneyu(skupiny[0], skupiny[1]).pvalue
    elif shapiro_p > 0.05 and levene_p > 0.05:
        test = "ANOVA"
        p = stats.f_oneway(*skupiny).pvalue
    else:
        test = "Kruskal–Wallis"
        p = kruskal_p

    return {"Welch p": welch_p, "velikosti skupin": [len(s) for s in skupiny],
            "min. Shapiro p": shapiro_p, "Levene p": levene_p, "test": test, "p": p,
            "Kruskal–Wallis p": kruskal_p}


for nazev, data, cisla_shluku in [("14 krajů", d25, shluky), ("bez Prahy", bez_prahy, shluky_bez)]:
    vysledky = {}
    for promenna in ["cena_m2", "mzda", "dostupnost"]:
        vysledky[promenna] = porovnej(data, cisla_shluku, promenna)
    print(nazev)
    display(pd.DataFrame(vysledky).T)

# %% [markdown]
# SOUHRN

# %%
# výstup pro ostatní části týmu
odvozene = df[["kraj_kod", "rok", "hustota", "vystavba_1000", "zahajene_1000"]].round(4)
odvozene.to_csv("data/hustota_vystavba.csv", index=False)

vystup_shluky = d25[["kraj_kod"]].assign(shluk=shluky)
vystup_shluky.to_csv("data/shluky_kraju.csv", index=False)
