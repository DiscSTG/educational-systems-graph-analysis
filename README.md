# Analiza različitih obrazovnih sustava primjenom teorije grafova

*Graph-based analysis and comparison of educational systems using network science, data visualization, and machine learning.*

Projekt iz kolegija *Diskretne strukture s teorijom grafova*. Tri skupa podataka o učenju modeliraju se kao bipartitni grafovi korisnika i resursa, analiziraju se zasebno i zatim uspoređuju.

## Struktura

```
data/
  raw/          izvorni podaci (nisu u repozitoriju)
    FOI/          Moodle zapisi jednog kolegija (anonimizirani_moodle/, lrs_statements/)
    OULAD/        Open University Learning Analytics Dataset (CSV datoteke)
    PISA/         PISA 2025 javne datoteke (učenici, škole, codebook)
  processed/    obrađeni podaci i rezultati (nisu u repozitoriju)
    PISA/         dekodirani hrvatski podaci; results/ s rezultatima notebookova 02, 04 i 05
    COMPARISON/   mjere iz usporednog notebooka
notebooks/
  FOI/          analiza FOI kolegija (01–06) i analiza epistemičkih mreža (07)
  OULAD/        analiza OULAD-a (01–06) i analiza epistemičkih mreža (07)
  PISA/         analiza PISA 2025 za Hrvatsku (01–06), analiza u stilu ENA-e (07) i pomoćni modul pisa_utils.py
  COMPARISON/   usporedba strukturnih mjera (01) i završna sinteza triju konteksta (02)
  ena_utils.py  pomoćni modul za analizu epistemičkih mreža (ENA)
```

Analize pojedinih skupova su samostalne. Usporedba triju skupova nalazi se u mapi `notebooks/COMPARISON/`:

- `01_dataset_comparison.ipynb` računa sedam strukturnih mjera binarnih grafova istom funkcijom za FOI, 22 OULAD izvedbe i PISA-u i razlikuje matematičku, konstrukcijsku i interpretacijsku usporedivost;
- `02_cross_context_synthesis.ipynb` povezuje rezultate grafova, ENA i ENA-style analiza i modela strojnog učenja svih triju konteksta. Ne provodi nove analize: vrijednosti čita iz spremljenih izlaza izvršenih notebookova i provjerava ih prema očekivanim vrijednostima.

Iznimka su `OULAD/04` i `OULAD/05`, koji su prije PISA dijela usporedili OULAD s FOI-jem i zato izvršavaju FOI notebookove.

## Tijek analize

Sve tri cjeline slijede isti tijek:

| Korak | FOI i OULAD | PISA |
|---|---|---|
| 01 | istraživanje skupa podataka: tablice, nedostajuće vrijednosti, konzistentnost | istraživanje i izdvajanje hrvatskih podataka |
| 02 | analiza zapisa aktivnosti i pravila agregacije | statistička analiza rezultata (program, spol, ESCS, razlike među školama) uz težine i plausible values |
| 03 | izgradnja bipartitnog grafa student–materijal | izgradnja bipartitnog grafa učenik–digitalni zadatak |
| 04 | analiza grafa: stupnjevi, centralnosti, projekcije | analiza grafa: stupnjevi, projekcija, zajednice, ugniježđenost, razlike među školama |
| 05 | predviđanje ishoda iz rane aktivnosti i usporedba modela strojnog učenja | predviđanje rezultata ispod razine 2 i usporedba modela |
| 06 | vizualni pregled rezultata | vizualni pregled rezultata |

- **FOI:** Moodle zapisi aktivnosti i ocjene jednog kolegija Fakulteta organizacije i informatike. Graf povezuje sudionike kolegija s Moodle modulima; težina brida je broj aktivnih dana.
- **OULAD:** *Open University Learning Analytics Dataset* – registracije, ishodi, procjene i dnevni zapisi aktivnosti u VLE-u za 22 izvedbe 7 kolegija na daljinu. Za svaku izvedbu gradi se zaseban graf studenata i VLE materijala, s brojem aktivnih dana kao težinom brida.
- **PISA:** upitnik PISA 2025 za petnaestogodišnjake u Hrvatskoj. Graf povezuje učenike s 15 vrsta digitalnih nastavnih zadataka (pitanje ST436); brid je iskaz „barem ponekad”.

