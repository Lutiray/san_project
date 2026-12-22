"""Vytvoří z výsledků části B text pro společný report (report/eda_hustota_vystavba.docx)."""
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

# formát odměřený ze společného reportu: A4, Times New Roman, černé nadpisy, šedé popisky
CERNA = RGBColor(0, 0, 0)
SEDA = RGBColor(0x58, 0x58, 0x58)

doc = Document()
for sekce in doc.sections:
    sekce.page_width, sekce.page_height = Cm(21), Cm(29.7)
    sekce.left_margin, sekce.right_margin = Cm(2.5), Cm(2)
    sekce.top_margin = sekce.bottom_margin = Cm(2.5)


def nastav_styl(jmeno, velikost, tucne=False):
    styl = doc.styles[jmeno]
    styl.font.name, styl.font.size, styl.font.bold = "Times New Roman", Pt(velikost), tucne
    styl.font.color.rgb = CERNA
    fonty = styl.element.rPr.find(qn("w:rFonts"))
    for atribut in list(fonty.attrib):  # pryč s fontem z motivu, jinak přebije Times
        if atribut.endswith("Theme"):
            del fonty.attrib[atribut]
    for druh in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        fonty.set(qn(druh), "Times New Roman")
    return styl


nastav_styl("Normal", 12).paragraph_format.line_spacing = 1.15
doc.styles["Normal"].paragraph_format.space_after = Pt(8)
for jmeno, velikost, pred in [("Heading 1", 16, 0), ("Heading 2", 13, 12)]:
    f = nastav_styl(jmeno, velikost, tucne=True).paragraph_format
    f.space_before, f.space_after = Pt(pred), Pt(10)
    f.left_indent = Cm(1.25)


def H(text, uroven=1):
    doc.add_heading(text, uroven)


def P(text):
    f = doc.add_paragraph(text).paragraph_format
    f.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    f.first_line_indent = Cm(1.25)


