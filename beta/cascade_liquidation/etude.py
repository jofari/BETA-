"""Orchestration de l'Hypothese cascade de liquidation – version 1.

Ordre (fige au preenregistrement) :
1. grille minute de NIVEAUX_AMORCE a MESURE_FIN ; HAR ajuste sur 2020-2022 ; niveaux rejoues ;
2. par horizon (5, 15 min) : P(toucher) corrigee et P(casser) ajustees sur 2023 ;
   courbes de calibration sur 2024 (modeles geles) ;
3. par configuration (12) : simulation 2023 sans filtre d'esperance -> gain/perte moyens ;
   simulation 2024 avec le filtre -> les trades MESURES ; comparaison sortie au temps
   (informative) ; exposition maximale ; cascade contre sweep ;
4. diagnostic : niveaux reconstruits contre liquidations observees (DS1, periode 1).
Aucune etape ne relit un resultat d'une etape posterieure.
"""

from __future__ import annotations

import logging
from itertools import product

import numpy as np
import pandas as pd

from beta.cascade_liquidation import donnees, niveaux, probabilites, simulation, volatilite
from beta.cascade_liquidation import parametres as P
from beta.lake import lecture

log = logging.getLogger(__name__)

CONFIGS = [simulation.Config(e, h, s) for e, h, s in product("ABC", P.HORIZONS_MIN, (1, 2))]


def preparer(debut_niveaux: str = P.NIVEAUX_AMORCE, fin: str = P.MESURE_FIN) -> tuple[pd.DataFrame, dict]:
    """Grille minute avec volatilite et niveaux. Rend (df, infos)."""
    rv_har = volatilite.rv_journaliere(
        lecture.vision("aggTrades", "BTC", P.HAR_DEBUT, fin, ("cloture",))
        .rename(columns={"cloture": "c"}))
    coef = volatilite.ajuster_har(rv_har[(rv_har.index >= P.HAR_DEBUT) & (rv_har.index <= P.HAR_FIN)])
    rv_prevue = volatilite.prevoir(rv_har, coef)
    df = donnees.charger_minutes(debut_niveaux, fin)
    df = volatilite.joindre(df, rv_prevue)
    pas = donnees.table_oi(debut_niveaux, fin)
    etats = niveaux.reconstruire(pas)
    df = niveaux.niveaux_par_minute(df, etats)
    infos = {"har_coefficients": coef.tolist(),
             "minutes": int(len(df)), "minutes_sans_prix": int(df["c"].isna().sum()),
             "minutes_sans_mark": int(df["mark_c"].isna().sum()),
             "minutes_sans_oi": int(df["oi"].isna().sum()),
             "minutes_sans_profondeur": int(df["usd_bid_100"].isna().sum()),
             "minutes_sans_dvol": int(df["dvol"].isna().sum()),
             "pas_oi": int(len(pas))}
    return df, infos


def _periode(df: pd.DataFrame, debut: str, fin: str) -> pd.DataFrame:
    d = df["date"]
    return df[(d >= pd.Timestamp(debut, tz="UTC"))
              & (d < pd.Timestamp(fin, tz="UTC") + pd.Timedelta(days=1))].reset_index(drop=True)


def ajuster_modeles(ech: pd.DataFrame) -> dict:
    """P(toucher) corrigee sur tout l'echantillon ; P(casser) sur les minutes suivies d'un contact."""
    vt = list(probabilites.VARIABLES_TOUCHER)
    vc = list(probabilites.VARIABLES_CASSER)
    a = ech.dropna(subset=vt)
    toucher = probabilites.ajuster(a[vt], a["touche"].to_numpy(dtype=float))
    b = ech[ech["touche"]].dropna(subset=vc)
    casser = probabilites.ajuster(b[vc], b["cascade"].to_numpy(dtype=float))
    return {"toucher": toucher, "casser": casser,
            "lignes_ecartees_toucher": int(len(ech) - len(a)),
            "lignes_ecartees_casser": int(ech["touche"].sum() - len(b))}


