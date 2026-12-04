"""Modele de probabilite : P(toucher le niveau) puis P(casser | toucher).

P(toucher dans T) — base = principe de reflexion d'un mouvement brownien sans derive :
    2 (1 - Phi(d / (sigma sqrt T))), d = distance log au niveau, sigma = sigma_1m (HAR).
Corrections (regression logistique sur le logit de la base) : z = d / (sigma sqrt T)
(queues epaisses : la base est-elle trop optimiste ou trop prudente loin du niveau ?),
ecart volatilite realisee prevue - DVOL, et log(vol de la derniere heure / sigma_1m)
(grappes de volatilite, hausse de vol pres des niveaux).

P(casser | toucher) — logistique sur : variation d'OI sur 1 h (connue), taille du cluster
rapportee a l'OI en USD, funding signe (> 0 = le cote a liquider paie), part de la
profondeur +-1 % du cote que la cascade traverse (bookDepth).
Non fait en version 1 (reserve) : variation d'OI « autour du niveau », taille relative des
clusters voisins.

Cascade (etiquette) : apres le premier contact (mark), dans les 30 min, le mark depasse le
niveau de 0,25 % ET l'OI CONNU a baisse d'au moins 0,5 % depuis le contact (meme minute).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.special import expit, logit
from scipy.stats import norm

from beta.cascade_liquidation import parametres as P

COTES = {"bas": -1, "haut": +1}          # sens de la cascade : bas = vente, haut = achat
VARIABLES_TOUCHER = ("logit_base", "z", "ecart_vi", "log_ratio_rv1h")
VARIABLES_CASSER = ("d_oi_1h", "taille_rel", "funding_signe", "appui")


def p_reflexion(d: np.ndarray, sigma: np.ndarray, t_min: float) -> np.ndarray:
    z = d / (sigma * np.sqrt(t_min))
    return 2.0 * (1.0 - norm.cdf(z))


def variables(df: pd.DataFrame, cote: str, t_min: int) -> pd.DataFrame:
    """Variables CONNUES a la cloture de chaque minute, pour un cote et un horizon."""
    niveau = df[f"niveau_{cote}"].to_numpy(dtype=float)
    mark = df["mark_c"].to_numpy(dtype=float)
    d = np.log(mark / niveau) if cote == "bas" else np.log(niveau / mark)
    sigma = df["sigma_1m"].to_numpy(dtype=float)
    base = np.clip(p_reflexion(d, sigma, t_min), 1e-6, 1 - 1e-6)
    oi = df["oi"].to_numpy(dtype=float)
    oi_1h = df["oi"].shift(60).to_numpy(dtype=float)
    bid, ask = df["usd_bid_100"].to_numpy(dtype=float), df["usd_ask_100"].to_numpy(dtype=float)
    appui = bid / (bid + ask) if cote == "bas" else ask / (bid + ask)
    signe = 1.0 if cote == "bas" else -1.0
    return pd.DataFrame({
        "niveau": niveau, "d": d, "p_base": base, "logit_base": logit(base),
        "z": d / (sigma * np.sqrt(t_min)),
        "ecart_vi": df["ecart_vi"].to_numpy(dtype=float),
        "log_ratio_rv1h": np.log(df["ratio_rv1h"].to_numpy(dtype=float)),
        "d_oi_1h": oi / oi_1h - 1.0,
        "taille_rel": df[f"taille_{cote}"].to_numpy(dtype=float) / df["oi_usd"].to_numpy(dtype=float),
        "funding_signe": signe * df["funding_rate"].to_numpy(dtype=float),
        "appui": appui,
    }, index=df.index)


def evenement(mark_b: np.ndarray, mark_h: np.ndarray, oi: np.ndarray, i: int, cote: str,
              niveau: float, t_min: int) -> tuple[int, int]:
    """(minute du premier contact dans ]i, i+T], minute de confirmation de la cascade dans
    ]contact, contact+30]) ; -1 si absent. Lit le FUTUR : etiquettes et simulation seulement."""
    n = len(mark_b)
    fin = min(i + t_min, n - 1)
    if cote == "bas":
        touche = np.nonzero(mark_b[i + 1:fin + 1] <= niveau)[0]
    else:
        touche = np.nonzero(mark_h[i + 1:fin + 1] >= niveau)[0]
    if touche.size == 0:
        return -1, -1
    tau = i + 1 + int(touche[0])
    return tau, confirmation(mark_b, mark_h, oi, tau, cote, niveau)


def confirmation(mark_b, mark_h, oi, tau: int, cote: str, niveau: float) -> int:
    n = len(mark_b)
    fin = min(tau + P.FENETRE_MIN, n - 1)
    sl = slice(tau + 1, fin + 1)
    if cote == "bas":
        prix_ok = mark_b[sl] <= niveau * (1 - P.DEPASSEMENT_CASCADE)
    else:
        prix_ok = mark_h[sl] >= niveau * (1 + P.DEPASSEMENT_CASCADE)
    oi_ok = (oi[sl] / oi[tau] - 1.0) <= -P.BAISSE_OI_CASCADE
    ok = np.nonzero(prix_ok & oi_ok)[0]
    return tau + 1 + int(ok[0]) if ok.size else -1


def echantillon(df: pd.DataFrame, t_min: int) -> pd.DataFrame:
    """Une minute sur PAS_ECHANTILLON_MIN, les deux cotes empiles, variables + etiquettes."""
    mark_b = df["mark_b"].to_numpy(dtype=float)
    mark_h = df["mark_h"].to_numpy(dtype=float)
    oi = df["oi"].to_numpy(dtype=float)
    morceaux = []
    for cote in COTES:
        v = variables(df, cote, t_min)
        v["cote"] = cote
        v["date"] = df["date"].to_numpy()
        v = v.iloc[::P.PAS_ECHANTILLON_MIN]
        v = v[np.isfinite(v["niveau"]) & np.isfinite(v["z"])]
        touche, cascade = [], []
        for i, niveau in zip(v.index, v["niveau"]):
            tau, j = evenement(mark_b, mark_h, oi, int(i), cote, float(niveau), t_min)
            touche.append(tau >= 0)
            cascade.append(j >= 0)
        v["touche"] = np.array(touche, dtype=bool)
        v["cascade"] = np.array(cascade, dtype=bool)
        morceaux.append(v)
    return pd.concat(morceaux).sort_values("date")


# --------------------------------------------------------------------- regression logistique
def ajuster(x: pd.DataFrame, y: np.ndarray, ridge: float = 1e-4, iterations: int = 50) -> dict:
    """Logistique par IRLS, variables centrees-reduites (moyennes de l'ajustement, figees)."""
    mu, sd = x.mean().to_numpy(), x.std().replace(0, 1).to_numpy()
    a = np.column_stack([np.ones(len(x)), (x.to_numpy() - mu) / sd])
    beta = np.zeros(a.shape[1])
    for _ in range(iterations):
        p = expit(a @ beta)
        w = np.clip(p * (1 - p), 1e-9, None)
        h = a.T @ (a * w[:, None]) + ridge * np.eye(a.shape[1])
        pas = np.linalg.solve(h, a.T @ (y - p) - ridge * beta)
        beta += pas
        if np.max(np.abs(pas)) < 1e-8:
            break
    return {"variables": list(x.columns), "moyennes": mu.tolist(), "ecarts": sd.tolist(),
            "coefficients": beta.tolist(), "n": int(len(x)), "positifs": int(np.sum(y))}


def predire(modele: dict, x: pd.DataFrame) -> np.ndarray:
    v = x[modele["variables"]].to_numpy(dtype=float)
    a = np.column_stack([np.ones(len(v)), (v - np.array(modele["moyennes"]))
                         / np.array(modele["ecarts"])])
    return expit(a @ np.array(modele["coefficients"]))


def calibration(p: np.ndarray, y: np.ndarray, bins: int = P.BINS_CALIBRATION) -> dict:
    """Courbe de calibration par tranches egales de probabilite + score de Brier."""
    p, y = np.asarray(p, dtype=float), np.asarray(y, dtype=float)
    ok = np.isfinite(p)
    p, y = p[ok], y[ok]
    bord = np.linspace(0, 1, bins + 1)
    t = np.clip(np.digitize(p, bord) - 1, 0, bins - 1)
    lignes = []
    for k in range(bins):
        m = t == k
        lignes.append({"tranche": f"{bord[k]:.1f}-{bord[k + 1]:.1f}", "n": int(m.sum()),
                       "p_annoncee": float(p[m].mean()) if m.any() else None,
                       "frequence_observee": float(y[m].mean()) if m.any() else None})
    return {"brier": float(np.mean((p - y) ** 2)) if len(p) else None,
            "brier_climatologie": float(np.mean((y.mean() - y) ** 2)) if len(p) else None,
            "n": int(len(p)), "taux_base": float(y.mean()) if len(p) else None,
            "tranches": lignes}
