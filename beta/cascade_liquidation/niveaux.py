"""Niveaux de liquidation RECONSTRUITS (donnee ESTIMEE) a partir de l'OI et du prix.

Methode « heatmap » classique, hypotheses dans `parametres` (aucune source ne les donne) :
1. A chaque pas d'OI de 5 min, une hausse d'OI = de nouvelles positions ouvertes au VWAP du
   pas, moitie longs / moitie shorts, reparties sur 4 leviers (10, 25, 50, 100x).
   Prix de liquidation : long p(1 - 1/L + MMR), short p(1 + 1/L - MMR).
2. Une baisse d'OI ferme toutes les positions en proportion (on ne sait pas lesquelles).
3. Une tranche franchie par le MARK pendant le pas est liquidee (videe).
4. Cluster = tranche dont le notionnel >= quantile 95 des tranches non vides a +-10 % du mark ;
   niveau retenu = le cluster le plus proche entre 0,1 % et 3 % du mark (sous le mark : longs
   a liquider -> cascade baissiere ; au-dessus : shorts -> cascade haussiere).
L'etat d'un pas date T est utilise a partir de T + PUBLICATION_OI_MIN (il depend de l'OI de T).
"""

from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from beta.cascade_liquidation import parametres as P

log = logging.getLogger(__name__)

PRIX_MIN, PRIX_MAX = 1_000.0, 1_000_000.0
N_BINS = int(np.ceil(np.log(PRIX_MAX / PRIX_MIN) / P.BIN_LOG))


def bin_de(prix) -> np.ndarray:
    return np.floor(np.log(np.asarray(prix, dtype=float) / PRIX_MIN) / P.BIN_LOG).astype(int)


def prix_de(b) -> np.ndarray:
    """Prix au CENTRE de la tranche."""
    return PRIX_MIN * np.exp((np.asarray(b, dtype=float) + 0.5) * P.BIN_LOG)


def _clusters(etat: np.ndarray, centre: int, mark: float, dessous: bool) -> tuple[np.ndarray, np.ndarray]:
    """Tranches cluster d'un cote (prix, notionnel), triees du plus proche au plus loin."""
    largeur = int(np.ceil(np.log(1 + P.FENETRE_QUANTILE) / P.BIN_LOG))
    lo, hi = max(centre - largeur, 0), min(centre + largeur + 1, N_BINS)
    fenetre = etat[lo:hi]
    non_vides = fenetre[fenetre > 0]
    if non_vides.size == 0:
        return np.empty(0), np.empty(0)
    seuil = np.quantile(non_vides, P.QUANTILE_CLUSTER)
    idx = np.nonzero((fenetre >= seuil) & (fenetre > 0))[0] + lo
    prix = prix_de(idx)
    dist = (mark - prix) / mark if dessous else (prix - mark) / mark
    # Marge de 2 % : le mark bougera pendant les 5 min ou cet etat sert ; le filtre exact
    # (0,1 % - 3 % du mark de la minute) est refait minute par minute.
    garde = (dist >= 0.0) & (dist <= P.DISTANCE_MAX + 0.02)
    ordre = np.argsort(dist[garde])
    return prix[garde][ordre], etat[idx][garde][ordre]


def reconstruire(pas: pd.DataFrame) -> pd.DataFrame:
    """Rejoue les pas d'OI (colonnes date, connu, oi, vwap, mark_min, mark_max).

    Rend, par pas, les clusters des deux cotes (listes) — utilisables a partir de `connu`.
    """
    longs = np.zeros(N_BINS)
    shorts = np.zeros(N_BINS)
    leviers = np.array(list(P.LEVIERS))
    poids = np.array(list(P.LEVIERS.values()))
    sorties = []
    oi_prec = np.nan
    for ligne in pas.itertuples(index=False):
        oi, vwap = float(ligne.oi), float(ligne.vwap) if np.isfinite(ligne.vwap) else np.nan
        mn, mx = float(ligne.mark_min), float(ligne.mark_max)
        if np.isfinite(oi_prec) and np.isfinite(oi) and oi_prec > 0:
            if oi < oi_prec:                                  # fermetures proportionnelles
                f = oi / oi_prec
                longs *= f
                shorts *= f
            elif oi > oi_prec and np.isfinite(vwap):          # ouvertures au VWAP du pas
                notionnel = (oi - oi_prec) * vwap
                np.add.at(longs, bin_de(vwap * (1 - 1 / leviers + P.MMR)),
                          notionnel * P.PART_LONGS * poids)
                np.add.at(shorts, bin_de(vwap * (1 + 1 / leviers - P.MMR)),
                          notionnel * (1 - P.PART_LONGS) * poids)
        if np.isfinite(mn):                                   # liquidations par le mark
            longs[bin_de(mn):] = 0.0
        if np.isfinite(mx):
            shorts[:bin_de(mx) + 1] = 0.0
        if np.isfinite(oi):
            oi_prec = oi
        ref = vwap if np.isfinite(vwap) else np.nan
        if np.isfinite(ref):
            c = int(bin_de(ref))
            lp, ln = _clusters(longs, c, ref, dessous=True)
            sp, sn = _clusters(shorts, c, ref, dessous=False)
        else:
            lp = ln = sp = sn = np.empty(0)
        sorties.append((ligne.date, ligne.connu, lp, ln, sp, sn,
                        float(longs.sum()), float(shorts.sum())))
    return pd.DataFrame(sorties, columns=["date", "connu", "longs_prix", "longs_usd",
                                          "shorts_prix", "shorts_usd", "total_longs_usd",
                                          "total_shorts_usd"])


def niveaux_par_minute(minutes: pd.DataFrame, etats: pd.DataFrame) -> pd.DataFrame:
    """Pour chaque minute : le cluster le plus proche de chaque cote, vu du mark a la cloture.

    Colonnes ajoutees : niveau_bas, taille_bas (longs a liquider, sous le mark) et
    niveau_haut, taille_haut (shorts, au-dessus). NaN s'il n'y en a pas entre 0,1 et 3 %.
    """
    cloture = (minutes["date"] + pd.Timedelta(minutes=1)).to_numpy()
    connu = etats["connu"].to_numpy()
    k = np.searchsorted(connu, cloture, side="right") - 1      # dernier etat connu
    mark = minutes["mark_c"].to_numpy(dtype=float)
    n = len(minutes)
    nb, tb, nh, th = (np.full(n, np.nan) for _ in range(4))
    lp, ln = etats["longs_prix"].to_numpy(), etats["longs_usd"].to_numpy()
    sp, sn = etats["shorts_prix"].to_numpy(), etats["shorts_usd"].to_numpy()
    for i in range(n):
        j = k[i]
        m = mark[i]
        if j < 0 or not np.isfinite(m):
            continue
        prix, usd = lp[j], ln[j]
        if prix.size:
            d = (m - prix) / m
            ok = np.nonzero((d >= P.DISTANCE_MIN) & (d <= P.DISTANCE_MAX))[0]
            if ok.size:
                q = ok[np.argmin(d[ok])]
                nb[i], tb[i] = prix[q], usd[q]
        prix, usd = sp[j], sn[j]
        if prix.size:
            d = (prix - m) / m
            ok = np.nonzero((d >= P.DISTANCE_MIN) & (d <= P.DISTANCE_MAX))[0]
            if ok.size:
                q = ok[np.argmin(d[ok])]
                nh[i], th[i] = prix[q], usd[q]
    sortie = minutes.copy()
    sortie["niveau_bas"], sortie["taille_bas"] = nb, tb
    sortie["niveau_haut"], sortie["taille_haut"] = nh, th
    return sortie
