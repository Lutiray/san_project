"""
Extrakce a sloučení dat.

Vstup  (data/raw/ hledají se podle začátku názvu, .xlsx/.xls/.csv):
  prumerne_kupni_ceny*                                  CEN14A, byty, všechny roky v jedné tabulce
  MZDD917-<rok>*                                        mzdy, jeden soubor na rok
  nezamestnanost*                                       podíl nezaměstnaných osob (%), kraje x roky
  ukazatele_kraje_demogr*                               listy: Obyvatelstvo, přír._stěhov, podil_cizinců
  Zahájené a dokončené byty podle krajů - rok_<rok>*    jeden soubor na rok (zahájené a dokončené byty po krajích)
  102_krajina_rozloha*                                  rozloha krajů v km2
  Kratkodobe_ubytovani*                                 přenocování přes platformy, 2025
Výstup: data/clean/*.csv a data/master.csv  (14 krajů x 2019-2025 = 98 řádků)
"""
import os, re, unicodedata
import numpy as np
import pandas as pd

RAW, CLEAN = "data/raw", "data/clean"
YEARS = list(range(2019, 2026))
os.makedirs(CLEAN, exist_ok=True)

# ---------- pomocné funkce ----------
def norm(s):
    s = str(s).replace("\xa0", " ").strip().lower()
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"\bkraj\b", "", s)
    return re.sub(r"\s+", " ", s).strip(" :")

KRAJE = {
    "hlavni mesto praha": "CZ010", "hl. m. praha": "CZ010", "praha": "CZ010",
    "stredocesky": "CZ020", "jihocesky": "CZ031", "plzensky": "CZ032",
    "karlovarsky": "CZ041", "ustecky": "CZ042", "liberecky": "CZ051",
    "kralovehradecky": "CZ052", "pardubicky": "CZ053", "vysocina": "CZ063",
    "jihomoravsky": "CZ064", "olomoucky": "CZ071", "zlinsky": "CZ072",
    "moravskoslezsky": "CZ080",
}
CODES = set(KRAJE.values())
NAZEV = {"CZ010": "Praha", "CZ020": "Středočeský", "CZ031": "Jihočeský", "CZ032": "Plzeňský",
         "CZ041": "Karlovarský", "CZ042": "Ústecký", "CZ051": "Liberecký", "CZ052": "Královéhradecký",
         "CZ053": "Pardubický", "CZ063": "Vysočina", "CZ064": "Jihomoravský", "CZ071": "Olomoucký",
         "CZ072": "Zlínský", "CZ080": "Moravskoslezský"}

def kraj_of(cell):
    if not isinstance(cell, str):
        return None
    t = cell.replace("\xa0", " ").strip()
    if re.fullmatch(r"CZ0\d\d", t) and t in CODES:
        return t
    return KRAJE.get(norm(t))

def to_num(x):
    if isinstance(x, (int, float, np.integer, np.floating)) and not isinstance(x, bool):
        return float(x)
    if isinstance(x, str):
        t = x.replace("\xa0", "").replace(" ", "").replace(",", ".").strip()
        try:
            return float(t)
        except ValueError:
            return np.nan
    return np.nan

def fold(s):
    s = unicodedata.normalize("NFKD", str(s).lower())
    return "".join(c for c in s if not unicodedata.combining(c))

def find(stem):
    names = [f for f in os.listdir(RAW) if fold(f).startswith(fold(stem))
             and f.lower().endswith((".xlsx", ".xls", ".csv")) and not f.startswith("~$")]
    if not names:
        raise FileNotFoundError(f"V {RAW}/ není soubor začínající '{stem}'")
    return [os.path.join(RAW, f) for f in sorted(names)]

def read_any(path, sheet=None):
    if path.lower().endswith(".csv"):
        return pd.read_csv(path, header=None, sep=None, engine="python")
    xl = pd.ExcelFile(path)
    if sheet is None:
        sheet = "DATA" if "DATA" in xl.sheet_names else xl.sheet_names[0]
    return xl.parse(sheet, header=None)

def rows_by_kraj(df):
    """kraj_kod -> seznam čísel za názvem kraje v řádku (první výskyt vyhrává,
    takže NUTS 2 'Praha' níže v tabulce se ignoruje)."""
    out = {}
    for row in df.itertuples(index=False):
        cells = list(row)
        for i, c in enumerate(cells):
            k = kraj_of(c)
            if k:
                nums = [to_num(x) for x in cells[i + 1:]]
                out.setdefault(k, [x for x in nums if not np.isnan(x)])
                break
    return out

