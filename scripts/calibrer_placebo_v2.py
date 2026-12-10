"""Calibre le seuil resserre du placebo quand la volatilite saute (batterie v2, V2-16).

Jonas, 10/12/2026 : « resserrer le seuil quand la volatilite saute (par exemple p <= 0,035,
a calibrer sur la meme simulation) ». Simulation sous H0 : volatilite quotidienne qui saute
par blocs entre 0,8 % et 3 % (x3,75), entrees tirees au hasard DANS LES BLOCS AGITES (la
candidate choisit le regime, pas la direction : c'est la que le retard de l'ATR resserre le
placebo ; des entrees uniformes ne le montrent pas), trades longs de trois jours. Plusieurs
longueurs de bloc ; le seuil retenu est le plus petit 5e centile des p-values nulles : celui
qui ramene les rejets a 5 % dans le pire cas simule. On verifie aussi que le detecteur se
declenche sur ces series
et pas sur une volatilite constante.

    python scripts/calibrer_placebo_v2.py [--repetitions 1000] [--tirages 1000]

Sortie : le seuil, a recopier dans `batterie_v2.SEUIL_P_PLACEBO_SAUT` avec la date.
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from beta.stats import placebo  # noqa: E402

log = logging.getLogger("calibrer_placebo_v2")

N_JOURS = 1600
BLOCS = (100, 200, 300, 400)
VOL_CALME, VOL_AGITEE = 0.008, 0.03
DUREE = 3
N_ENTREES = 150
RISQUE_PCT = 0.02


def _ohlc(close: np.ndarray, vols: np.ndarray) -> pd.DataFrame:
    ouverture = np.r_[close[0], close[:-1]]
    return pd.DataFrame({"date": pd.date_range("2021-01-01", periods=len(close), freq="1D",
                                               tz="UTC"),
                         "open": ouverture, "high": np.maximum(ouverture, close) * (1 + vols),
                         "low": np.minimum(ouverture, close) * (1 - vols), "close": close,
                         "volume": 1.0})


def _trades(df: pd.DataFrame, entrees) -> pd.DataFrame:
    close = df["close"].to_numpy()
    lignes = [{"paire": "BTC", "ts_entree": df["date"].iloc[i],
               "ts_sortie": df["date"].iloc[i + DUREE],
               "sens": "long", "prix_entree": close[i], "risque": close[i] * RISQUE_PCT,
               "duree_bougies": DUREE, "frais_r": 0.0,
               "r": (close[i + DUREE] / close[i] - 1.0) / RISQUE_PCT} for i in entrees]
    return pd.DataFrame(lignes)


def _entrees(rng: np.random.Generator, permis: np.ndarray) -> list[int]:
    pool = np.flatnonzero(permis[:N_JOURS - DUREE - 1])
    tirees = np.sort(rng.choice(pool, size=min(N_ENTREES, len(pool)), replace=False))
    entrees, libre = [], -1
    for i in tirees:
        if i >= libre:
            entrees.append(int(i))
            libre = i + DUREE
    return entrees


def simuler(repetitions: int, tirages: int, bloc: int | None) -> tuple[np.ndarray, int]:
    """`bloc` : longueur des blocs de volatilite ; None = volatilite constante."""
    p_values, detectes = [], 0
    for k in range(repetitions):
        rng = np.random.default_rng(10_000 + k)
        if bloc:
            agite = (np.arange(N_JOURS) // bloc) % 2 == 1
            vols = np.where(agite, VOL_AGITEE, VOL_CALME)
        else:
            agite = np.ones(N_JOURS, dtype=bool)
            vols = np.full(N_JOURS, VOL_CALME)
        close = 100.0 * np.cumprod(1.0 + rng.normal(0.0, vols))
        df = _ohlc(close, vols)
        detectes += bool(placebo.saut_de_volatilite({"BTC": df})["saut"])
        res = placebo.tirer(_trades(df, _entrees(rng, agite)), {"BTC": df}, spread=False,
                            funding=False, n_tirages=tirages, graine=k)
        p_values.append(res["p_value"])
    return np.asarray(p_values), detectes


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repetitions", type=int, default=1000)
    parser.add_argument("--tirages", type=int, default=1000)
    args = parser.parse_args()
    try:
        sauts = {bloc: simuler(args.repetitions, args.tirages, bloc) for bloc in BLOCS}
        p_calme, det_calme = simuler(args.repetitions // 4, args.tirages, None)
    except Exception as exc:  # noqa: BLE001 - rapport lisible plutot qu'une pile
        log.error("simulation impossible : %s", exc)
        return 1
    seuil = min(float(np.quantile(p, 0.05)) for p, _ in sauts.values())
    for bloc, (p, detectes) in sauts.items():
        log.info("blocs de %d jours : %d repetitions, detecteur declenche %d fois, rejets a "
                 "0,05 : %.1f %%, 5e centile %.4f, rejets au seuil retenu : %.1f %%", bloc,
                 len(p), detectes, 100.0 * float((p <= 0.05).mean()),
                 float(np.quantile(p, 0.05)), 100.0 * float((p <= seuil).mean()))
    log.info("SEUIL RETENU (plus petit 5e centile) : %.4f", seuil)
    log.info("volatilite constante : %d repetitions, detecteur declenche %d fois, rejets a "
             "0,05 : %.1f %%", len(p_calme), det_calme,
             100.0 * float((p_calme <= 0.05).mean()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