FOI ima i dodatni notebook `07_foi_ena.ipynb` izvan zajedničkog tijeka. Primjenjuje analizu epistemičkih mreža (engl. *Epistemic Network Analysis*, ENA) na Moodle zapise: aktivnosti se kodiraju u četiri vrste (materijali, provjere, projekt, praćenje napretka), a za iste studente uspoređuje se koje se vrste aktivnosti pojavljuju zajedno unutar sesija u prvoj i drugoj fazi kolegija (do prvog, odnosno drugog kolokvija). Uz glavni permutacijski test uključuje provjere po bridovima, test koji uzima u obzir projektne timove i analize osjetljivosti na prag uključivanja i kodiranje. Implementacija je pojednostavljena ENA, bez ko-registriranih položaja čvorova.

OULAD ima dodatni notebook `07_oulad_ena.ipynb`, također izvan zajedničkog tijeka. Ispituje razlikuju li se studenti s uspješnim (`Pass`, `Distinction`) i neuspješnim (`Fail`, `Withdrawn`) ishodom po tome koje vrste aktivnosti u VLE-u koriste istoga dana u ranom razdoblju kolegija.

- **Podaci:** kolegij FFF, sve četiri izvedbe, samo prva registracija svakog studenta (6 430 studenata).
- **Rani prozor:** do prvog roka ocjenjivane procjene, kao u `OULAD/02` i `OULAD/05`.
- **Kodovi:** sedam vrsta aktivnosti (`forumng`, `oucontent`, `ouwiki`, `page`, `quiz`, `resource`, `url`); `homepage` je izostavljen, a `subpage` se koristi samo u analizi osjetljivosti.
- **Stanza:** studentski dan. Glavni prag uključivanja je barem jedan dan s dva koda (6 184 studenta), a prag 3 služi kao analiza osjetljivosti.
- **Test:** oznake ishoda permutiraju se unutar izvedbe.

Glavni rezultati:

- Mreže uspješnih i neuspješnih studenata razlikuju se (p < 0,001) u svakoj od četiriju izvedbi, a razlika ne ovisi o pragu 3 ni o uključivanju `subpage`.
- U mrežama uspješnih relativno veći udio imaju parovi sadržaja s forumom, wikijem, poveznicama i kvizom, a u mrežama neuspješnih parovi s vrstom `page`. Značenje te vrste („statične stranice”) samo je pretpostavka izvedena iz naziva.
- Učinci po bridu su mali, a skupine se jako preklapaju.
- Dio razlike povezan je s količinom aktivnosti, a dvije provjere to mjere na različite načine:
  - **kontrola broja aktivnih dana** (usporedba studenata iste izvedbe i sličnog broja dana): ostaje oko 45 % razlike, i dalje značajno;
  - **kvantilno uparivanje broja dana** (uspješnima se broj dana smanji na raspodjelu neuspješnih): ostaje oko 91 % razlike.

  Razlike vezane uz `page` zadržavaju se u obje provjere, a prednost uspješnih na bridu foruma i sadržaja većim je dijelom povezana s aktivnošću.

Ovo je pojednostavljena analiza u stilu ENA-e s dnevnim stanzama, bez redoslijeda unutar dana, a ne metodološki ista reprodukcija FOI ENA postupka. Ograničenja:

- selektivno isključivanje: isključeni su gotovo samo neuspješni studenti;
- samo jedan kolegij i četiri izvedbe;
- nedokumentirano značenje vrsta aktivnosti;
- rezultati opisuju povezanost, a ne uzročnost.

PISA ima dodatni notebook `07_pisa_ena_style.ipynb`, izvan zajedničkog tijeka. Ispituje razlikuju li se obrazovni programi (gimnazije, četverogodišnji i petogodišnji strukovni, trogodišnji strukovni) po tome koje digitalne aktivnosti učenici prijavljuju zajedno. PISA podaci nemaju vremenski slijed ni sesije, pa to nije ENA nego analiza u stilu ENA-e: stanza je odgovor jednog učenika na pitanje ST436.