def probas_minute(df: pd.DataFrame, modeles: dict, horizon: int) -> dict:
    """P(toucher) et P(casser | toucher) a chaque minute, par cote (NaN si une variable manque)."""
    sortie = {}
    for cote in probabilites.COTES:
        v = probabilites.variables(df, cote, horizon)
        pt = probabilites.predire(modeles["toucher"], v)
        pc = probabilites.predire(modeles["casser"], v)
        ok = v[list(probabilites.VARIABLES_TOUCHER + probabilites.VARIABLES_CASSER)].notna().all(axis=1)
        sortie[cote] = {"toucher": np.where(ok, pt, np.nan), "casser": np.where(ok, pc, np.nan)}
    return sortie


def calibrer(ech: pd.DataFrame, modeles: dict) -> dict:
    vt = list(probabilites.VARIABLES_TOUCHER)
    vc = list(probabilites.VARIABLES_CASSER)
    a = ech.dropna(subset=vt + vc)
    pt = probabilites.predire(modeles["toucher"], a)
    pc = probabilites.predire(modeles["casser"], a)
    t = a["touche"].to_numpy(dtype=float)
    touchees = a["touche"].to_numpy()
    return {
        "toucher_base_reflexion": probabilites.calibration(a["p_base"].to_numpy(), t),
        "toucher_corrigee": probabilites.calibration(pt, t),
        "casser_si_toucher": probabilites.calibration(pc[touchees], a["cascade"].to_numpy(dtype=float)[touchees]),
        "cascade_combinee": probabilites.calibration(pt * pc, a["cascade"].to_numpy(dtype=float)),
    }


def resume_trades(t: pd.DataFrame) -> dict:
    if t.empty:
        return {"n": 0}
    r = t["r"]
    courbe = r.cumsum()
    dd = float((courbe - courbe.cummax().clip(lower=0)).min())
    sortie = {"n": int(len(t)), "r_moyen": float(r.mean()), "r_total": float(r.sum()),
              "taux_reussite": float((r > 0).mean()), "drawdown_max_r": dd,
              "resultat_net_pct_capital": float(r.sum() * P.RISQUE_PAR_TRADE_PCT)}
    for typ in ("cascade", "sweep"):
        s = t[t["type"] == typ]["r"]
        sortie[f"{typ}_n"] = int(len(s))
        sortie[f"{typ}_r_moyen"] = float(s.mean()) if len(s) else None
    sortie["raisons_sortie"] = t["raison_sortie"].value_counts().to_dict()
    return sortie


def executer(df: pd.DataFrame) -> dict:
    """Etapes 2 et 3 : modeles, calibration, puis les 12 configurations."""
    aj = _periode(df, P.AJUSTEMENT_DEBUT, P.AJUSTEMENT_FIN)
    me = _periode(df, P.MESURE_DEBUT, P.MESURE_FIN)
    resultats = {"horizons": {}, "configurations": {}}
    probas = {}
    for h in P.HORIZONS_MIN:
        log.info("horizon %d min : echantillons, ajustement, calibration", h)
        ech_aj = probabilites.echantillon(aj, h)
        modeles = ajuster_modeles(ech_aj)
        ech_me = probabilites.echantillon(me, h)
        resultats["horizons"][h] = {
            "modeles": modeles, "calibration_mesure": calibrer(ech_me, modeles),
            "echantillon_ajustement": {"n": int(len(ech_aj)), "contacts": int(ech_aj["touche"].sum()),
                                       "cascades": int(ech_aj["cascade"].sum())},
            "echantillon_mesure": {"n": int(len(ech_me)), "contacts": int(ech_me["touche"].sum()),
                                   "cascades": int(ech_me["cascade"].sum())}}
        probas[h] = (probas_minute(aj, modeles, h), probas_minute(me, modeles, h))
    trades_mesure = {}
    for cfg in CONFIGS:
        p_aj, p_me = probas[cfg.horizon]
        t_aj = simulation.simuler(aj, cfg, p_aj)
        esp = simulation.esperance_depuis(t_aj)
        t_me = simulation.simuler(me, cfg, p_me, esp)
        t_temps = simulation.simuler(me, cfg, p_me, esp, sortie="temps")
        trades_mesure[cfg.nom] = t_me
        resultats["configurations"][cfg.nom] = {
            "titre": cfg.titre, "entree": cfg.entree, "horizon": cfg.horizon,
            "stabilisation": cfg.stabilisation,
            "esperance_2023": esp, "filtre_esperance_applique": esp is not None,
            "ajustement_2023": resume_trades(t_aj), "mesure_2024": resume_trades(t_me),
            "comparaison_sortie_temps_2024": resume_trades(t_temps),
            "exposition_2024": simulation.exposition_max(t_me)}
        log.info("%s : %d trades mesures", cfg.nom, len(t_me))
    return {"resultats": resultats, "trades": trades_mesure}


