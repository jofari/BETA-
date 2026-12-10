"""Le placebo : la candidate bat-elle des entrees tirees au hasard ? (batterie v2, test central)

Jonas, 09/12/2026 : « placebo : bat des entrees au hasard (meme nombre de trades, meme sens,
meme duree, memes paires). C'est le test central. »

Chaque trade reel est CLONE : meme paire, meme sens, meme duree en bougies, meme risque en
fraction du prix d'entree (donc meme conversion en R), memes frais. Seul le MOMENT change, et
il change pour tous les trades a la fois. Ce qui ne releve pas du choix du moment reste
identique des deux cotes :

- **un decalage commun par tirage** (relecture critique du 09/12/2026) : le calendrier ENTIER
  des entrees est decale d'un meme nombre de bougies, en boucle (une entree poussee au-dela
  de la fin repart du debut de sa serie). Tirer chaque date independamment cassait la
  synchronisation : six paires correlees entrees a la meme heure ont un R moyen bien plus
  disperse que six clones independants, et le placebo rejetait pres d'une fois sur cinq sous
  l'hypothese nulle au lieu d'une fois sur vingt. Le decalage commun garde les entrees
  simultanees, les grappes, les espacements et la sequence des durees ;
- **le bruit ramene a la volatilite du moment reel** (meme relecture) : le rendement du clone
  est decompose en derive de la paire (rendement moyen par bougie x duree, gardee telle
  quelle) et en bruit, multiplie par le rapport des volatilites locales (ATR / prix a la
  bougie d'entree) entre la date reelle et la date tiree. Une candidate qui n'entre qu'en
  periode agitee a des R plus disperses que des clones poses en periode calme : sans ce
  rapport, le placebo etait trop etroit (11 % de rejets sous l'hypothese nulle en simulation,
  7 % avec ; le reste vient du retard de l'ATR quand la volatilite saute d'un coup) ;
- l'exposition au marche (meme sens, meme duree) : une candidate qui ne fait que porter la
  tendance du BTC gagne autant que son placebo ;
- le funding : il est RECALCULE aux dates tirees, avec le meme estimateur que le moteur
  (`espace_r._serie_funding`, au prorata, cumule de la bougie qui suit l'entree a la bougie de
  sortie incluse, signe par le sens). Un pur portage de funding est donc touche aussi par le
  placebo, a la saisonnalite pres ;
- le spread : un demi a l'entree, un demi a la sortie, aux dates tirees (`_serie_spread`).

Le clone sort a la CLOTURE de sa derniere bougie ; le trade reel sort au prix de sa barriere.
Sous l'hypothese nulle (aucun savoir sur le moment d'entrer), les deux ont la meme esperance
et la meme variance (arret optionnel et identite de Wald pour une marche aleatoire), et la
regle « bougie ambigue = stop » du moteur ne joue que contre la candidate.

Statistique : le R moyen des trades clones. p = (1 + #{placebo >= observe}) / (1 + B). Le
module ne connait que des series (trades et OHLCV) : jamais une strategie, jamais le lake.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from beta.moteur import espace_r

N_TIRAGES = 1000
TAILLE_PAQUET = 100          # tirages traites ensemble : borne la memoire (paquet x trades)
PART_TETE = 0.05             # la meme tete que `robustesse.concentration`
PERIODE_VOLATILITE = espace_r.PERIODE_ATR   # volatilite locale = ATR / prix, causale
COLONNES = ("paire", "ts_entree", "sens", "duree_bougies", "risque", "prix_entree", "r")
# Detecteur de saut de volatilite (Jonas, 10/12/2026, V2-16) : le rapport des volatilites
# ramene le bruit au moment reel, mais l'ATR retarde quand la volatilite saute d'un coup, et
# le placebo redevient trop etroit (7,4 % de rejets sous H0 au lieu de 5 %). Quand une serie
# du run montre un saut, la batterie applique un seuil resserre, calibre par simulation
# (`scripts/calibrer_placebo_v2.py`). Saut = la volatilite locale a au moins
# SEUIL_SAUT_VOLATILITE fois (ou au plus 1 / SEUIL) celle de DECALAGE_SAUT bougies plus tot.
SEUIL_SAUT_VOLATILITE = 2.5
DECALAGE_SAUT = 2 * PERIODE_VOLATILITE


def _sens(valeurs: pd.Series) -> np.ndarray:
    """+1 / -1 depuis `long` / `short` (moteur) ou depuis un nombre (trades importes)."""
    texte = valeurs.astype(str).str.lower()
    return np.where(texte.isin(("long", "1", "1.0")), 1.0,
                    np.where(texte.isin(("short", "-1", "-1.0")), -1.0, np.nan))


def part_tete(r: np.ndarray, part: float = PART_TETE) -> float:
    """Part des gains portee par les `part` meilleurs trades (definition de `robustesse`)."""
    r = np.asarray(r, dtype=float)
    r = r[np.isfinite(r)]
    if len(r) < 2:
        return float("nan")
    tries = np.sort(r)[::-1]
    gains = float(tries[tries > 0].sum())
    k = max(1, math.ceil(part * len(r)))
    return float(tries[:k].clip(min=0).sum() / gains) if gains > 0 else float("nan")


def _parts_tete_par_ligne(matrice: np.ndarray, part: float = PART_TETE) -> np.ndarray:
    """`part_tete` de chaque ligne d'une matrice tirages x trades, sans boucle par tirage."""
    tries = -np.sort(-matrice, axis=1)
    k = max(1, math.ceil(part * matrice.shape[1]))
    gains = np.where(tries > 0, tries, 0.0).sum(axis=1)
    tete = np.clip(tries[:, :k], 0.0, None).sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(gains > 0, tete / gains, np.nan)


