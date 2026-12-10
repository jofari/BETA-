"""La puissance d'un test, calculee AVANT la mesure : combien de trades pour voir l'edge vise ?

Batterie v2 (Jonas, 09/12/2026), phase 0 : « nombre de trades attendu suffisant pour l'edge
vise, en echantillon et hors echantillon (calcule avant le test) ». C'est la reponse de Jonas a
la question « MDE avant mesure » du 04/11 : le programme exige un effet vise et un ecart-type
suppose, et refuse de payer un essai dont l'issue serait INDECIDABLE par construction.

Le calcul est celui du MDE de `descriptif`, retourne : au lieu de « quel effet puis-je voir
avec n trades ? », il demande « combien de trades pour voir cet effet ? ».

    n_requis = (Z x sigma / edge)^2,  Z = z(0,95) + z(0,80)  (unilateral 5 %, puissance 80 %)

compare au nombre EFFECTIF de trades (n / 1,6 au mieux, cf. `descriptif.n_effectif`) : des
trades qui se chevauchent sur des paires correlees ne valent pas autant d'observations
independantes.

L'ecart-type suppose ne se lit PAS dans les trades de la candidate (ce serait regarder avant
de mesurer). Sans valeur declaree, on prend la borne de Popoviciu : une variable bornee dans
[-1, tp] a une variance d'au plus ((tp + 1) / 2)^2. Le R brut d'une triple barriere vit
exactement dans cet intervalle (stop a -1 R, cible a tp R, sortie a l'horizon entre les deux) :
la borne est donc sure, et c'est le pire cas, donc le sens qui durcit.

Ce module ne depend que de `descriptif` : `protocole.experiences` l'importe au
preenregistrement sans tirer le moteur (pas d'import circulaire).
"""

from __future__ import annotations

import math

from beta.stats import descriptif

Z = descriptif.Z_MDE                    # 1,645 + 0,842 : 5 % unilateral, puissance 80 %
CHEVAUCHEMENT = descriptif.CHEVAUCHEMENT
TAKE_PROFIT_PAR_DEFAUT = 2.0            # celui de `contrats.Run`, quand rien n'est declare


def sigma_borne(take_profit_r: float) -> float:
    """Borne de Popoviciu de l'ecart-type d'un R compris entre -1 et `take_profit_r`."""
    if not take_profit_r or take_profit_r <= 0 or not math.isfinite(take_profit_r):
        raise ValueError(f"take_profit_r invalide : {take_profit_r!r}")
    return (float(take_profit_r) + 1.0) / 2.0


def n_requis(edge_vise_r: float, sigma_r: float) -> int:
    """Nombre EFFECTIF de trades pour detecter `edge_vise_r` (5 % unilateral, puissance 80 %)."""
    if not edge_vise_r or edge_vise_r <= 0 or not math.isfinite(edge_vise_r):
        raise ValueError(f"edge vise invalide : {edge_vise_r!r} (un R par trade > 0)")
    if not sigma_r or sigma_r <= 0 or not math.isfinite(sigma_r):
        raise ValueError(f"ecart-type suppose invalide : {sigma_r!r}")
    return math.ceil((Z * float(sigma_r) / float(edge_vise_r)) ** 2)


def sigma_suppose(sigma_r_suppose: float | None = None,
                  take_profit_r: float | None = None) -> tuple[float, str]:
    """L'ecart-type retenu et d'ou il vient : declare, ou borne de Popoviciu."""
    if sigma_r_suppose is not None:
        sigma = float(sigma_r_suppose)
        if sigma <= 0 or not math.isfinite(sigma):
            raise ValueError(f"sigma_r_suppose invalide : {sigma_r_suppose!r}")
        return sigma, "declare au preenregistrement"
    tp = TAKE_PROFIT_PAR_DEFAUT if take_profit_r is None else float(take_profit_r)
    return sigma_borne(tp), f"borne de Popoviciu, cible a {tp:g} R"


def au_preenregistrement(edge_vise_r: float, n_trades_attendu: int, *,
                         sigma_r_suppose: float | None = None,
                         take_profit_r: float | None = None) -> dict:
    """Le calcul de puissance ecrit dans le preenregistrement, avant toute mesure.

    `n_trades_attendu` : le nombre de trades que l'auteur attend, compte AVANT la mesure, au
    sens de la porte J6 : les trades de la SEQUENCE sans chevauchement (une position a la fois
    par paire), pas les signaux. `atelier valider ... --actif` compte les signaux : c'est un
    majorant, a ramener a la duree moyenne d'un trade. Il est ramene a un nombre effectif par
    le plancher de 1,6, seul facteur connaissable avant d'avoir des R.
    """
    if int(n_trades_attendu) <= 0:
        raise ValueError(f"n_trades_attendu invalide : {n_trades_attendu!r}")
    sigma, source = sigma_suppose(sigma_r_suppose, take_profit_r)
    requis = n_requis(edge_vise_r, sigma)
    effectif = int(n_trades_attendu) / CHEVAUCHEMENT
    return {"edge_vise_r": float(edge_vise_r), "sigma_r": sigma, "source_sigma": source,
            "z": Z, "n_requis": requis, "n_trades_attendu": int(n_trades_attendu),
            "n_effectif_attendu": effectif, "suffisante": effectif >= requis}
