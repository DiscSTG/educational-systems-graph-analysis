# Analiza različitih obrazovnih sustava primjenom teorije grafova

Projekt iz kolegija *Diskretne strukture s teorijom grafova*. Tri skupa podataka o učenju modeliraju se kao bipartitni grafovi korisnika i resursa, analiziraju se zasebno i zatim uspoređuju.

## Struktura

```
data/
  raw/          izvorni podaci (nisu u repozitoriju)
    FOI/          Moodle zapisi jednog kolegija
    OULAD/        Open University Learning Analytics Dataset
    PISA/         PISA 2025 javne datoteke (učenici, škole, codebook)
  processed/    obrađeni podaci i rezultati (nisu u repozitoriju)
notebooks/
  FOI/          analiza FOI kolegija (01–06)
  OULAD/        analiza OULAD-a (01–06)
  PISA/         analiza PISA 2025 za Hrvatsku (01–06) i pomoćni modul pisa_utils.py
  COMPARISON/   usporedba triju skupova podataka
```

Analize pojedinih skupova su samostalne. Usporedba FOI, OULAD i PISA grafova nalazi se isključivo u `notebooks/COMPARISON/01_dataset_comparison.ipynb`.

## Podaci

Izvorni i obrađeni podaci ne nalaze se u repozitoriju (`.gitignore`). Za izvršavanje ih treba smjestiti u `data/raw/FOI/`, `data/raw/OULAD/` i `data/raw/PISA/`. PISA datoteke su javne datoteke OECD-a (`CY09_MS_STU_PUF`, `CY09_MS_SCH_PUF`) i codebook `PISA2025_Codebook.xlsx`.

## Redoslijed izvršavanja

- **PISA:** `01` → `06` redom. Notebook 01 sprema dekodirane hrvatske podatke u `data/processed/PISA/`, notebookovi 02, 04 i 05 spremaju rezultate u `data/processed/PISA/results/`, a 06 ih prikazuje.
- **COMPARISON:** nakon PISA notebookova 01–04. Grafove FOI-ja, OULAD-a i PISA-e gradi izvršavanjem notebookova `FOI/03`, `OULAD/03` i `PISA/03` u zasebnom imenskom prostoru, a za provjeru koristi izvršene izlaze notebooka `OULAD/04` i spremljene rezultate notebooka `PISA/04`. Rezultate sprema u `data/processed/COMPARISON/`.

Notebookovi se izvršavaju iz bilo kojeg poddirektorija repozitorija: korijen projekta pronalazi se prema mapama `data/raw` i `notebooks`.

**Poznato ograničenje:** notebookovi 04–06 u mapama `FOI/` i `OULAD/` traže prethodne notebookove u mapi `notebooks/` bez podmape skupa podataka (npr. `notebooks/03_graph_modeling.ipynb`), pa se u sadašnjoj strukturi ne mogu ponovno izvršiti bez izmjene putanja. Njihovi spremljeni izlazi su iz ranijeg izvršavanja.

## Okruženje

Python s paketima `pandas`, `numpy`, `scipy`, `networkx`, `scikit-learn`, `matplotlib`, `joblib`, `pyreadstat` (čitanje PISA SPSS datoteka) i `openpyxl` (codebook) te Jupyter za izvršavanje notebookova.