def _volatilite_locale(df: pd.DataFrame) -> np.ndarray:
    """ATR / prix a chaque bougie, CAUSAL : lu a la bougie d'entree, comme le stop par defaut
    du moteur. Aucune bougie de la fenetre tenue n'y entre (simulation du 09/12/2026 : une
    estimation centree, qui voit le rendement du clone lui-meme, l'auto-normalise et resserre
    le placebo — 10 % de rejets sous l'hypothese nulle contre 7 % en causal). Avant que l'ATR
    soit defini : la mediane de la serie. Sans hauts ni bas (ou sur une serie plate) : NaN, et
    le rapport des volatilites vaut 1.
    """
    if not {"high", "low", "close"} <= set(df.columns):
        return np.full(len(df), np.nan)
    with np.errstate(divide="ignore", invalid="ignore"):
        vol = (espace_r.atr(df, PERIODE_VOLATILITE) / df["close"]).to_numpy(dtype=float)
    vol = np.where(np.isfinite(vol) & (vol > 0), vol, np.nan)
    if not np.isfinite(vol).any():
        return vol
    return np.where(np.isfinite(vol), vol, float(np.nanmedian(vol)))


def saut_de_volatilite(series: dict[str, pd.DataFrame]) -> dict:
    """La volatilite locale d'une serie du run saute-t-elle d'un coup ? (V2-16)

    Rend le plus grand rapport observe, a la hausse comme a la baisse, et `saut` s'il atteint
    SEUIL_SAUT_VOLATILITE. Sans serie exploitable : `saut` vaut None (inconnu), et la batterie
    applique alors le seuil resserre — l'inconnu ne relache rien.
    """
    rapports = {}
    for paire, df in series.items():
        if df is None or len(df) <= DECALAGE_SAUT:
            continue
        vol = _volatilite_locale(df)
        with np.errstate(divide="ignore", invalid="ignore"):
            rapport = vol[DECALAGE_SAUT:] / vol[:-DECALAGE_SAUT]
        rapport = rapport[np.isfinite(rapport) & (rapport > 0)]
        if len(rapport):
            rapports[paire] = float(max(rapport.max(), 1.0 / rapport.min()))
    if not rapports:
        return {"saut": None, "rapport_max": float("nan"), "par_paire": {},
                "seuil": SEUIL_SAUT_VOLATILITE, "decalage_bougies": DECALAGE_SAUT}
    pire = max(rapports.values())
    return {"saut": bool(pire >= SEUIL_SAUT_VOLATILITE), "rapport_max": pire,
            "par_paire": rapports, "seuil": SEUIL_SAUT_VOLATILITE,
            "decalage_bougies": DECALAGE_SAUT}


def _derive_par_bougie(cloture: np.ndarray) -> float:
    """Rendement simple moyen d'une bougie sur toute la serie : la derive que garde le clone."""
    with np.errstate(divide="ignore", invalid="ignore"):
        rendements = np.diff(cloture) / cloture[:-1]
    rendements = rendements[np.isfinite(rendements)]
    return float(rendements.mean()) if len(rendements) else 0.0


