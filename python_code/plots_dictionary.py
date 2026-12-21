"""Slovník proměnných, popisné statistiky a grafy odlehlých hodnot.
Spouštět z kořene projektu po extract.py:  python code/A_plots_dictionary.py
Výstup: data/variable_dictionary.csv, data/describe.csv, report/figures/*.png
"""
import os
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

m = pd.read_csv("data/master.csv")
os.makedirs("report/figures", exist_ok=True)

# ---------- slovník proměnných ----------
D = [
 ("kraj_kod", "Kód kraje NUTS 3 (CZ010 až CZ080), klíč pro spojení dat", "-", "-", "2019-2025"),
 ("kraj_nazev", "Zkrácený název kraje", "-", "-", "-"),
 ("rok", "Rok", "-", "-", "2019-2025"),
 ("praha", "Příznak hl. m. Prahy (1 = Praha), pro analýzu s Prahou a bez ní", "0/1", "odvozeno", "2019-2025"),
 ("cena_m2", "Průměrná kupní cena bytu (data ČÚZK)", "Kč/m2", "ČSÚ, veřejná databáze, CEN14A", "2019-2025"),
 ("mzda", "Průměrná hrubá měsíční mzda, přepočtené osoby", "Kč", "ČSÚ, veřejná databáze, MZDD917", "2019-2025"),
 ("dostupnost", "Dostupnost bydlení = (cena_m2 x 70) / (mzda x 12): počet ročních mezd na byt o 70 m2", "roky", "odvozeno", "2019-2025"),
 ("nezam", "Podíl nezaměstnaných osob ve věku 15-64 let (stav k 31. 12.)", "%", "MPSV, ČSÚ (Tab. 05.08)", "2019-2025"),
 ("obyv", "Počet obyvatel k 31. 12.", "osoby", "ČSÚ, Ukazatele po krajích", "2019-2025"),
 ("saldo_stehov", "Přírůstek (úbytek) obyvatel stěhováním na 1 000 obyvatel středního stavu", "promile", "ČSÚ, Ukazatele po krajích", "2019-2025"),
 ("podil_cizincu", "Podíl cizinců na obyvatelstvu (stav k 31. 12.)", "%", "ČSÚ, Ukazatele po krajích", "2019-2025"),
 ("plocha_km2", "Rozloha kraje k 31. 12. 2025", "km2", "ČSÚ", "konstanta"),
 ("hustota", "Hustota zalidnění = obyv / plocha_km2", "osoby/km2", "odvozeno", "2019-2025"),
 ("zahaj_byty", "Zahájené byty celkem", "byty", "ČSÚ, Bytová výstavba (Tab. J.2/M.2)", "viz poznámka"),
 ("dokonc_byty", "Dokončené byty celkem", "byty", "ČSÚ, Bytová výstavba (Tab. J.2/M.2)", "viz poznámka"),
 ("vystavba_1000", "Dokončené byty na 1 000 obyvatel", "byty/1000 obyv.", "odvozeno", "viz poznámka"),
 ("zahaj_1000", "Zahájené byty na 1 000 obyvatel", "byty/1000 obyv.", "odvozeno", "viz poznámka"),
 ("prenocovani", "Počet přenocování přes on-line platformy (celkem)", "přenocování", "ČSÚ, Data z on-line ubytovacích platforem", "2025"),
 ("prenoc_rezidenti", "Přenocování rezidentů", "přenocování", "ČSÚ", "2025"),
 ("prenoc_nerezidenti", "Přenocování nerezidentů", "přenocování", "ČSÚ", "2025"),
 ("prenoc_na_obyv", "Přenocování na obyvatele = prenocovani / obyv", "noci/obyv.", "odvozeno", "2025"),
]
dic = pd.DataFrame(D, columns=["promenna", "popis", "jednotka", "zdroj", "obdobi"])
dic["chybejici"] = dic.promenna.map(lambda c: int(m[c].isna().sum()) if c in m else None)
dic["poznamka"] = ""
dic.loc[dic.promenna.isin(["zahaj_byty", "dokonc_byty", "vystavba_1000", "zahaj_1000"]), "poznamka"] = \
    "2019-2025, úplné"
dic.loc[dic.promenna.isin(["obyv", "vystavba_1000", "zahaj_1000", "prenoc_na_obyv", "saldo_stehov", "podil_cizincu"]), "poznamka"] += \
    " | pozor: zlom v řadě 2021/2022 (sčítání lidu 2021, uprchlíci z Ukrajiny)"
dic.to_csv("data/variable_dictionary.csv", index=False, encoding="utf-8-sig")

# ---------- popisné statistiky ----------
num = ["cena_m2", "mzda", "dostupnost", "nezam", "obyv", "hustota", "vystavba_1000", "saldo_stehov", "podil_cizincu"]
num = [c for c in num if c in m]
desc = m[num].describe().T[["count", "mean", "50%", "std", "min", "max"]].rename(columns={"50%": "median"}).round(2)
desc.to_csv("data/describe.csv", encoding="utf-8-sig")
print(desc.to_string())

# ---------- grafy odlehlých hodnot (Praha zvlášť) ----------
LABEL = {"cena_m2": "Cena bytu (Kč/m²)", "mzda": "Hrubá měsíční mzda (Kč)",
         "dostupnost": "Dostupnost (roční mzdy na byt 70 m²)", "nezam": "Podíl nezaměstnaných (%)"}
for col, lab in LABEL.items():
    d = m.dropna(subset=[col])
    if d.empty:
        continue
    years = sorted(d.rok.unique())
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.boxplot([d[d.rok == y][col] for y in years], showfliers=False)
    ax.set_xticks(range(1, len(years) + 1)); ax.set_xticklabels(years)
    for i, y in enumerate(years, 1):
        o = d[(d.rok == y) & (d.praha == 0)][col]
        ax.scatter([i] * len(o), o, s=14, color="tab:blue", alpha=.6, zorder=3)
        p = d[(d.rok == y) & (d.praha == 1)][col]
        ax.scatter([i] * len(p), p, s=40, color="tab:red", zorder=4, label="Praha" if i == 1 else None)
    ax.set_xlabel("Rok"); ax.set_ylabel(lab); ax.set_title(lab + " podle krajů")
    ax.legend(); ax.grid(alpha=.3)
    fig.tight_layout(); fig.savefig(f"report/figures/box_{col}.png", dpi=150); plt.close(fig)

# vývoj ceny a dostupnosti po krajích
for col in ["cena_m2", "dostupnost"]:
    d = m.dropna(subset=[col])
    if d.empty:
        continue
    fig, ax = plt.subplots(figsize=(8, 5))
    for k, g in d.groupby("kraj_nazev"):
        ax.plot(g.rok, g[col], marker="o", ms=3, lw=2.5 if k == "Praha" else 1,
                color="tab:red" if k == "Praha" else None, label=k)
    ax.set_xlabel("Rok"); ax.set_ylabel(LABEL[col]); ax.legend(fontsize=7, ncol=2); ax.grid(alpha=.3)
    fig.tight_layout(); fig.savefig(f"report/figures/vyvoj_{col}.png", dpi=150); plt.close(fig)
print("Hotovo: data/variable_dictionary.csv, data/describe.csv, report/figures/")