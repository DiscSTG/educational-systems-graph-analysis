"""Zajedničke definicije i metodološke funkcije za PISA 2025 notebookove (01–06).

Sve veličine koje se koriste u više notebookova (posebni kodovi nedostajućih vrijednosti,
plausible values, BRR-Fay standardne pogreške, granica razine 2, skupine programa i
oznake digitalnih zadataka) definirane su samo ovdje, kako bi bile izračunate na isti način.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

# ---------------------------------------------------------------------------
# Putanje
# ---------------------------------------------------------------------------

COUNTRY = "HRV"


def find_project_root(start: Path | None = None) -> Path:
    """Korijen repozitorija: prvi nadređeni direktorij s mapama data/raw/PISA i notebooks."""
    start = Path.cwd() if start is None else Path(start)
    for candidate in (start, *start.parents):
        if (candidate / "data" / "raw" / "PISA").is_dir() and (candidate / "notebooks").is_dir():
            return candidate
    raise FileNotFoundError(
        "Nije pronađen korijenski direktorij projekta s mapama data/raw/PISA i notebooks. "
        "Pokrenite Jupyter iz repozitorija ili nekog od njegovih poddirektorija."
    )


def pisa_paths(root: Path) -> dict[str, Path]:
    """Izvorne datoteke (samo za čitanje) i direktorij obrađenih podataka (ignoriran u Gitu)."""
    raw = root / "data" / "raw" / "PISA"
    processed = root / "data" / "processed" / "PISA"
    return {
        "raw": raw,
        "student_sav": raw / "CY09_MS_STU_PUF" / "CY09_MS_STU_PUF.sav",
        "school_sav": raw / "CY09_MS_SCH_PUF" / "CY09_MS_SCH_PUF.sav",
        "codebook": raw / "PISA2025_Codebook.xlsx",
        "processed": processed,
        "students": processed / "hrv_students.pkl",
        "schools": processed / "hrv_schools.pkl",
        "metadata": processed / "hrv_metadata.pkl",
        "results": processed / "results",
    }


def require_processed(paths: dict[str, Path]) -> None:
    """Notebookovi 02–06 čitaju podatke koje izdvaja notebook 01."""
    missing = [p for key in ("students", "schools", "metadata") if not (p := paths[key]).is_file()]
    if missing:
        raise FileNotFoundError(
            "Nedostaju obrađeni podaci iz notebooka 01_pisa_exploration.ipynb: "
            + ", ".join(str(p.name) for p in missing)
            + ". Najprije izvršite taj notebook."
        )


# ---------------------------------------------------------------------------
# Posebni kodovi nedostajućih vrijednosti
# ---------------------------------------------------------------------------

# SPSS datoteke za svaku varijablu deklariraju raspone korisnički definiranih nedostajućih
# vrijednosti (missing ranges, npr. 95–99, 5–9, 995–999, 9997). Podaci se čitaju s
# user_missing=True, pa su kodovi sačuvani kao brojevi i može se razlikovati vrsta
# nedostajanja (npr. 97 "not administered" i 99 "no response"). Dekodiranje se provodi
# prema deklariranim rasponima; oznake vrijednosti služe samo za imenovanje vrste koda.
# Pravilo prema oznakama nije pouzdano: "Not applicable" je u nekim pitanjima valjana
# kategorija odgovora (npr. ST322 = 6, SC200 = 3), a neki kodovi nemaju oznaku (PRO*).
MISSING_LABEL_PATTERN = re.compile(
    r"valid skip|system missing|not administered|not applicable|invalid|no response|^missing\b",
    flags=re.IGNORECASE,
)


def label_missing_codes(value_labels: dict | None) -> list[float]:
    """Vrijednosti čija oznaka opisuje nedostajući odgovor (samo za usporedbu pravila)."""
    if not value_labels:
        return []
    return sorted(
        float(code) for code, label in value_labels.items()
        if isinstance(code, (int, float)) and MISSING_LABEL_PATTERN.search(str(label))
    )


def declared_missing_mask(values: pd.Series, ranges: list[dict] | None) -> np.ndarray:
    """Logička maska vrijednosti unutar deklariranih SPSS raspona nedostajućih vrijednosti."""
    mask = np.zeros(len(values), dtype=bool)
    if not ranges or not pd.api.types.is_numeric_dtype(values):
        return mask
    array = values.to_numpy(dtype=float)
    for rng in ranges:
        mask |= (array >= float(rng["lo"])) & (array <= float(rng["hi"]))
    return mask


def decode_missing(df: pd.DataFrame, missing_ranges: dict[str, list[dict]],
                   value_labels: dict[str, dict]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Zamjenjuje deklarirane nedostajuće vrijednosti s NaN; vraća i izvještaj po varijabli i kodu."""
    decoded = df.copy()
    rows = []
    for column in df.columns:
        mask = declared_missing_mask(df[column], missing_ranges.get(column))
        if not mask.any():
            continue
        labels = value_labels.get(column) or {}
        for code, count in df.loc[mask, column].value_counts().items():
            rows.append({"varijabla": column, "kod": float(code),
                         "oznaka": str(labels.get(float(code), "neoznačeni kod")).lower(), "broj": int(count)})
        decoded.loc[mask, column] = np.nan
    report = pd.DataFrame(rows, columns=["varijabla", "kod", "oznaka", "broj"])
    return decoded, report