def _preparer(trades: pd.DataFrame, series: dict[str, pd.DataFrame], *, spread: bool,
              funding: bool, spread_modele: str,
              funding_manquant_pire: bool = False) -> tuple[list[dict], dict[str, int]]:
    """Par paire : les tableaux des trades clonables et ceux de la serie. Et les ecartes."""
    ecartes: dict[str, int] = {}
    paquets = []
    for paire, groupe in trades.groupby("paire", sort=True):
        df = series.get(paire)
        if df is None or df.empty or "close" not in df.columns or "date" not in df.columns:
            ecartes[f"{paire} : serie absente"] = len(groupe)
            continue
        n = len(df)
        sens = _sens(groupe["sens"])
        duree = pd.to_numeric(groupe["duree_bougies"], errors="coerce").to_numpy(dtype=float)
        risque = pd.to_numeric(groupe["risque"], errors="coerce").to_numpy(dtype=float)
        entree = pd.to_numeric(groupe["prix_entree"], errors="coerce").to_numpy(dtype=float)
        frais = (pd.to_numeric(groupe["frais_r"], errors="coerce").to_numpy(dtype=float)
                 if "frais_r" in groupe.columns else np.zeros(len(groupe)))
        r = pd.to_numeric(groupe["r"], errors="coerce").to_numpy(dtype=float)
        dates = pd.DatetimeIndex(pd.to_datetime(df["date"], utc=True)).as_unit("ns")
        moments = pd.to_datetime(groupe["ts_entree"], utc=True, errors="coerce")
        position = np.clip(dates.searchsorted(pd.DatetimeIndex(moments).as_unit("ns")),
                           0, n - 1)
        with np.errstate(divide="ignore", invalid="ignore"):
            risque_pct = risque / entree
        valides = (np.isfinite(sens) & np.isfinite(duree) & (duree >= 1)
                   & (n - duree >= 1) & np.isfinite(risque_pct) & (risque_pct > 0)
                   & np.isfinite(frais) & np.isfinite(r) & moments.notna().to_numpy())
        if (~valides).any():
            ecartes[f"{paire} : trade sans date, duree, risque ou R exploitable, ou plus long "
                    "que la serie"] = int((~valides).sum())
        if not valides.any():
            continue
        cloture = pd.to_numeric(df["close"], errors="coerce").to_numpy(dtype=float)
        volatilite = _volatilite_locale(df)
        spread_rel = (espace_r._serie_spread(df, espace_r.FENETRE_SPREAD, spread_modele)
                      if spread else np.zeros(n))
        # Deux cumuls : un trou de funding paie le pire de la serie DANS LE SENS du clone,
        # comme le trade reel (`espace_r.pires_funding`, v2) ; sans cette regle, zero.
        brut = (espace_r._serie_funding(df, garder_trous=funding_manquant_pire) if funding
                else np.zeros(n))
        pire_long, pire_short = (espace_r.pires_funding(brut) if funding_manquant_pire
                                 else (0.0, 0.0))
        cumul_long = np.cumsum(np.where(np.isnan(brut), pire_long, brut))
        cumul_short = np.cumsum(np.where(np.isnan(brut), pire_short, brut))
        paquets.append({"paire": paire, "n": n, "cloture": cloture,
                        "derive": _derive_par_bougie(cloture), "volatilite": volatilite,
                        "spread": spread_rel, "funding_long": cumul_long,
                        "funding_short": cumul_short,
                        "position": position[valides].astype(np.int64),
                        "volatilite_reelle": volatilite[position[valides]],
                        "sens": sens[valides], "duree": duree[valides].astype(np.int64),
                        "risque_pct": risque_pct[valides], "frais": frais[valides],
                        "r": r[valides]})
    return paquets, ecartes


