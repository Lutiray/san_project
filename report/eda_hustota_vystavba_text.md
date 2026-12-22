<!-- TITLE -->
# Kapitola B: Průzkumná analýza, hustota zalidnění a bytová výstavba

**Otázka 2:** Jak závisí bytová výstavba na hustotě zalidnění v krajích (2025)?
**Otázka 3:** Jsou hustě osídlené regiony zároveň regiony s intenzivnější bytovou výstavbou (2025)?

**Co nám vyšlo**

Mezi hustotou zalidnění a intenzitou výstavby jsme žádný spolehlivý vztah nenašli. Když počítáme s Prahou, vychází sklon slabě kladný, bez ní záporný, a ani jeden model pro dokončené byty není statisticky významný.

Hustě osídlené kraje tedy nejsou systematicky těmi, kde se staví nejintenzivněji. Pro Prahu a Jihomoravský kraj to sice platí, ale Moravskoslezský a Ústecký kraj jsou také husté a ve výstavbě jsou poslední.

Mnohem víc než s hustotou (Spearman −0,01) souvisí výstavba na obyvatele s cenou bytů (0,86). Je to ale jen korelace, příčinu tím nedokazujeme.

<!-- DATA -->
## 1. Data

Pracujeme se společným souborem `master.csv` z části A, ve kterém je 14 krajů a roky 2019–2025. Odkud data jsou a jak se čistila, je popsáno v kapitole „Data a příprava dat“.

| proměnná | význam |
|---|---|
| `obyv` | počet obyvatel k 31. 12. |
| `plocha_km2` | rozloha kraje, stejná pro všechny roky |
| `dokonc_byty`, `zahaj_byty` | dokončené a zahájené byty |
| `cena_m2`, `mzda` | průměrná kupní cena bytu a průměrná hrubá měsíční mzda (nominálně) |
| `nezam`, `prenoc_na_obyv` | nezaměstnanost; přenocování přes on-line platformy na obyvatele (jen 2025) |

V plánu jsme měli roky 2018–2025. Společný soubor ale začíná až rokem 2019, protože od tohoto roku je dostupná použitá řada kupních cen bytů z dat ČÚZK. Disponibilní důchod v souboru není, příjmy proto zastupuje průměrná hrubá mzda.

V počtech obyvatel je zlom. Mezi lety 2020 a 2021 počet klesá (ČR −1,7 %, Praha −4,5 %) a v roce 2022 naopak roste (ČR 3,0 %, Praha 6,4 %). Pravděpodobně je to navázáním na Sčítání 2021 a příchodem uprchlíků z Ukrajiny. Ukazatele na 1000 obyvatel se proto mezi těmito roky nedají úplně přesně srovnávat.

Z dat jsme dopočítali hustotu `hustota = obyv / plocha_km2` a intenzitu výstavby `vystavba_1000 = dokonc_byty / obyv · 1000` (stejně tak `zahajene_1000` pro zahájené byty). Dostupnost počítáme jako `dostupnost = (cena_m2 · 70) / (mzda · 12)`. Je to počet ročních hrubých mezd potřebných na byt 70 m², takže vyšší číslo znamená horší dostupnost.

<!-- EDA1 -->
## 2. Průzkumná analýza
### 2.1 Popisné statistiky

Z tabulek níže je hned vidět, že Praha je extrémní pozorování. Má hustotu 2 836 obyv./km², zatímco jinde je to nejvýše 217, a byty v ní stojí 131,5 tis. Kč/m² při mediánu krajů 56,7 tis. Výsledky proto uvádíme i bez ní.

Ceny se mezi kraji liší mnohem víc než mzdy. Variační koeficient je u cen 35 % a u mezd 11 %, bez Prahy 17 % a 4 %. Rozdíly v dostupnosti jsou tedy dané hlavně cenami. V roce 2025 bylo na byt potřeba od 5,5 roční mzdy v Ústeckém kraji po 12,2 v Praze, druhý nejhorší je Jihomoravský kraj (10,0).

Mezi lety 2019 a 2025 se ceny mimo Prahu zhruba zdvojnásobily (1,9–2,2×, v Praze 1,7×), ale mzdy vzrostly jen asi 1,4×. Dostupnost se tak zhoršila ve všech krajích.

<!-- MAPY -->
### 2.2 Mapy krajů
Nejdražší byty jsou v Praze a v Jihomoravském kraji, nejlevnější v Karlovarském a Ústeckém. Když porovnáme mapu hustoty s mapou dokončené výstavby, neshodují se.