# ---------------------------------------------------------------------------
# Plausible values, težine i BRR-Fay
# ---------------------------------------------------------------------------

N_PV = 10
N_REP = 80
FAY_K = 0.5
FINAL_WEIGHT = "W_FSTUWT"
REP_WEIGHTS = [f"W_FSTURWT{r}" for r in range(1, N_REP + 1)]
DOMAINS = {
    "MATH": "matematika",
    "READ": "čitanje",
    "SCIE": "prirodoslovlje",
    "CMPS": "računalno rješavanje problema",
}
# Granica razine 2 matematičke pismenosti. NCVVO, nacionalno izvješće PISA 2025 (2026.):
# "Učenici koji su ostvarili manje od 420 bodova nalaze se ispod osnovne razine
# matematičke pismenosti (razina 2)."
LEVEL2_MATH = 420.0


def pv_columns(domain: str) -> list[str]:
    """Nazivi deset plausible values za područje (npr. PV1MATH ... PV10MATH)."""
    return [f"PV{m}{domain}" for m in range(1, N_PV + 1)]


def weight_matrix(df: pd.DataFrame) -> np.ndarray:
    """Matrica n × 81: završna težina, zatim 80 replikacijskih težina."""
    return df[[FINAL_WEIGHT, *REP_WEIGHTS]].to_numpy(dtype=float)


@dataclass
class Estimate:
    """Rezultat procjene uz BRR-Fay i (ako postoje) plausible values."""

    estimate: np.ndarray          # prosjek procjena preko PV-ova
    se: np.ndarray                # ukupna standardna pogreška
    se_sampling: np.ndarray       # dio zbog uzorkovanja (prosjek BRR varijanci po PV-ovima)
    var_imputation: np.ndarray    # varijanca između PV-ova (B)
    per_pv: np.ndarray            # procjena za svaki PV (M × p)

    def table(self, names=None) -> pd.DataFrame:
        names = list(range(len(self.estimate))) if names is None else list(names)
        z = np.divide(self.estimate, self.se, out=np.full_like(self.estimate, np.nan), where=self.se > 0)
        return pd.DataFrame({
            "procjena": self.estimate,
            "SE": self.se,
            "SE uzorkovanja": self.se_sampling,
            "z": z,
            "p": 2 * stats.norm.sf(np.abs(z)),
        }, index=names)


