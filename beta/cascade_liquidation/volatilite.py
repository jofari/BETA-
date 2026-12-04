"""Volatilite : HAR-RV (Corsi 2009) et ecart volatilite realisee / implicite.

RV du jour d = somme des carres des rendements log 1 min du dernier prix (jour UTC).
HAR : RV(d+1) = b0 + b1 RV(d) + b2 moy(RV(d-4..d)) + b3 moy(RV(d-21..d)), MCO ajuste UNE fois
sur 2020-2022 (`parametres.HAR_*`), puis applique tel quel. La prevision pour le jour d+1 ne
lit que des jours CLOS : elle est connue des 00:00 UTC du jour d+1.
sigma_1m(jour) = sqrt(RV prevue / 1440) ; ecart = vol annualisee prevue (%) - DVOL.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from beta.cascade_liquidation import parametres as P


def rv_journaliere(minutes: pd.DataFrame) -> pd.Series:
    """RV par jour UTC, a partir de `date` et `c` (cloture 1 min). Jours a moins de 90 %
    de minutes : NaN (un jour troue sous-estimerait la variance)."""
    c = minutes.set_index("date")["c"]
    r = np.log(c).diff()
    jour = r.index.floor("D")
    n = r.groupby(jour).count()
    rv = (r ** 2).groupby(jour).sum()
    rv[n < 0.9 * P.MINUTES_JOUR] = np.nan
    return rv


def _regresseurs(rv: pd.Series) -> pd.DataFrame:
    return pd.DataFrame({"rv_j": rv, "rv_s": rv.rolling(5).mean(), "rv_m": rv.rolling(22).mean()})


def ajuster_har(rv: pd.Series) -> np.ndarray:
    """Coefficients (b0, b1, b2, b3) par MCO sur les jours ou tout est defini."""
    x = _regresseurs(rv)
    y = rv.shift(-1)
    ok = x.notna().all(axis=1) & y.notna()
    a = np.column_stack([np.ones(ok.sum()), x[ok].to_numpy()])
    coef, *_ = np.linalg.lstsq(a, y[ok].to_numpy(), rcond=None)
    return coef


def prevoir(rv: pd.Series, coef: np.ndarray) -> pd.Series:
    """RV prevue POUR chaque jour (indexee par le jour qu'elle prevoit), a partir des jours
    precedents seulement. Plancher a 10 % de la RV mediane passee (une prevision negative ou
    nulle n'a pas de sens)."""
    x = _regresseurs(rv)
    prev = coef[0] + x.to_numpy() @ coef[1:]
    s = pd.Series(prev, index=rv.index + pd.Timedelta(days=1))
    plancher = 0.1 * rv.expanding().median().shift(0).reindex(rv.index).to_numpy()
    s[:] = np.maximum(s.to_numpy(), np.where(np.isfinite(plancher), plancher, 0.0))
    return s


def joindre(minutes: pd.DataFrame, rv_prevue: pd.Series) -> pd.DataFrame:
    """Ajoute sigma_1m (prevision du jour), ratio_rv1h (vol realisee de la derniere heure /
    sigma_1m) et ecart_vi (vol annualisee prevue - DVOL, en points)."""
    df = minutes.copy()
    jour = df["date"].dt.floor("D")
    df["sigma_1m"] = np.sqrt(jour.map(rv_prevue).to_numpy(dtype=float) / P.MINUTES_JOUR)
    r = np.log(df["c"]).diff()
    rv1h = np.sqrt((r ** 2).rolling(P.RV_RECENTE_MIN, min_periods=45).mean())
    df["ratio_rv1h"] = rv1h / df["sigma_1m"]
    vol_an = df["sigma_1m"] * np.sqrt(P.MINUTES_JOUR * 365) * 100.0
    df["ecart_vi"] = vol_an - df["dvol"]
    return df