<!-- CAS -->
### 2.3 Výstavba v čase
Nejvíc bytů na obyvatele dlouhodobě dokončují Středočeský kraj (průměr 4,6), Praha (4,4) a Plzeňský kraj (4,0), nejméně Ústecký (1,6). Jeden rok ale může kolísat, u otázky 2 proto pro kontrolu počítáme i s průměrem 2019–2025.

<!-- KORELACE -->
### 2.4 Korelace

Pearsonova korelace hustoty s cenou je 0,91, Spearmanova ale jen 0,04. Vysoké Pearsonovo číslo vytváří samotná Praha, a proto jsou v heatmapě Spearmanovy korelace. Podobné je to s přenocováním na obyvatele, které má s hustotou Pearsona 0,86, ale Spearmana jen 0,01. Přenocování se podrobně věnuje otázka 4.

Souvislost hustoty s dostupností jsme neprokázali (Spearman 0,10, p = 0,74; bez Prahy −0,13, p = 0,68; výpočet je v části 3).

Silně naopak souvisí cena bytu s dokončenou výstavbou (0,86, bez Prahy 0,84). Víc se tedy staví tam, kde jsou byty drahé, ale co je příčina a co následek, z toho určit nejde. Nezaměstnanost souvisí s výstavbou i cenou záporně (Spearman −0,77 a −0,78).

U mezd je potřeba myslet na to, že se počítají podle místa pracoviště. Ze Středočeského kraje se hodně dojíždí do Prahy, takže tam mzda příjmům obyvatel přesně neodpovídá.

V bodových grafech s cenou jsou popsané jen kraje mimo hustý shluk, jinak by se popisky překrývaly.

<!-- Q2 -->
## 3. Otázka 2: závislost výstavby na hustotě

Hustotu zkoušíme v původní i v logaritmické škále, zvlášť pro dokončené a zahájené byty a vždy s Prahou i bez ní.

**Dokončené byty.** Žádný model není významný (p od 0,18 do 0,56) a R² je nejvýše 0,14. Průměr za roky 2019–2025 dopadl stejně: Spearman −0,08 (p = 0,78), bez Prahy −0,32 (p = 0,29). Když v datech za rok 2025 postupně vynecháme vždy jeden kraj, zůstává Spearman hustoty s dokončenými byty mezi −0,23 a +0,16.

**Zahájené byty.** U obyčejné regrese vyšel významně jediný model, a to s lineární hustotou a všemi 14 kraji (p = 0,018, R² = 0,38). Ten ale stojí jen na Praze, její Cookova vzdálenost je v řádu stovek. Po logaritmování je p = 0,08 a bez Prahy se znaménko otočí. Pokud vynecháme Prahu i Středočeský kraj, vychází Spearman −0,58 (p = 0,048). Testů ale děláme hodně a tyto dva kraje jsme vyřadili až dodatečně, takže to za důkaz nepovažujeme.

**Předpoklady.** Breuschův–Paganův test heteroskedasticitu neukazuje. Shapirův–Wilkův test normalitu reziduí většinou nezamítá, výjimkou je lineární model zahájených bytů bez Prahy (p = 0,048). Hlavní problém je vlivné pozorování, protože Praha má i po logaritmování Cookovu vzdálenost daleko nad 1. Multikolinearitu u jednoho prediktoru řešit nemusíme.

**Robustní regrese.** Huberova regrese vede u dokončených bytů ke stejnému závěru (p = 0,29, bez Prahy 0,42). U zahájených bytů bez Prahy ale naznačuje záporný vztah (koeficient −2,86, p = 0,02). Obyčejná regrese ani Spearman ho na 5% hladině nepotvrzují a máme jen 13 pozorování a hodně testů, proto ho nebereme jako prokázaný. Huberova metoda navíc tlumí jen velká rezidua a před vlivem extrémní hustoty Prahy nechrání. Rozhodující je pro nás proto výpočet bez Prahy.

<!-- Q3 -->
## 4. Otázka 3: jsou husté kraje těmi, kde se hodně staví?

### 4.1 Porovnání pořadí

V našich datech pro to oporu nemáme. Spearmanova korelace pořadí podle hustoty a podle dokončené výstavby je −0,01 (p = 0,98), u zahájené −0,20 (p = 0,49). Stejný závěr platí v každém roce 2019–2025.