def brr_pv(df: pd.DataFrame, statistic, pv_domain: str | list[str] | None = None) -> Estimate:
    """Procjena statistike uz 80 BRR-Fay replikacija i Rubinova pravila za plausible values.

    statistic(df, w, y) vraća skalar ili 1D niz; w je vektor težina (završna ili replikacijska),
    a y vrijednosti jednog plausible valuea (None ako statistika ne koristi PV).

    Za svaki PV m: theta_m = statistika sa završnom težinom, a varijanca uzorkovanja
        U_m = sum_r (theta_{m,r} - theta_m)^2 / (R (1 - k)^2),  R = 80, k = 0,5.
    Kombinacija: theta = mean_m theta_m, U = mean_m U_m, B = var_m(theta_m) (ddof = 1),
        V = U + (1 + 1/M) B.
    """
    W = weight_matrix(df)
    if pv_domain is None:
        columns = [None]
    elif isinstance(pv_domain, str):
        columns = pv_columns(pv_domain)
    else:
        columns = list(pv_domain)
    estimates, sampling = [], []
    for column in columns:
        y = None if column is None else df[column].to_numpy(dtype=float)
        theta = np.array([np.atleast_1d(statistic(df, W[:, r], y)) for r in range(W.shape[1])], dtype=float)
        estimates.append(theta[0])
        sampling.append(((theta[1:] - theta[0]) ** 2).sum(axis=0) / (N_REP * (1 - FAY_K) ** 2))
    estimates = np.array(estimates)
    sampling = np.array(sampling)
    M = len(columns)
    U = sampling.mean(axis=0)
    B = estimates.var(axis=0, ddof=1) if M > 1 else np.zeros_like(U)
    V = U + (1 + 1 / M) * B if M > 1 else U
    return Estimate(estimates.mean(axis=0), np.sqrt(V), np.sqrt(U), B, estimates)


# ---------------------------------------------------------------------------
# Ponderirane statistike (koriste se unutar brr_pv)
# ---------------------------------------------------------------------------

def wmean(x, w):
    x = np.asarray(x, dtype=float)
    w = np.asarray(w, dtype=float)
    ok = ~np.isnan(x)
    return float(np.sum(w[ok] * x[ok]) / np.sum(w[ok]))


def wvar(x, w):
    x = np.asarray(x, dtype=float)
    w = np.asarray(w, dtype=float)
    ok = ~np.isnan(x)
    m = np.sum(w[ok] * x[ok]) / np.sum(w[ok])
    return float(np.sum(w[ok] * (x[ok] - m) ** 2) / np.sum(w[ok]))


def wquantile(x, w, q):
    """Ponderirani kvantil (interpolacija po kumulativnoj težini, sredina koraka)."""
    x = np.asarray(x, dtype=float)
    w = np.asarray(w, dtype=float)
    ok = ~np.isnan(x)
    order = np.argsort(x[ok])
    xs, ws = x[ok][order], w[ok][order]
    cum = (np.cumsum(ws) - 0.5 * ws) / ws.sum()
    return np.interp(q, cum, xs)


def wcorr(x, y, w):
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    w = np.asarray(w, dtype=float)
    ok = ~(np.isnan(x) | np.isnan(y))
    x, y, w = x[ok], y[ok], w[ok]
    mx, my = np.average(x, weights=w), np.average(y, weights=w)
    cov = np.sum(w * (x - mx) * (y - my))
    return float(cov / np.sqrt(np.sum(w * (x - mx) ** 2) * np.sum(w * (y - my) ** 2)))


def wls(X, y, w):
    """Ponderirana regresija najmanjih kvadrata: koeficijenti (s odsječkom na prvom mjestu) i R²."""
    X = np.column_stack([np.ones(len(y)), np.asarray(X, dtype=float)])
    y = np.asarray(y, dtype=float)
    w = np.asarray(w, dtype=float)
    sw = np.sqrt(w)
    beta, *_ = np.linalg.lstsq(X * sw[:, None], y * sw, rcond=None)
    resid = y - X @ beta
    ybar = np.sum(w * y) / np.sum(w)
    r2 = 1 - np.sum(w * resid ** 2) / np.sum(w * (y - ybar) ** 2)
    return np.append(beta, r2)