def _cloner(paquet: dict, decalages: np.ndarray) -> np.ndarray:
    """Matrice tirages x trades des R nets des clones d'une paire.

    Ligne k : chaque entree reelle avancee de `decalages[k]` bougies, en boucle sur les
    entrees possibles du trade (0..n-d-1). Le meme decalage vaut pour toutes les paires.
    """
    duree = paquet["duree"]
    places = paquet["n"] - duree
    entree = (paquet["position"][None, :] + decalages[:, None]) % places[None, :]
    sortie = entree + duree[None, :]
    cloture, sens, risque_pct = paquet["cloture"], paquet["sens"], paquet["risque_pct"]
    derive = paquet["derive"] * duree
    with np.errstate(divide="ignore", invalid="ignore"):
        rendement = cloture[sortie] / cloture[entree] - 1.0
        rapport = paquet["volatilite_reelle"][None, :] / paquet["volatilite"][entree]
    rapport = np.where(np.isfinite(rapport) & (rapport > 0), rapport, 1.0)
    with np.errstate(divide="ignore", invalid="ignore"):
        r_brut = sens * (derive + rapport * (rendement - derive)) / risque_pct
    spread_r = 0.5 * (paquet["spread"][entree] + paquet["spread"][sortie]) / risque_pct
    funding_r = np.zeros_like(r_brut)
    for cote, cumul_cote in ((1.0, paquet["funding_long"]), (-1.0, paquet["funding_short"])):
        cols = sens == cote
        if cols.any():
            funding_r[:, cols] = (cote * (cumul_cote[sortie[:, cols]] - cumul_cote[entree[:, cols]])
                                  / risque_pct[cols])
    return r_brut - paquet["frais"] - spread_r - funding_r


def tirer(trades: pd.DataFrame, series: dict[str, pd.DataFrame], *, spread: bool = True,
          funding: bool = True, spread_modele: str = espace_r.MODELE_SPREAD,
          funding_manquant_pire: bool = False, n_tirages: int = N_TIRAGES,
          graine: int = 0) -> dict:
    """Le placebo d'une sequence de trades : distribution du R moyen sous entrees au hasard.

    `trades` : la sequence ENCHAINEE du moteur (colonnes `COLONNES`, `frais_r` si les frais
    ont ete factures). `series` : l'OHLCV de chaque paire, celui-la meme que le run a lu
    (meme timeframe : `duree_bougies` se compte dans ses bougies, `ts_entree` s'y retrouve).
    `spread` et `funding` : la politique de couts du run, appliquee aux clones comme elle l'a
    ete aux trades.

    Rend `{"raison": ...}` quand rien n'est clonable : une porte non executee, jamais un zero.
    """
    manquantes = [c for c in COLONNES if c not in trades.columns]
    if trades.empty or manquantes:
        return {"raison": "aucun trade" if trades.empty
                else f"colonnes absentes des trades : {manquantes}"}
    paquets, ecartes = _preparer(trades, series, spread=spread, funding=funding,
                                 spread_modele=spread_modele,
                                 funding_manquant_pire=funding_manquant_pire)
    if not paquets:
        return {"raison": "aucun trade clonable", "ecartes": ecartes}
    r_reels = np.concatenate([p["r"] for p in paquets])
    observe = float(r_reels.mean())
    n_decalages = max(p["n"] for p in paquets)

    rng = np.random.default_rng(graine)
    moyennes, parts = [], []
    restants = int(n_tirages)
    while restants > 0:
        taille = min(TAILLE_PAQUET, restants)
        decalages = rng.integers(0, n_decalages, size=taille)
        matrice = np.hstack([_cloner(p, decalages) for p in paquets])
        moyennes.append(np.nanmean(matrice, axis=1))
        parts.append(_parts_tete_par_ligne(np.nan_to_num(matrice, nan=0.0)))
        restants -= taille
    moyennes = np.concatenate(moyennes)
    parts = np.concatenate(parts)
    au_moins_aussi_bons = int((moyennes >= observe).sum())
    return {"n_tirages": int(n_tirages), "n_trades": int(len(trades)),
            "n_clones": int(len(r_reels)), "ecartes": ecartes,
            "n_decalages_possibles": int(n_decalages),
            "observe": observe,
            "placebo_moyenne": float(np.mean(moyennes)),
            "placebo_ecart_type": float(np.std(moyennes, ddof=1)) if len(moyennes) > 1
            else float("nan"),
            "placebo_centile_95": float(np.percentile(moyennes, 95.0)),
            "p_value": (au_moins_aussi_bons + 1) / (int(n_tirages) + 1),
            "part_tete_reelle": part_tete(r_reels),
            "part_tete_placebo_mediane": (float(np.nanmedian(parts))
                                          if np.isfinite(parts).any() else float("nan")),
            "graine": int(graine)}
