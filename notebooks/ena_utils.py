"""Zajedničke funkcije za analizu epistemičkih mreža (ENA) u notebookovima projekta.

Implementirani su samo koraci koje koriste ENA notebookovi:

1. akumulacija zajedničkog pojavljivanja parova kodova unutar stanzi (binarno po stanzi),
2. normalizacija vektora jedinica na jediničnu sferu,
3. centriranje i SVD (uz opcionalne pondere),
4. rotacija prema sredinama dviju skupina (samo za prikaz),
5. permutacijski test razlike sredina mreža,
6. razlike po bridovima sa sekundarnim testovima i Holmovom korekcijom,
7. crtanje mreže u fiksnom kružnom rasporedu čvorova.

Postupak slijedi korake R paketa rENA (akumulacija, normalizacija na sferu, centriranje,
SVD, rotacija prema sredinama), ali nije njegova reprodukcija: binarizacija se provodi po
stanzi, a izostavljeni su optimizirani položaji čvorova i goodness of fit. Zato se mreže
crtaju u fiksnom rasporedu, a osi se tumače preko opterećenja bridova.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

PAIR_SEPARATOR = " – "


# ---------------------------------------------------------------------------
# Pomoćne funkcije
# ---------------------------------------------------------------------------

def pair_names(codes: list[str]) -> list[str]:
    """Nazivi bridova za sve neuređene parove kodova, u redoslijedu ulaznog popisa kodova."""
    return [f"{a}{PAIR_SEPARATOR}{b}" for a, b in combinations(codes, 2)]


def holm(p_values) -> np.ndarray:
    """Holm-Bonferronijeva korekcija p-vrijednosti (kontrola FWER)."""
    p = np.asarray(p_values, dtype=float)
    order = np.argsort(p)
    m = len(p)
    adjusted_sorted = np.maximum.accumulate((m - np.arange(m)) * p[order])
    adjusted = np.empty(m)
    adjusted[order] = np.minimum(adjusted_sorted, 1.0)
    return adjusted


# ---------------------------------------------------------------------------
# 1. Akumulacija
# ---------------------------------------------------------------------------

def accumulate(data: pd.DataFrame, units: list[str], stanza: list[str], codes: list[str]) -> pd.DataFrame:
    """Akumulira zajedničko pojavljivanje parova kodova po jedinicama analize.

    ``data`` ima jedan redak po kodiranom retku (događaju) i binarne stupce ``codes``.
    Stanza je skup redaka s istim vrijednostima stupaca ``units + stanza``.

    Za stanzu s kod je prisutan ako se pojavi u barem jednom njezinom retku
    (binarizacija po stanzi). Par (i, j) povezan je u stanzi ako su prisutna oba koda:
    a_s[i, j] = p_s[i] * p_s[j]. Vektor jedinice je zbroj preko njezinih stanzi:
    c_u = sum_s a_s, pa je svaka komponenta broj stanzi u kojima se par pojavio.
    """
    keys = list(units) + list(stanza)
    present = (data.groupby(keys, sort=True)[list(codes)].max() > 0).astype(int)
    columns = [present[a].to_numpy() * present[b].to_numpy() for a, b in combinations(codes, 2)]
    per_stanza = pd.DataFrame(np.column_stack(columns), index=present.index, columns=pair_names(codes))
    return per_stanza.groupby(level=list(range(len(units)))).sum()


# ---------------------------------------------------------------------------
# 2. Normalizacija na sferu
# ---------------------------------------------------------------------------

def sphere_normalize(counts: pd.DataFrame) -> pd.DataFrame:
    """Dijeli vektor svake jedinice njegovom euklidskom normom: c_u / ||c_u||.

    Jedinice bez ijedne veze (nul-vektor) nemaju definiran smjer; moraju se isključiti
    prije poziva, inače funkcija javlja grešku.
    """
    norms = np.sqrt((counts.to_numpy(dtype=float) ** 2).sum(axis=1))
    if (norms == 0).any():
        raise ValueError(f"{int((norms == 0).sum())} jedinica ima nul-vektor; isključite ih prije normalizacije.")
    return counts.astype(float).div(norms, axis=0)


# ---------------------------------------------------------------------------
# 3. Centriranje i SVD
# ---------------------------------------------------------------------------

@dataclass
class SVDResult:
    mean: pd.Series              # (ponderirana) sredina normaliziranih vektora
    loadings: pd.DataFrame       # bridovi x osi; stupci su ortonormirani
    points: pd.DataFrame         # jedinice x osi; projekcija centriranih vektora
    explained: pd.Series         # udio ukupne (ponderirane) varijance po osi

    def project(self, normalized: pd.DataFrame) -> pd.DataFrame:
        """Projicira nove normalizirane vektore u isti (već procijenjeni) prostor."""
        return (normalized[self.loadings.index] - self.mean) @ self.loadings


def _orient(vectors: np.ndarray) -> np.ndarray:
    """Određuje predznak svake osi: komponenta s najvećom apsolutnom vrijednošću je pozitivna."""
    signs = np.sign(vectors[np.abs(vectors).argmax(axis=0), np.arange(vectors.shape[1])])
    signs[signs == 0] = 1
    return vectors * signs


def fit_svd(normalized: pd.DataFrame, weights=None, n_dims: int | None = None) -> SVDResult:
    """Centrira normalizirane vektore i računa SVD.

    Z = X - x̄ (x̄ je ponderirana sredina ako su zadani ponderi w),
    sqrt(w) Z = U S V^T, točke su P = Z V, a udio varijance osi d je s_d^2 / sum s^2.
    Predznak osi nije određen samim SVD-om; ovdje se fiksira pravilom iz ``_orient``.
    """
    X = normalized.to_numpy(dtype=float)
    w = np.ones(len(X)) if weights is None else np.asarray(weights, dtype=float)
    mean = (w[:, None] * X).sum(axis=0) / w.sum()
    Z = X - mean
    _, s, vt = np.linalg.svd(np.sqrt(w)[:, None] * Z, full_matrices=False)
    V = _orient(vt.T)
    k = len(s) if n_dims is None else n_dims
    names = [f"SVD{i + 1}" for i in range(k)]
    total = (s ** 2).sum()
    return SVDResult(
        mean=pd.Series(mean, index=normalized.columns),
        loadings=pd.DataFrame(V[:, :k], index=normalized.columns, columns=names),
        points=pd.DataFrame(Z @ V[:, :k], index=normalized.index, columns=names),
        explained=pd.Series((s ** 2 / total)[:k] if total > 0 else np.zeros(k), index=names),
    )


# ---------------------------------------------------------------------------
# 4. Rotacija prema sredinama (samo za prikaz)
# ---------------------------------------------------------------------------

def means_rotation(normalized: pd.DataFrame, group_a, group_b) -> SVDResult:
    """Prva os prolazi kroz sredine skupina B i A, ostale su SVD ostatka.

    d = (z̄_A - z̄_B) / ||z̄_A - z̄_B||, MR1 = Z d; Z' = Z - (Z d) d^T; SVD2, ... su SVD od Z'.
    Os je odabrana prema oznakama skupina, pa se na njoj ne provodi statistički test.
    """
    X = normalized.to_numpy(dtype=float)
    a = np.asarray(group_a, dtype=bool)
    b = np.asarray(group_b, dtype=bool)
    mean = X.mean(axis=0)
    Z = X - mean
    direction = Z[a].mean(axis=0) - Z[b].mean(axis=0)
    norm = np.linalg.norm(direction)
    if norm == 0:
        raise ValueError("Sredine skupina su jednake; os MR1 nije definirana.")
    d = direction / norm
    residual = Z - np.outer(Z @ d, d)
    _, s, vt = np.linalg.svd(residual, full_matrices=False)
    V = np.column_stack([d, _orient(vt.T)[:, : X.shape[1] - 1]])
    names = ["MR1"] + [f"SVD{i + 2}" for i in range(V.shape[1] - 1)]
    points = Z @ V
    variance = points.var(axis=0)
    total = (Z ** 2).sum() / len(Z)
    return SVDResult(
        mean=pd.Series(mean, index=normalized.columns),
        loadings=pd.DataFrame(V, index=normalized.columns, columns=names),
        points=pd.DataFrame(points, index=normalized.index, columns=names),
        explained=pd.Series(variance / total, index=names),
    )


# ---------------------------------------------------------------------------
# 5. Permutacijski test
# ---------------------------------------------------------------------------

def perm_test(x_a: pd.DataFrame, x_b: pd.DataFrame, paired: bool, n_perm: int = 10_000,
              seed: int = 0, strata=None, clusters=None) -> dict:
    """Test razlike sredina mreža u punom normaliziranom prostoru.

    Statistika je T = ||x̄_A - x̄_B|| (euklidska udaljenost sredina skupina; jednaka je
    razlici skupina na osi MR1). Jedan test za cijelu mrežu, pa nema višestrukog testiranja.

    * paired=True: retci x_a i x_b pripadaju istim jedinicama (istim redoslijedom);
      d_u = x_a,u - x_b,u, a nulta razdioba nastaje nasumičnom zamjenom predznaka d_u.
      Ako su zadani ``clusters`` (oznaka klastera za svaku jedinicu, bez nedostajućih
      vrijednosti), predznak se mijenja zajednički za sve jedinice istog klastera; tako se
      poštuje zavisnost unutar klastera (npr. projektnih timova). Jedinice bez klastera
      treba označiti vlastitom jedinstvenom oznakom.
    * paired=False: oznake skupina permutiraju se (unutar slojeva ``strata``, ako su zadani).

    p = (1 + #{T* >= T}) / (n_perm + 1); ``n_exceed`` je #{T* >= T}.
    """
    rng = np.random.default_rng(seed)
    A = x_a.to_numpy(dtype=float)
    B = x_b.to_numpy(dtype=float)
    if paired:
        if A.shape != B.shape:
            raise ValueError("Za upareni test x_a i x_b moraju imati iste jedinice.")
        D = A - B
        observed = np.linalg.norm(D.mean(axis=0))
        if clusters is None:
            signs = rng.choice([-1.0, 1.0], size=(n_perm, len(D)))
        else:
            labels = pd.Series(np.asarray(clusters, dtype=object))
            if len(labels) != len(D) or labels.isna().any():
                raise ValueError("Svaka jedinica mora imati oznaku klastera.")
            cluster_index, cluster_names = pd.factorize(labels)
            signs = rng.choice([-1.0, 1.0], size=(n_perm, len(cluster_names)))[:, cluster_index]
        null = np.linalg.norm(signs @ D / len(D), axis=1)
    else:
        X = np.vstack([A, B])
        labels = np.r_[np.ones(len(A), bool), np.zeros(len(B), bool)]
        groups = np.zeros(len(X), int) if strata is None else pd.factorize(np.asarray(strata))[0]
        observed = np.linalg.norm(X[labels].mean(axis=0) - X[~labels].mean(axis=0))
        null = np.empty(n_perm)
        for i in range(n_perm):
            permuted = labels.copy()
            for g in np.unique(groups):
                idx = np.flatnonzero(groups == g)
                permuted[idx] = rng.permutation(labels[idx])
            null[i] = np.linalg.norm(X[permuted].mean(axis=0) - X[~permuted].mean(axis=0))
    return {
        "T": observed,
        "p": (1 + (null >= observed).sum()) / (n_perm + 1),
        "n_exceed": int((null >= observed).sum()),
        "T_null_mean": null.mean(),
        "T_null_q95": np.quantile(null, 0.95),
        "n_perm": n_perm,
    }


# ---------------------------------------------------------------------------
# 6. Razlike po bridovima
# ---------------------------------------------------------------------------

def _rank_biserial_paired(d: np.ndarray) -> float:
    """Rang-biserijalna korelacija za parove: (W+ - W-) / (W+ + W-), bez nul-razlika."""
    d = d[d != 0]
    if len(d) == 0:
        return 0.0
    ranks = stats.rankdata(np.abs(d))
    w_plus, w_minus = ranks[d > 0].sum(), ranks[d < 0].sum()
    return (w_plus - w_minus) / (w_plus + w_minus)


def edge_differences(x_a: pd.DataFrame, x_b: pd.DataFrame, paired: bool, n_boot: int = 10_000,
                     seed: int = 0, alpha: float = 0.05) -> pd.DataFrame:
    """Razlika sredina A - B po bridu, bootstrap interval pouzdanosti i sekundarni testovi.

    * paired=True: Wilcoxonov test predznačenih rangova i rang-biserijalna korelacija za parove;
      bootstrap ponovno uzorkuje jedinice (parove).
    * paired=False: Mann-Whitneyjev test i rang-biserijalna korelacija r = 2U/(n_A n_B) - 1;
      bootstrap uzorkuje unutar svake skupine.

    P-vrijednosti se korigiraju Holmovom metodom preko svih bridova.
    """
    rng = np.random.default_rng(seed)
    A = x_a.to_numpy(dtype=float)
    B = x_b.to_numpy(dtype=float)
    if paired:
        D = A - B
        boot = np.array([D[rng.integers(0, len(D), len(D))].mean(axis=0) for _ in range(n_boot)])
        p_values, effects = [], []
        for j in range(D.shape[1]):
            d = D[:, j]
            p_values.append(1.0 if np.all(d == 0) else stats.wilcoxon(d).pvalue)
            effects.append(_rank_biserial_paired(d))
    else:
        boot = np.array([
            A[rng.integers(0, len(A), len(A))].mean(axis=0) - B[rng.integers(0, len(B), len(B))].mean(axis=0)
            for _ in range(n_boot)
        ])
        p_values, effects = [], []
        for j in range(A.shape[1]):
            u = stats.mannwhitneyu(A[:, j], B[:, j], alternative="two-sided")
            p_values.append(u.pvalue)
            effects.append(2 * u.statistic / (len(A) * len(B)) - 1)
    result = pd.DataFrame({
        "sredina_A": A.mean(axis=0),
        "sredina_B": B.mean(axis=0),
        "razlika_A_minus_B": A.mean(axis=0) - B.mean(axis=0),
        "CI_donja": np.quantile(boot, alpha / 2, axis=0),
        "CI_gornja": np.quantile(boot, 1 - alpha / 2, axis=0),
        "rang_biserijalna_r": effects,
        "p": p_values,
    }, index=x_a.columns)
    result["p_Holm"] = holm(result["p"])
    return result


# ---------------------------------------------------------------------------
# 7. Crtanje mreže u fiksnom rasporedu
# ---------------------------------------------------------------------------

def circle_layout(codes: list[str]) -> dict[str, tuple[float, float]]:
    """Fiksni raspored: čvorovi jednoliko na kružnici, prvi kod gore lijevo za paran broj kodova."""
    n = len(codes)
    start = np.pi / 2 + (np.pi / n if n % 2 == 0 else 0)
    return {c: (np.cos(start + 2 * np.pi * i / n), np.sin(start + 2 * np.pi * i / n)) for i, c in enumerate(codes)}


def plot_network(weights: pd.Series, codes: list[str], ax=None, title: str | None = None,
                 scale: float | None = None, signed: bool = False, max_width: float = 14.0,
                 positive_color: str = "#257de0", negative_color: str = "#f47230",
                 node_color: str = "#666666", label_format: str = "{:.2f}", label_position: float = 0.35):
    """Crta mrežu s bridovima ``weights`` (indeks: nazivi iz ``pair_names``) u fiksnom rasporedu.

    Debljina brida proporcionalna je |težini| / ``scale``; isti ``scale`` za više slika
    omogućuje usporedbu debljina. Kod ``signed=True`` boja označava predznak razlike.
    Oznaka brida stoji na udjelu ``label_position`` duljine brida od prvog čvora, kako se
    oznake dijagonala koje se sijeku u središtu kruga ne bi preklapale.
    Položaji čvorova nisu ENA položaji (nisu ko-registrirani s točkama jedinica).
    """
    if ax is None:
        _, ax = plt.subplots(figsize=(5, 5))
    pos = circle_layout(codes)
    scale = np.abs(weights).max() if scale is None else scale
    for (a, b), name in zip(combinations(codes, 2), pair_names(codes)):
        w = weights[name]
        if scale == 0 or w == 0:
            continue
        (x1, y1), (x2, y2) = pos[a], pos[b]
        color = (positive_color if w > 0 else negative_color) if signed else positive_color
        ax.plot([x1, x2], [y1, y2], color=color, linewidth=max_width * abs(w) / scale,
                solid_capstyle="round", zorder=1, alpha=0.85)
        lx, ly = x1 + label_position * (x2 - x1), y1 + label_position * (y2 - y1)
        ax.text(lx, ly, label_format.format(w), ha="center", va="center",
                fontsize=9, color="#191919", zorder=3,
                bbox=dict(boxstyle="round,pad=0.2", facecolor="white", edgecolor="none", alpha=0.9))
    for code, (x, y) in pos.items():
        ax.scatter([x], [y], s=120, color=node_color, zorder=2)
        ax.text(x * 1.18, y * 1.18, code, ha="center", va="center", fontsize=10, color="#191919")
    ys = [y for _, y in pos.values()]
    ax.set_xlim(-1.6, 1.6)
    ax.set_ylim(min(ys) * 1.18 - 0.2, max(ys) * 1.18 + 0.2)
    ax.set_aspect("equal")
    ax.axis("off")
    if title:
        ax.set_title(title, fontsize=11)
    return ax
