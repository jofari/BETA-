"""Etude : mesurer une tendance par regression lineaire glissante (pente + R2).

Script d'APPRENTISSAGE, purement descriptif : il ne calcule aucune performance de trading,
donc il ne mesure aucun edge et n'a pas a passer par le preenregistrement (CLAUDE.md, inv. 4).
Il ne lit que le TRAIN : le hold-out scelle n'est jamais regarde (inv. 5).

Idee : sur les N dernieres bougies, on trace la droite qui colle au mieux au log du prix.
- la PENTE dit le sens et la force de la tendance (en % par bougie, grace au log) ;
- le R2 (0 a 1) dit si les prix collent a la droite (tendance propre) ou s'eparpillent (bruit).
On ne PROJETTE pas le point suivant : on lit seulement la pente, comme un thermometre.

Lancer depuis la racine de BETA- (la ou vit data/lake) :
    & C:\\Users\\jofar\\venvs\\arit\\Scripts\\python.exe -m apprentissage.trend_regression
    ... -m apprentissage.trend_regression --paire ETH --timeframe 1d --fenetres 20 60 120
"""

from __future__ import annotations

import argparse
import logging

import numpy as np
import pandas as pd

from beta.lake.lecture import load
from beta.protocole.holdout import borner_train

log = logging.getLogger(__name__)


def pente_et_r2(prix: pd.Series, n: int) -> pd.DataFrame:
    """Pente (en % par bougie) et R2 de la droite ajustee sur les `n` dernieres bougies.

    Formules de la regression lineaire y = a*x + b (moindres carres) :
        pente a = cov(x, y) / var(x)
        R2      = corr(x, y) ** 2
    x = le numero de la bougie (0, 1, 2, ...), y = log(prix).
    `rolling(n)` ne voit que la bougie courante et les n-1 precedentes : zero look-ahead.
    """
    y = np.log(prix)                                   # log : la pente devient un rendement
    x = pd.Series(np.arange(len(prix), dtype=float), index=prix.index)

    pente_log = y.rolling(n).cov(x) / x.rolling(n).var()
    r2 = y.rolling(n).corr(x) ** 2

    return pd.DataFrame({
        f"pente_{n}_pct": (np.exp(pente_log) - 1) * 100,   # log -> % par bougie
        f"r2_{n}": r2,
    })


def changements_de_signe(pente: pd.Series) -> int:
    """Combien de fois la pente passe de + a - (ou l'inverse) : la nervosite du detecteur."""
    signe = np.sign(pente.dropna())
    return int((signe.diff().fillna(0) != 0).sum())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--paire", default="BTC")
    parser.add_argument("--timeframe", default="1d")
    parser.add_argument("--fenetres", type=int, nargs="+", default=[20, 60])
    parser.add_argument("--lignes", type=int, default=15, help="bougies affichees a la fin")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    pd.set_option("display.width", 160)

    fin = borner_train()                              # jamais au-dela du train
    df = load(args.paire, args.timeframe, fin=fin, colonnes=("close",))
    prix = df.set_index("date")["close"] if "date" in df.columns else df["close"]
    log.info("%s %s : %d bougies, du %s au %s (train seulement)\n",
             args.paire, args.timeframe, len(prix), prix.index[0], prix.index[-1])

    table = pd.concat([prix.rename("close")]
                      + [pente_et_r2(prix, n) for n in args.fenetres], axis=1)
    log.info("Dernieres bougies :\n%s\n", table.tail(args.lignes).round(3).to_string())

    log.info("Resume par fenetre (nervosite et proprete de la tendance) :")
    for n in args.fenetres:
        pente, r2 = table[f"pente_{n}_pct"], table[f"r2_{n}"]
        log.info("  N=%-4d  changements de signe : %4d   |   %% du temps pente > 0 : %5.1f %%"
                 "   |   R2 median : %.2f",
                 n, changements_de_signe(pente), (pente.dropna() > 0).mean() * 100,
                 r2.median())


if __name__ == "__main__":
    main()