def wide_years(df, value):
    """tabulka kraje x roky (roky v záhlaví) -> kraj_kod, rok, value"""
    cols = {}
    for hr in range(min(len(df), 20)):
        cols = {}
        for j, c in enumerate(df.iloc[hr]):
            n = to_num(c)
            if not np.isnan(n) and n == int(n) and YEARS[0] <= n <= YEARS[-1]:
                cols[int(n)] = j
        if len(cols) >= 5:
            break
    else:
        raise ValueError(f"{value}: nenašel jsem řádek se záhlavím roků")
    seen, recs = set(), []
    for r in range(hr + 1, len(df)):
        row = df.iloc[r]
        k = next((kraj_of(c) for c in row if kraj_of(c)), None)
        if k and k not in seen:
            seen.add(k)
            recs += [(k, y, to_num(row.iloc[j])) for y, j in cols.items()]
    return pd.DataFrame(recs, columns=["kraj_kod", "rok", value])

def sheet_like(path, *keys):
    xl = pd.ExcelFile(path)
    for key in keys:
        for s in xl.sheet_names:
            if key in norm(s):
                return s
    raise ValueError(f"{path}: list obsahující {keys} nenalezen. Listy: {xl.sheet_names}")

def save(df, name):
    df = df.sort_values(["kraj_kod", "rok"]).reset_index(drop=True) if "rok" in df else df
    df.to_csv(f"{CLEAN}/{name}.csv", index=False)
    print(f"  uloženo {CLEAN}/{name}.csv ({len(df)} řádků)")
    return df

# ---------- jednotlivé zdroje ----------
def cena():
    print("Ceny bytů (CEN14A)")
    df = read_any(find("prumerne_kupni_ceny")[0])
    for hr in range(min(len(df), 20)):
        idx = [j for j, c in enumerate(df.iloc[hr])
               if re.fullmatch(r"\s*Rok\s+20\d\d\s*", str(c).replace("\n", " "))]
        if len(idx) >= 14:
            break
    else:
        raise ValueError("ceny: nenašel jsem záhlaví 'Rok 20xx'")
    byty = idx[-7:]                                  # druhý blok = Byty
    years = [int(re.search(r"20\d\d", str(df.iloc[hr, j])).group()) for j in byty]
    recs = []
    for r in range(hr + 1, len(df)):
        row = df.iloc[r]
        k = next((kraj_of(c) for c in row if kraj_of(c)), None)
        if k:
            vals = [to_num(row.iloc[j]) for j in byty]
            # kontrola proti pozici: 12 čísel (domy+průměry) a pak 7 let bytů
            nums = [x for x in (to_num(c) for c in row) if not np.isnan(x)]
            if len(nums) >= 19 and nums[12:19] != vals:
                print(f"  POZOR: {k} – hodnoty podle záhlaví a podle pozice se liší")
            recs += [(k, y, v) for y, v in zip(years, vals)]
    return save(pd.DataFrame(recs, columns=["kraj_kod", "rok", "cena_m2"]), "cena")

def mzda():
    print("Mzdy (MZDD917)")
    recs = []
    for f in find("MZDD917"):
        df = read_any(f)
        head = " ".join(str(x) for x in df.iloc[:8].values.ravel() if pd.notna(x)).lower()
        m = re.search(r"rok\s+(20\d\d)", head) or re.search(r"(20\d\d)", os.path.basename(f))
        year = int(m.group(1))
        for k, nums in rows_by_kraj(df).items():
            if len(nums) < 8:
                raise ValueError(f"{f}: u {k} je méně než 8 čísel")
            recs.append((k, year, nums[4]))
    return save(pd.DataFrame(recs, columns=["kraj_kod", "rok", "mzda"]), "mzda")

def nezam():
    print("Nezaměstnanost")
    return save(wide_years(read_any(find("nezamestnanost")[0]), "nezam"), "nezam")

def demografie():
    print("Obyvatelstvo, stěhování, cizinci")
    f = find("ukazatele_kraje_demogr")[0]
    out = None
    for sheet_keys, name in [(("obyvatelstvo",), "obyv"), (("stehov",), "saldo_stehov"),
                             (("cizinc",), "podil_cizincu")]:
        t = wide_years(read_any(f, sheet_like(f, *sheet_keys)), name)
        out = t if out is None else out.merge(t, on=["kraj_kod", "rok"], how="outer")
    return save(out, "demografie")