Praha a Jihomoravský kraj jsou husté a zároveň se v nich hodně staví. Moravskoslezský kraj je ale v hustotě 2. a v dokončených bytech až 13., Ústecký je 4. a 14. Obráceně je na tom Plzeňský kraj, který je v hustotě 12. a v dokončených bytech 3. U zahájených bytů je podobný případ Jihočeský kraj (14. a 2.).

Při 14 pozorováních má test malou sílu. Přibližný 95% interval pro ρ = −0,01 sahá zhruba od −0,54 do 0,53, takže nemůžeme vyloučit ani středně silný vztah.

<!-- SHLUKY -->
### 4.2 Shlukování a PCA

Kraje shlukujeme podle logaritmu hustoty a podle dokončených a zahájených bytů na 1000 obyvatel. Proměnné jsme standardizovali, použili Wardovu metodu a výsledek zkontrolovali pomocí k-means. Ceny a mzdy jsme do shlukování schválně nedali, abychom na nich potom mohli skupiny porovnat.

Nejvyšší silhouette má k = 2, to ale jen oddělí Prahu od zbytku. Zvolili jsme proto k = 3 (bez Prahy mají k = 2 a k = 3 u k-means téměř stejnou silhouette, 0,35 a 0,33). Vyšly tyto skupiny:

1. intenzivní výstavba: Středočeský, Jihočeský, Plzeňský a Jihomoravský kraj
2. slabší výstavba: ostatních devět krajů
3. Praha

Hierarchické shlukování a k-means se shodují a podobné skupiny dává i průměr 2019–2025 (ARI = 0,74). Když ale vyřadíme Prahu, kraje se přeskupí (ARI = 0,45). Skupiny proto berte jako popis, ne jako pevnou typologii.

V PCA se všemi 14 kraji vysvětlují první dvě osy 91 % variability. PC1 (67 %) roste se všemi třemi znaky, nejvíc s výstavbou. PC2 (24 %) odlišuje husté kraje od těch, kde se hodně dokončuje. Bez Prahy vysvětluje PC1 61 % a PC2 28 % a hustota jde na PC1 proti výstavbě (zátěže −0,44 proti 0,60 a 0,67). I tady je vidět, že kladnou souvislost hustoty s výstavbou vytváří Praha.

<!-- TESTY -->
### 4.3 Liší se skupiny cenou, mzdou a dostupností?

Praha je ve shluku sama, takže do testu nevstupuje. Test vybíráme podle normality a podle shody rozptylů.

**Shluky ze všech 14 krajů.** Porovnáváme dvě skupiny o 4 a 9 krajích. Kraje s intenzivní výstavbou mají podle Mannova–Whitneyova testu vyšší ceny (p = 0,006) a horší dostupnost (p = 0,02). Welchův test by ale dal u cen p = 0,08 a u dostupnosti p = 0,12, takže výsledek závisí na tom, který test zvolíme. Ani u mezd se testy neshodnou (Welch p = 0,08, Kruskal–Wallis p = 0,02).

**Shluky bez Prahy.** Tady vznikly tři jiné skupiny. Rozdíl v cenách ani v dostupnosti u nich významný není (p = 0,07 a 0,18). U mezd vychází ANOVA významně (p = 0,0007), neparametrický test ne (p = 0,08). V jedné skupině jsou ale jen dva kraje (Středočeský a Jihomoravský), a její normalitu tak nejde ověřit.

Závěr, že se skupiny liší, tedy není robustní. Skupiny jsou malé a testů jsme udělali několik bez korekce na vícenásobné testování. Shluky navíc vznikly z výstavby, která s cenou silně koreluje (0,86), takže rozdíl v cenách není nezávislý důkaz.

<!-- SOUHRN -->
## 5. Shrnutí a omezení

U otázky 2 jsme kladnou závislost výstavby na hustotě neprokázali, zdánlivý kladný vztah vytváří Praha. U zahájených bytů mimo Prahu data spíše naznačují vztah opačný, ale ne průkazně. U otázky 3 vyšlo, že husté kraje nejsou obecně těmi s intenzivní výstavbou.

Výsledky mají několik omezení. Máme jen 14 pozorování a chybí rok 2018. Příjmy zastupuje mzda podle pracoviště, ne příjmy domácností. Údaje za celé kraje skrývají rozdíly uvnitř nich (ekologický klam). Počet bytů nezohledňuje jejich velikost a výstavba je vedena podle stavebního úřadu. V řadě obyvatel je zlom v letech 2021 a 2022. A korelace neznamená příčinu.

Poslední buňka ukládá `data/hustota_vystavba.csv` a `data/shluky_kraju.csv` pro ostatní části týmu.