def holm(pvalues) -> np.ndarray:
    """Holmova korekcija p-vrijednosti za višestruke usporedbe."""
    p = np.asarray(pvalues, dtype=float)
    order = np.argsort(p)
    adjusted = np.empty_like(p)
    running = 0.0
    for rank, idx in enumerate(order):
        running = max(running, (len(p) - rank) * p[idx])
        adjusted[idx] = min(1.0, running)
    return adjusted


def variance_components(y, w, index, n_groups):
    """Ponderirana dekompozicija varijance na dio između i unutar skupina (metoda momenata).

    index su redni brojevi skupina (npr. škola) 0..n_groups-1. Varijanca unutar skupine
    korigira se za efektivni broj jedinica n_eff = (sum w)^2 / sum w^2, a od opažene varijance
    prosjeka skupina oduzima se očekivana pogreška prosjeka (sigma_W,j / n_eff,j).
    Vraća (sigma2_B, sigma2_W).
    """
    y = np.asarray(y, dtype=float)
    w = np.asarray(w, dtype=float)
    sw = np.bincount(index, w, n_groups)
    sw2 = np.bincount(index, w ** 2, n_groups)
    present = sw > 0
    means = np.divide(np.bincount(index, w * y, n_groups), sw, out=np.zeros(n_groups), where=present)
    grand = np.sum(w * y) / np.sum(w)
    within = np.divide(np.bincount(index, w * (y - means[index]) ** 2, n_groups), sw,
                       out=np.zeros(n_groups), where=present)
    n_eff = np.divide(sw ** 2, sw2, out=np.ones(n_groups), where=present)
    within_unbiased = within * n_eff / np.maximum(n_eff - 1, 1e-9)
    W = sw / sw.sum()
    sigma_w = np.sum(W * within_unbiased)
    sigma_b = np.sum(W * (means - grand) ** 2) - np.sum(W * within_unbiased / n_eff)
    return sigma_b, sigma_w


def gini(values) -> float:
    """Ginijev koeficijent preko sortiranih vrijednosti (0 = jednaka raspodjela); ista formula kao u FOI i OULAD notebookovima."""
    x = np.sort(np.asarray(values, dtype=float))
    n = len(x)
    return float((2 * np.arange(1, n + 1) - n - 1) @ x / (n * x.sum()))


def weighted_gini(values, weights) -> float:
    """Ponderirani Ginijev koeficijent: sum_ij w_i w_j |x_i - x_j| / (2 W^2 mu_w).

    Uz jednake težine jednak je funkciji gini. Koristi se za procjenu populacijske vrijednosti s težinama učenika.
    """
    x = np.asarray(values, dtype=float)
    w = np.asarray(weights, dtype=float)
    order = np.argsort(x, kind="stable")
    x, w = x[order], w[order]
    total = w.sum()
    cumulative = np.cumsum(w)
    pair_sum = 2 * np.sum(w * x * ((cumulative - w) - (total - cumulative)))
    return float(pair_sum / (2 * total ** 2 * (np.sum(w * x) / total)))


# ---------------------------------------------------------------------------
# Programi i digitalni zadaci (ST436)
# ---------------------------------------------------------------------------

# Skupine programa kao u nacionalnom izvješću NCVVO-a; umjetnički programi pripadaju
# skupini četverogodišnjih i petogodišnjih strukovnih programa.
PROGRAM_GROUPS = {
    "191001": "Gimnazije",
    "191002": "Strukovni 4/5-god. i umjetnički",
    "191003": "Strukovni 4/5-god. i umjetnički",
    "191004": "Strukovni 3-god.",
    "191005": "Ostalo",
    "191006": "Ostalo",
}
PROGRAM_ORDER = ["Gimnazije", "Strukovni 4/5-god. i umjetnički", "Strukovni 3-god.", "Ostalo"]
MAIN_PROGRAMS = PROGRAM_ORDER[:3]