def popisek(text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(text)
    r.italic, r.font.size, r.font.color.rgb = True, Pt(10), SEDA


def obrazek(soubor, text, sirka=16):
    doc.add_picture(f"report/figures/{soubor}.png", width=Cm(sirka))
    popisek(text)


def tabulka(radky, text):
    t = doc.add_table(rows=len(radky), cols=len(radky[0]))
    t.style = "Table Grid"
    for i, radek in enumerate(radky):
        for j, hodnota in enumerate(radek):
            bunka = t.cell(i, j)
            bunka.text = hodnota
            odstavec = bunka.paragraphs[0]
            f = odstavec.paragraph_format
            f.space_before = f.space_after = Pt(2)
            f.line_spacing = 1
            f.keep_with_next = True  # tabulka se nerozdělí mezi stránky
            for r in odstavec.runs:
                r.font.size, r.bold = Pt(10), i == 0
    popisek(text)


H("5  Průzkumná analýza regionálních rozdílů")
P("V této kapitole se nejdřív podíváme, jak se kraje v roce 2025 lišily, a potom odpovíme na druhou a třetí "
  "výzkumnou otázku, tedy jak souvisí hustota zalidnění s bytovou výstavbou. Praha je ve většině ukazatelů "
  "extrémním pozorováním. Výsledky proto uvádíme s ní i bez ní a dáváme přednost Spearmanovu pořadovému "
  "koeficientu (ρ).")

H("5.1. Rozdíly mezi kraji v roce 2025", 2)
P("V Praze žije 2 836 obyvatel na km², v ostatních krajích nejvýše 217. Ceny bytů se mezi kraji liší výrazně "
  "více než mzdy: variační koeficient cen je 35 % (bez Prahy 17 %), u mezd jen 11 % (bez Prahy 4 %). "
  "O rozdílech v dostupnosti tedy rozhodují hlavně ceny. Na byt o ploše 70 m² bylo potřeba 5,5 roční hrubé "
  "mzdy v Ústeckém kraji, ale 12,2 v Praze. Nejvíce bytů na 1 000 obyvatel se dokončilo ve Středočeském kraji "
  "(4,3), nejméně v Ústeckém (1,9).")
obrazek("mapy_kraju_2025", "Obrázek 7: Vybrané ukazatele v krajích v roce 2025 (čím tmavší odstín, tím vyšší hodnota).", sirka=14)

H("5.2. Korelace mezi ukazateli", 2)
P("Pearsonův koeficient mezi hustotou a cenou bytu vychází 0,91, Spearmanův ale jen 0,04. Když Prahu "
  "vynecháme, klesne i Pearsonův na 0,14. Zdánlivě silný lineární vztah tak vytváří jediné pozorování. "
  "Souvislost hustoty s dostupností jsme neprokázali (ρ = 0,10, p = 0,74; bez Prahy ρ = −0,13, p = 0,68). "
  "Cena bytu naopak silně souvisí s intenzitou dokončené výstavby (ρ = 0,86, bez Prahy 0,84), takže více se "
  "staví tam, kde jsou byty dražší. Co je příčina a co následek, z toho ale určit nelze.")
obrazek("korelacni_matice", "Obrázek 8: Spearmanovy korelace v roce 2025 pro všechny kraje a bez Prahy.")

H("5.3. Hustota zalidnění a bytová výstavba", 2)
P("Ve druhé výzkumné otázce nás zajímá, zda výstavba závisí na hustotě zalidnění. Pracovali jsme s průřezem "
  "krajů za rok 2025. Kromě korelací jsme odhadli jednoduché lineární regrese, ve kterých počet dokončených "
  "a zahájených bytů na 1 000 obyvatel vysvětluje desítkový logaritmus hustoty.")
tabulka([
    ["Závislá proměnná", "Vzorek", "ρ (p)", "Koeficient (p)", "R²"],
    ["Dokončené byty", "14 krajů", "−0,01 (0,98)", "0,51 (0,29)", "0,09"],
    ["Dokončené byty", "bez Prahy", "−0,23 (0,46)", "−0,74 (0,56)", "0,03"],
    ["Zahájené byty", "14 krajů", "−0,20 (0,49)", "1,21 (0,08)", "0,23"],
    ["Zahájené byty", "bez Prahy", "−0,50 (0,08)", "−2,13 (0,17)", "0,16"],
], "Tabulka 3: Vztah hustoty zalidnění a bytové výstavby v roce 2025.")
obrazek("q2_hustota_vystavba", "Obrázek 9: Hustota zalidnění (logaritmická škála) a bytová výstavba v roce 2025.")
P("Žádný ze vztahů v tabulce není na 5% hladině významný a po vyřazení Prahy se sklon regresní přímky "
  "obrátí. Pokud u zahájených bytů použijeme hustotu v původní škále, vyjde sice významný kladný vztah "
  "(p = 0,018, R² = 0,38), ten ale stojí pouze na Praze, jejíž Cookova vzdálenost je v řádu stovek. "
  "Shapirův–Wilkův test normalitu reziduí u modelů v tabulce 3 nezamítá. Zamítá ji jen u modelu zahájených "
  "bytů bez Prahy s hustotou v původní škále (p = 0,048). Heteroskedasticitu Breuschův–Paganův test neukazuje.")
P("Huberova robustní regrese vede u dokončených bytů ke stejnému závěru (p = 0,29, bez Prahy 0,42). "
  "U zahájených bytů bez Prahy však naznačuje záporný vztah (koeficient −2,86, p = 0,02), který na 5% hladině "
  "nepotvrzuje obyčejná regrese ani Spearmanův koeficient. Máme jen 13 pozorování a testů jsme provedli "
  "více, proto ho nepovažujeme za prokázaný. Stejný výsledek dává u dokončených bytů i průměr za roky "
  "2019–2025 (ρ = −0,08, bez Prahy −0,32). Kladnou závislost výstavby na hustotě zalidnění jsme tedy "
  "neprokázali; u zahájených bytů mimo Prahu data naznačují spíše opačný vztah.")

H("5.4. Staví se v hustě osídlených krajích více?", 2)
P("Pořadí krajů podle hustoty a podle dokončené výstavby spolu prakticky nesouvisí (ρ = −0,01) a stejně to "
  "vychází i v každém jiném roce období 2019–2025. Praha a Jihomoravský kraj jsou hustě osídlené a zároveň "
  "se v nich hodně staví. Moravskoslezský a Ústecký kraj patří také k nejhustším, výstavbu ale mají "
  "nejslabší. Plzeňský kraj je naopak osídlený řidčeji, a přesto je v dokončených bytech třetí. Při "
  "14 pozorováních má ovšem test malou sílu, takže nelze vyloučit ani středně silný vztah.")

H("5.5. Shlukování krajů", 2)
P("Kraje jsme rozdělili do skupin Wardovou metodou podle logaritmu hustoty a počtu dokončených a zahájených "
  "bytů na 1 000 obyvatel, vše po standardizaci. Ceny a mzdy jsme do shlukování nezahrnuli, abychom podle nich "
  "mohli skupiny porovnat. Nejvyšší silhouette má rozdělení na dvě skupiny, to ale jen oddělí Prahu od "
  "zbytku. Zvolili jsme proto tři. Metoda k-means dává stejné rozdělení.")
tabulka([
    ["Skupina", "Kraje", "Dokončené / 1 000", "Cena (Kč/m²)", "Dostupnost (roční mzdy, vyšší = horší)"],
    ["Intenzivní výstavba", "Středočeský, Jihočeský, Plzeňský, Jihomoravský", "3,5", "66 146", "8,3"],
    ["Slabší výstavba", "ostatních devět krajů", "2,5", "52 895", "7,1"],
    ["Praha", "Praha", "3,8", "131 520", "12,2"],
], "Tabulka 4: Skupiny krajů v roce 2025 (průměry za skupinu).")
obrazek("q3_shluky_pca",
        "Obrázek 10: Shluky v prostoru prvních dvou hlavních komponent. Vlevo: 1 intenzivní výstavba, 2 slabší, "
        "3 Praha. Vpravo (bez Prahy) jsou shluky vytvořené znovu a mají vlastní číslování.")
P("Při zahrnutí všech krajů vysvětlují první dvě hlavní komponenty 91 % variability. První roste se všemi "
  "třemi znaky, druhá odlišuje husté kraje od těch, kde se hodně dokončuje. Bez Prahy stojí na první "
  "komponentě (61 %) hustota proti výstavbě. I tady je tedy vidět, že kladnou souvislost vytváří Praha.")
P("Praha tvoří shluk sama, z testů jsme ji proto vynechali a porovnali zbylé dvě skupiny. Kraje "
  "s intenzivní výstavbou mají podle Mannova–Whitneyova testu vyšší ceny (p = 0,006) a horší dostupnost "
  "(p = 0,02). Welchův test ale dává p = 0,08 a 0,12. Když navíc Prahu vyřadíme už před shlukováním, rozdíly "
  "v cenách ani v dostupnosti se neprokážou (Kruskalův–Wallisův test, p = 0,07 a 0,18) a skupiny se "
  "přeskupí (upravený Randův index 0,45). Je také třeba počítat s tím, že skupiny vznikly podle výstavby, "
  "která s cenou silně koreluje. Rozdělení proto bereme jako popis krajů, ne jako stabilní typologii.")

doc.add_page_break()
P("[Následující odstavec patří do kapitoly Diskuse a závěr. Tuto poznámku po vložení smažte.]")
P("Ve druhé a třetí výzkumné otázce jsme zkoumali, jak spolu souvisí hustota zalidnění a bytová výstavba. Na "
  "datech za rok 2025 jsme závislost neprokázali a neplatí ani to, že by se v hustě osídlených krajích obecně "
  "stavělo nejvíce. Zdánlivě kladný vztah je dán výjimečným postavením Prahy. U zahájených bytů mimo Prahu "
  "data spíše naznačují vztah opačný, ale ne průkazně. S intenzitou výstavby souvisí cena bytů výrazně více "
  "než hustota, z průřezových dat však nelze usuzovat na příčinnost. Cena bytu a mzda jsou navíc samy silně "
  "provázané (r = 0,95), takže jejich vliv na 14 krajích nelze spolehlivě oddělit. Výsledky omezuje malý počet "
  "krajů a také to, že krajské údaje skrývají rozdíly uvnitř krajů.")

doc.save("report/eda_hustota_vystavba.docx")
print("hotovo")