- **Kontrola stupnja i učestalosti:** mreža programa uspoređuje se s curveball nul-modelom koji unutar programa čuva broj aktivnosti svakog učenika i učestalost svake aktivnosti (omjer opaženog i očekivanog zajedničkog pojavljivanja).
- **Nesigurnost:** težine `W_FSTUWT`, 80 BRR-Fay replika, 10 plausible values uz Rubinova pravila i Holmova korekcija.
- **Glavni rezultat:** programi se jako razlikuju po učestalosti aktivnosti i raspodjeli njihova broja, ali nijedna od 315 razlika omjera nije značajna nakon Holmove korekcije. Razlika u strukturi zajedničkog prijavljivanja nije utvrđena, uz ograničenu snagu testa.
- **Ograničenja:** potpuni odgovor na svih 15 stavki daje 84,8 % gimnazijalaca i 56,1 % učenika trogodišnjih strukovnih programa; jednolični odgovori; program se gotovo poklapa sa školom.

Pomoćni modul `notebooks/PISA/pisa_utils.py` koriste svi PISA notebookovi: putanje podataka, dekodiranje nedostajućih vrijednosti, ponderirane statistike, BRR uz plausible values, Holmova korekcija, Gini koeficijenti i grafovske značajke učenika.

Pomoćni modul `notebooks/ena_utils.py` sadrži funkcije koje koriste oba ENA notebooka (`FOI/07` i `OULAD/07`): akumulaciju zajedničkih pojavljivanja kodova po stanzi, normalizaciju, SVD, permutacijski test razlike sredina (uz mogućnost zajedničke zamjene predznaka unutar klastera), testove po bridovima s Holmovom korekcijom i bootstrap intervalima te crtanje mreža.

## Podaci

Izvorni i obrađeni podaci ne nalaze se u repozitoriju (`data/raw/` i `data/processed/` su u `.gitignore`).

- **Izvorni podaci** smještaju se lokalno; notebookovi ih samo čitaju:

  | Izvor | Lokacija |
  |---|---|
  | FOI | `data/raw/FOI/anonimizirani_moodle/` (`logs_anonymized.csv`, `grades_anonymized.csv`) |
  | OULAD | `data/raw/OULAD/` (`courses.csv`, `assessments.csv`, `vle.csv`, `studentInfo.csv`, `studentRegistration.csv`, `studentAssessment.csv`, `studentVle.csv`) |
  | PISA | `data/raw/PISA/` (javne datoteke OECD-a `CY09_MS_STU_PUF/`, `CY09_MS_SCH_PUF/` i codebook `PISA2025_Codebook.xlsx`) |
- **Obrađene podatke** pišu samo PISA notebookovi 01, 02, 04 i 05 (`data/processed/PISA/`) i `COMPARISON/01` (`data/processed/COMPARISON/`). FOI i OULAD notebookovi ne spremaju obrađene podatke: kasniji notebookovi ponovno izvršavaju ranije.
- **Spremljeni izlazi notebookova** (ispisi i tablice u datotekama `.ipynb`) jesu u repozitoriju. Na njima se temelji `COMPARISON/02`, pa se on, za razliku od ostalih notebookova, može izvršiti na čistom klonu bez mape `data/`.

## Redoslijed izvršavanja i ovisnosti

Unutar svakog skupa notebookovi se izvršavaju redom `01` → `06`. Neki notebookovi izvršavaju kodne ćelije drugih notebookova u zasebnom imenskom prostoru (ispisi i slike se potiskuju) ili čitaju njihove spremljene izlaze:

