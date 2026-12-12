"""Que vaudrait l'ouverture du hold-out pour MOMENTUM30_BTC ? Calcul de puissance, TRAIN seul.

On fabrique des periodes fictives de T jours en recollant des blocs du train, et on compte
combien de fois la regle passe le critere « meilleur Sharpe ET chute moins profonde que le hold » :
- REGLE  : la regle telle que mesuree (l'edge est vrai par hypothese) -> la puissance ;
- HASARD : les memes periodes d'exposition, remises dans un ordre tire au sort -> les faux gagnants.
Si les deux taux sont proches, l'epreuve ne departage pas la regle du hasard.

Aucun hold-out lu, aucune strategie nouvelle, aucun verdict : rien a preenregistrer.
Approximations : funding constant (moyenne du train publiee au preenregistrement, le funding
n'est pas sur le PC) et cash a 0 %. Ordres de grandeur, pas des mesures.

    python -m apprentissage.puissance_holdout [--jours 711] [--bloc 30] [--tirages 3000]
"""

from __future__ import annotations

import argparse
import logging

import numpy as np
import pandas as pd

from beta.invest import nulls
from beta.lake.lecture import load
from beta.momentum30_btc import moteur
from beta.protocole.holdout import borner_train

log = logging.getLogger(__name__)
FUNDING_JOUR = 3 * 0.000134      # 0,0134 % par 8 h : MOMENTUM30_BTC/PREENREGISTREMENT.md


def sharpe_et_chute(r: np.ndarray) -> tuple[float, float]:
    """Sharpe annualise (cash a 0) et pire chute depuis un sommet, capital de depart compris."""
    capital = np.concatenate([[1.0], np.cumprod(1 + r)])
    chute = (capital / np.maximum.accumulate(capital) - 1).min()
    return r.mean() / r.std(ddof=1) * np.sqrt(365), chute


def tirer_jours(n: int, t: int, bloc: int, rng: np.random.Generator) -> np.ndarray:
    """Bootstrap stationnaire : t numeros de jours, par blocs de longueur moyenne `bloc`.

    Des blocs et non des jours isoles : melanger jour par jour effacerait les tendances.
    """
    jours: list[int] = []
    while len(jours) < t:
        depart = int(rng.integers(n))
        jours += [(depart + k) % n for k in range(int(rng.geometric(1 / bloc)))]
    return np.array(jours[:t])


def taux_de_passage(e, r_b, phi, t, bloc, tirages, hasard, rng) -> float:
    zero = np.zeros(len(e))
    hold = r_b - phi
    passes = 0
    for _ in range(tirages):
        expo = nulls.melange_segments(e, rng) if hasard else e
        regle = moteur.rendement_net(expo, r_b, phi, zero)["r"]
        i = tirer_jours(len(e), t, bloc, rng)
        (s_r, c_r), (s_h, c_h) = sharpe_et_chute(regle[i]), sharpe_et_chute(hold[i])
        passes += s_r > s_h and c_r > c_h
    return passes / tirages


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--jours", type=int, nargs="+", default=[365, 711, 1422])
    p.add_argument("--bloc", type=int, default=30)
    p.add_argument("--tirages", type=int, default=3000)
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    df = load("BTC", "1d", fin=borner_train())
    dates = pd.DatetimeIndex(df["date"])
    debut = moteur.LOOKBACK + 1
    close = df["close"].to_numpy(dtype=float)
    e, r_b = moteur.exposition(close)[debut:], moteur.rendements_bruts(close)[debut:]
    phi = np.full(len(e), FUNDING_JOUR)
    log.info("Train lu : %s -> %s (%d jours)", dates[debut].date(), dates[-1].date(), len(e))
    for t in args.jours:
        taux = [taux_de_passage(e, r_b, phi, t, args.bloc, args.tirages, h, np.random.default_rng(0))
                for h in (False, True)]
        log.info("%5d jours : la regle passe %3.0f %%  |  le hasard passe %3.0f %%",
                 t, 100 * taux[0], 100 * taux[1])


if __name__ == "__main__":
    main()
