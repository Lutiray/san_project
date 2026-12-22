"""Stáhne data pro část B z API ČSÚ (DataStat) a ČÚZK a uloží je do CSV.

Spuštění:  python3 python_code/stahni_obyvatele_vystavbu.py      (stačí standardní knihovna a `pdftotext`)
"""
import csv
import io
import json
import re
import subprocess
import urllib.request
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
RAW = DATA / "raw"
API = "https://data.csu.gov.cz/api"
ROKY = [str(r) for r in range(2018, 2026)]
KRAJE = {
    "CZ010": "Praha", "CZ020": "Středočeský", "CZ031": "Jihočeský", "CZ032": "Plzeňský",
    "CZ041": "Karlovarský", "CZ042": "Ústecký", "CZ051": "Liberecký",
    "CZ052": "Královéhradecký", "CZ053": "Pardubický", "CZ063": "Vysočina",
    "CZ064": "Jihomoravský", "CZ071": "Olomoucký", "CZ072": "Zlínský",
    "CZ080": "Moravskoslezský",
}
NAZEV_NA_KOD = {v: k for k, v in KRAJE.items()}


def stahni(url, soubor, body=None):
    hlavicky = {"Content-Type": "application/json"} if body else {}
    data = json.dumps(body).encode() if body else None
    with urllib.request.urlopen(urllib.request.Request(url, data, hlavicky), timeout=120) as r:
        obsah = r.read()
    (RAW / soubor).write_bytes(obsah)
    return obsah


def csv_radky(obsah):
    return list(csv.DictReader(io.StringIO(obsah.decode("utf-8-sig"))))


def dotaz(sada, ukazatele, dimenze, soubor):
    """Vlastní výběr z datové sady DataStatu pro roky 2018-2025."""
    with urllib.request.urlopen(f"{API}/katalog/v1/sady/{sada}", timeout=60) as r:
        verze = json.load(r)["verze"]
    polozky = lambda p: [{"zobrazitPolozky": p}] if p else []
    body = {
        "sloupce": [{"kodDimenze": "CasR", "filtr": polozky(ROKY)}],
        "radky": [{"kodDimenze": d, "filtr": []} for d in dimenze]
        + [{"kodDimenze": "IndicatorType", "filtr": polozky(ukazatele)}],
        "filtryTabulky": [],
    }
    url = f"{API}/dotaz/v1/data/sady/{sada}/vlastni?verzeSady={verze}&format=CSV&kodZvlast=true"
    return csv_radky(stahni(url, soubor, body))


def uloz(soubor, sloupce, radky):
    with open(DATA / soubor, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(sloupce)
        w.writerows(radky)
    print(f"{soubor}: {len(radky)} řádků")


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    klice = [(k, int(r)) for k in KRAJE for r in ROKY]

    # Počet obyvatel - střední stav (k 1. 7.), obě pohlaví
    obyv = {
        (r["Uz02A"], int(r["CasR"])): int(float(r["Hodnota"]))
        for r in dotaz("OBY02A", ["9379"], ["Uz02A", "POHL2"], "obyvatele.csv")
        if r["POHL2"] == "0" and r["Uz02A"] in KRAJE
    }
    # Zahájené (3025) a dokončené (3103) byty
    byty = {
        (r["Uz2"], int(r["CasR"]), r["IndicatorType"]): int(float(r["Hodnota"]))
        for r in dotaz("STA09B", ["3025", "3103"], ["Uz2", "PCSU2"], "byty.csv")
    }

    # Rozloha krajů k 31. 12. 2025 (PDF z ČSÚ)
    pdf = RAW / "rozloha_kraju_2025.pdf"
    if not pdf.exists():
        stahni("https://csu.gov.cz/docs/107799/bc45dbb7-6a86-fc0d-377f-81491ead62d6/"
               "krajina-rozloha.pdf", pdf.name)
    text = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True,
                          text=True, check=True).stdout
    plocha = {}
    for radek in text.splitlines():
        m = re.match(r"\s*(?:Hlavní město )?(\S+)\s+(\d[\d ]*)$", radek)
        if m and m[1] in NAZEV_NA_KOD:
            plocha[NAZEV_NA_KOD[m[1]]] = int(m[2].replace(" ", ""))
    assert len(plocha) == 14, f"nalezeno jen {len(plocha)} rozloh"

    uloz("kontrola/obyvatele_vystavba.csv",
         ["kraj_kod", "rok", "obyv", "plocha_km2", "dokonc_byty", "zahaj_byty"],
         [[k, r, obyv[k, r], plocha[k], byty[k, r, "3103"], byty[k, r, "3025"]] for k, r in klice])

    # Prozatímní ceny a mzdy pro EDA - finální verzi dodá část A
    ceny = {
        (r["Uz023h22.KRAJ"], int(r["CasR"])): round(float(r["Hodnota"]))
        for r in dotaz("CEN0402", ["7432"], ["Uz023h22", "REPRCENNEM"], "ceny.csv")
        if r["REPRCENNEM"] == "10602" and not r["Uz023h22.OKRES"]  # 10602 = byty, Kč/m2
    }
    mzdy = {
        (r["Uz0123vm.KRAJ"], int(r["CasR"])): round(float(r["Hodnota"]))
        for r in dotaz("MZDR", ["5958P"], ["Uz0123vm", "ZJIST"], "mzdy.csv")
        if r["Uz0123vm.KRAJ"] in KRAJE and r["ZJIST"] == "2"  # pracovištní metoda
    }
    uloz("kontrola/cena_mzda.csv", ["kraj_kod", "rok", "cena_m2", "mzda"],
         [[k, r, ceny.get((k, r), ""), mzdy.get((k, r), "")] for k, r in klice])

    # Hranice krajů (RÚIAN, S-JTSK) pro mapy
    if not (RAW / "kraje.geojson").exists():
        stahni("https://ags.cuzk.cz/arcgis/rest/services/RUIAN/"
               "Prohlizeci_sluzba_nad_daty_RUIAN/MapServer/17/query?where=1%3D1&outFields=*"
               "&outSR=5514&maxAllowableOffset=500&f=geojson", "kraje.geojson")


if __name__ == "__main__":
    main()