TASK_ITEMS = [
    "ST436Q01DA", "ST436Q02DA", "ST436Q03DA", "ST436Q04DA", "ST436Q05DA",
    "ST436Q06DA", "ST436Q07DA", "ST436Q08DA", "ST436Q09DA", "ST436Q10DA",
    "ST436Q11DA", "ST436Q12DA", "ST436Q13DA", "ST436Q14DA", "ST436Q16DA",
]
TASK_LABELS = {
    "ST436Q01DA": "traženje informacija",
    "ST436Q02DA": "procjena kvalitete informacija",
    "ST436Q03DA": "pisanje i uređivanje teksta",
    "ST436Q04DA": "multimedijska prezentacija",
    "ST436Q05DA": "izrada i uređivanje videa",
    "ST436Q06DA": "izrada i uređivanje glazbe",
    "ST436Q07DA": "izrada programa ili aplikacije",
    "ST436Q08DA": "prikupljanje i bilježenje podataka",
    "ST436Q09DA": "izrada web-stranice",
    "ST436Q10DA": "edukativne digitalne igre",
    "ST436Q11DA": "zajednički dokumenti online",
    "ST436Q12DA": "prirodoslovne vježbe online",
    "ST436Q13DA": "programiranje robota",
    "ST436Q14DA": "virtualna ili proširena stvarnost",
    "ST436Q16DA": "procjena informacija AI chatbota",
}
# Odgovori ST436: 1 = Never or almost never, 2 = Sometimes, 3 = Often, 4 = Very often.
TASK_RESPONSE_LABELS = {1: "nikad ili gotovo nikad", 2: "ponekad", 3: "često", 4: "vrlo često"}


def fmt_int(value) -> str:
    """Cijeli broj s razmakom kao separatorom tisućica."""
    return f"{int(round(value)):,}".replace(",", " ")


# ---------------------------------------------------------------------------
# Grafovske značajke učenika iz modela G1 (koriste se u notebookovima 04 i 05)
# ---------------------------------------------------------------------------

RARE_PREVALENCE = 0.5


def task_prevalence(G) -> pd.Series:
    """Ponderirani udio učenika grafa koji zadatak obavljaju (brid postoji), po zadatku."""
    students = [n for n, side in G.nodes(data="bipartite") if side == 0]
    total = sum(G.nodes[n]["tezina_populacije"] for n in students)
    return pd.Series({t: sum(G.nodes[s]["tezina_populacije"] for s in G.neighbors(("zadatak", t))) / total
                      for t in TASK_ITEMS})


def rare_tasks(G) -> list[str]:
    """Zadaci koje obavlja manje od polovice populacije učenika grafa (ponderirano)."""
    prevalence = task_prevalence(G)
    return [t for t in TASK_ITEMS if prevalence[t] < RARE_PREVALENCE]


def student_graph_features(G, rare: list[str]) -> pd.DataFrame:
    """Mjere vrhova učenika: stupanj, relativni stupanj, ordinalni intenzitet i broj rijetkih zadataka.

    Indeks je redni broj retka učenika u tablici hrvatskih učenika (kao u notebooku 03).
    """
    rare_nodes = {("zadatak", t) for t in rare}
    rows = {}
    for node, side in G.nodes(data="bipartite"):
        if side != 0:
            continue
        neighbours = G[node]
        degree = len(neighbours)
        intensity = sum(attrs["omega"] for attrs in neighbours.values())
        rows[node[1]] = {
            "stupanj": degree,
            "relativni_stupanj": degree / G.nodes[node]["valjanih_odgovora"],
            "intenzitet": intensity,
            "prosjecni_intenzitet": intensity / degree if degree else np.nan,
            "rijetkih_zadataka": sum(1 for t in neighbours if t in rare_nodes),
            "jednolicni_odgovor": G.nodes[node]["jednolicni_odgovor"],
        }
    return pd.DataFrame.from_dict(rows, orient="index").sort_index()