def vystavba():
    print("Bytová výstavba podle krajů")
    recs = []
    for f in find("Zahajene a dokoncene byty"):
        df = read_any(f)
        head = " ".join(str(x) for x in df.iloc[:10].values.ravel() if pd.notna(x))
        m = re.search(r"Roky\s+(20\d\d)", head) or re.search(r"rok[_ ]?(20\d\d)", os.path.basename(f))
        if not m:
            raise ValueError(f"{f}: nenašel jsem rok (buňka 'Roky 20xx' nebo 'rok_20xx' v názvu souboru)")
        year = int(m.group(1))
        rows = rows_by_kraj(df)
        if len(rows) != 14 or any(len(v) < 7 for v in rows.values()):
            raise ValueError(f"{f}: čekám 14 krajů a aspoň 7 čísel na řádek, našel jsem {len(rows)} krajů")
        for k, nums in rows.items():
            recs.append((k, year, nums[0], nums[6]))   # [0] zahájené celkem, [6] dokončené celkem
    if not recs:
        raise ValueError("vystavba: nenašel jsem žádný soubor 'Zahájené a dokončené byty ...'")
    df = pd.DataFrame(recs, columns=["kraj_kod", "rok", "zahaj_byty", "dokonc_byty"])
    assert not df.duplicated(["kraj_kod", "rok"]).any(), "výstavba: dva soubory pro stejný rok"
    print("  roky ve výstavbě:", sorted(int(y) for y in df.rok.unique()))
    return save(df, "vystavba")

def rozloha():
    print("Rozloha")
    rows = rows_by_kraj(read_any(find("102_krajina_rozloha")[0]))
    df = pd.DataFrame([(k, v[0]) for k, v in rows.items()], columns=["kraj_kod", "plocha_km2"])
    return save(df, "rozloha")

def prenoc():
    print("Krátkodobé ubytování 2025")
    rows = rows_by_kraj(read_any(find("kratkodobe_ubytovani")[0]))
    df = pd.DataFrame([(k, 2025, v[0], v[1], v[2]) for k, v in rows.items()],
                      columns=["kraj_kod", "rok", "prenocovani", "prenoc_rezidenti", "prenoc_nerezidenti"])
    return save(df, "prenoc")

# ---------- sloučení ----------
def master(parts):
    base = pd.MultiIndex.from_product([sorted(CODES), YEARS], names=["kraj_kod", "rok"]).to_frame(index=False)
    for p in parts:
        on = ["kraj_kod", "rok"] if "rok" in p.columns else ["kraj_kod"]
        base = base.merge(p, on=on, how="left")
    base["kraj_nazev"] = base.kraj_kod.map(NAZEV)
    base["praha"] = (base.kraj_kod == "CZ010").astype(int)
    base["hustota"] = base.obyv / base.plocha_km2
    base["vystavba_1000"] = base.dokonc_byty / base.obyv * 1000
    base["zahaj_1000"] = base.zahaj_byty / base.obyv * 1000
    base["prenoc_na_obyv"] = base.prenocovani / base.obyv
    base["dostupnost"] = (base.cena_m2 * 70) / (base.mzda * 12)
    return base

def checks(m):
    print("\n===== KONTROLY =====")
    print("řádků:", len(m), "(očekáváno 98)")
    na = m.isna().sum()
    print("chybějící hodnoty:\n", na[na > 0].to_string() or "žádné")
    # skok kraje oproti mediánu všech krajů ve stejném roce (celostátní růst cen není chyba)
    for col in ["cena_m2", "mzda", "obyv", "dokonc_byty"]:
        if col in m:
            s = m.sort_values(["kraj_kod", "rok"]).copy()
            s["zmena"] = s.groupby("kraj_kod")[col].pct_change()
            s["vs_median"] = s.zmena - s.groupby("rok").zmena.transform("median")
            lim = 0.5 if col == "dokonc_byty" else 0.10
            bad = s[s.vs_median.abs() > lim][["kraj_nazev", "rok", col, "zmena"]].round(3)
            if len(bad):
                print(f"\n{col}: kraj se v daném roce odchyluje od mediánu krajů o > {int(lim*100)} p.b. (ověřit zdroj):\n",
                      bad.to_string(index=False))
    print("\ndostupnost (roky mzdy na byt 70 m2):\n", m.dostupnost.describe().round(2).to_string())

if __name__ == "__main__":
    parts = [cena(), mzda(), nezam(), demografie(), vystavba(), rozloha(), prenoc()]
    m = master(parts)
    m.to_csv("data/master.csv", index=False)
    print("\nuloženo data/master.csv")
    checks(m)