def valider_niveaux_ds1() -> dict:
    """Diagnostic : les clusters reconstruits attrapent-ils les liquidations observees ?

    Pour chaque liquidation BTCUSDT observee (DS1, periode 1 apres amorcage), l'etat des
    niveaux CONNU a son heure : touchee si un cluster du bon cote est a +-0,25 % de son prix.
    Reference : la part de la bande 0-3 % du bon cote couverte par ces fenetres de +-0,25 %
    (le taux qu'aurait une liquidation placee au hasard dans la bande). Lift = taux / reference.
    """
    pas = donnees.table_oi(P.DS1_AMORCE, P.DS1_VALIDATION_FIN)
    etats = niveaux.reconstruire(pas)
    liq = donnees.liquidations_ds1(P.DS1_VALIDATION_DEBUT, P.DS1_VALIDATION_FIN)
    connu = etats["connu"].to_numpy()
    tol = 0.0025
    sortie = {}
    for cote_liq, colonne, dessous in (("SELL", "longs_prix", True), ("BUY", "shorts_prix", False)):
        l = liq[liq["cote"] == cote_liq]
        k = np.searchsorted(connu, l["ts_source"].to_numpy(), side="right") - 1
        touche, couverture, usd = [], [], []
        for (prix, montant), j in zip(l[["prix", "usd"]].to_numpy(), k):
            if j < 0:
                continue
            clusters = etats[colonne].iloc[j]
            ref = float(pas["vwap"].iloc[j]) if np.isfinite(pas["vwap"].iloc[j]) else prix
            touche.append(bool(clusters.size and np.min(np.abs(np.log(prix / clusters))) <= tol))
            # couverture de la bande [0, 3 %] par les fenetres de +-0,25 % autour des clusters
            bande = np.linspace(0, P.DISTANCE_MAX, 301)
            pts = ref * (1 - bande) if dessous else ref * (1 + bande)
            couvert = (np.min(np.abs(np.log(pts[:, None] / clusters[None, :])), axis=1) <= tol) \
                if clusters.size else np.zeros(len(pts), dtype=bool)
            couverture.append(float(couvert.mean()))
            usd.append(montant)
        touche, usd = np.array(touche), np.array(usd)
        ref_moy = float(np.mean(couverture)) if couverture else None
        taux = float(touche.mean()) if len(touche) else None
        taux_usd = float(usd[touche].sum() / usd.sum()) if len(usd) and usd.sum() > 0 else None
        sortie["longs_liquides" if dessous else "shorts_liquides"] = {
            "n_liquidations": int(len(touche)), "usd": float(usd.sum()) if len(usd) else 0.0,
            "taux_attrapees": taux, "taux_attrapees_usd": taux_usd,
            "reference_hasard": ref_moy,
            "lift": (taux / ref_moy) if taux is not None and ref_moy else None}
    sortie["periode"] = [P.DS1_VALIDATION_DEBUT, P.DS1_VALIDATION_FIN]
    sortie["amorcage_depuis"] = P.DS1_AMORCE
    sortie["avertissement"] = ("liquidations Binance echantillonnees (une par seconde au plus) : "
                               "minorant, biaise contre les grosses cascades")
    return sortie