| Notebook | Ovisi o |
|---|---|
| `FOI/01`, `FOI/02`, `FOI/03` | `data/raw/FOI/` |
| `FOI/04` | izvršava `FOI/03` |
| `FOI/05` | izvršava `FOI/03`; čita `data/raw/FOI/anonimizirani_moodle/grades_anonymized.csv` |
| `FOI/06` | izvršava `FOI/04` i `FOI/05` bez permutacijskog testa, čiji se rezultat čita iz **spremljenog izlaza** `FOI/05` |
| `FOI/07` | `data/raw/FOI/anonimizirani_moodle/` (zapisi i ocjene); uvozi `notebooks/ena_utils.py` |
| `OULAD/01`, `OULAD/02`, `OULAD/03` | `data/raw/OULAD/` |
| `OULAD/04` | izvršava `OULAD/03` i `FOI/03` |
| `OULAD/05` | izvršava `OULAD/03` i `FOI/05` (bez permutacijskog testa; rezultat iz spremljenog izlaza `FOI/05`) |
| `OULAD/06` | izvršava `OULAD/04` (međupoloženost se ne računa ponovno) |
| `OULAD/07` | `data/raw/OULAD/` (`courses`, `assessments`, `vle`, `studentInfo`, `studentRegistration`, `studentVle`); uvozi `notebooks/ena_utils.py` |
| `PISA/01` | `data/raw/PISA/`; piše `data/processed/PISA/hrv_*.pkl` |
| `PISA/02` | `data/processed/PISA/`; piše `results/02_statistical_results.pkl` |
| `PISA/03` | `data/processed/PISA/` |
| `PISA/04`, `PISA/05` | izvršavaju `PISA/03`; pišu `results/04_graph_results.pkl` i `results/05_ml_results.pkl` |
| `PISA/06` | izvršava `PISA/03`; čita rezultate notebookova `02`, `04` i `05` |
| `PISA/07` | `data/processed/PISA/hrv_students.pkl` i `hrv_metadata.pkl` (iz `PISA/01`), `data/raw/PISA/PISA2025_Codebook.xlsx`; uvozi `pisa_utils.py`; ne sprema rezultate |
| `COMPARISON/01` | izvršava `FOI/03`, `OULAD/03` i `PISA/03`; za provjeru čita `results/04_graph_results.pkl` i spremljene izlaze `OULAD/04`; piše `data/processed/COMPARISON/01_structure_measures.pkl` |
| `COMPARISON/02` | samo **spremljeni izlazi** notebookova `FOI/03`, `FOI/05`, `FOI/07`, `OULAD/04`, `OULAD/05`, `OULAD/07`, `PISA/03`, `PISA/04`, `PISA/05`, `PISA/07` i `COMPARISON/01`; ne čita `data/` i ništa ne sprema |

Potreban redoslijed je zato **FOI 01–07 → OULAD 01–07 → PISA 01–07 → COMPARISON 01 → COMPARISON 02**. `FOI/05` mora biti izvršen prije `FOI/06` i `OULAD/05`, a `OULAD/04` prije `COMPARISON/01`. `FOI/07` i `OULAD/07` ne ovise o drugim notebookovima, a `PISA/07` samo o podacima iz `PISA/01`. `COMPARISON/02` izvršava se posljednji: ako se neki izvorni notebook ponovno izvrši i njegov se rezultat promijeni, provjere u `COMPARISON/02` javljaju neslaganje i notebook se zaustavlja.

Notebookovi se pokreću iz bilo kojeg poddirektorija repozitorija: korijen projekta pronalazi se prema mapama `data/raw` i `notebooks` (`COMPARISON/02` prema mapi `notebooks` i datoteci `README.md`, jer ne treba podatke). Svi notebookovi izvršeni su u ovoj strukturi direktorija od početka do kraja (`jupyter nbconvert --execute`) bez pogrešaka.

**Što član tima treba pribaviti:** za sve notebookove osim `COMPARISON/02` potrebni su izvorni podaci u `data/raw/` (tablica u odjeljku *Podaci*). Obrađene podatke u `data/processed/` stvaraju sami notebookovi (`PISA/01`, `PISA/02`, `PISA/04`, `PISA/05` i `COMPARISON/01`) pa se ne pribavljaju zasebno. `COMPARISON/02` treba samo repozitorij i Python okruženje.

## Okruženje

Python s paketima `pandas`, `numpy`, `scipy`, `networkx`, `scikit-learn`, `matplotlib`, `joblib`, `pyreadstat` (čitanje PISA SPSS datoteka) i `openpyxl` (codebook) te Jupyter za izvršavanje notebookova.

## Licenca

Vidi datoteku `LICENSE`.
