"""La batterie v2 (Jonas, 09/12/2026, corrigee le 10/12) : cinq phases (0 a 4), cinq verdicts,
arret au premier echec, et des MENTIONS qui accompagnent le verdict sans le changer.

Texte de Jonas, applique tel quel (`DECISIONS.md`, § Batterie v2) :

    0 Justesse   couts inclus, pas de regard dans le futur, biais de survie (statut), ordres
                 limites remplis seulement s'ils sont traverses, journal des essais, puissance
    1 Filtres    esperance > 0 a couts d'execution x 2, Sharpe annualise > 0,5 (P&L journalier
                 marque au marche, le meme que l'alpha)
    2 Chance     placebo (test central), Sharpe degonfle >= 0,95, IC bootstrap par blocs > 0,
                 concentration, plateau (70 % des voisins informatifs), stabilite, PBO < 0,20
    3 Hors ech.  le coffre : puissance, puis esperance > 0 et >= 50 % de celle en echantillon
    4 Reference  selon le type de strategie declare (invariant n° 6, Jonas 10/12) : hold a
                 volatilite egale (long seul), alpha sur l'actif (un actif, long et short),
                 alpha sur le BTC (plusieurs paires), neutralite au BTC (neutre au marche)

Verdicts, dans cet ordre de priorite : INVALIDE > INDECIDABLE (puissance) > INFIRMEE >
INDECIDABLE (porte non executee, hors echantillon) > NEUTRE > VALIDEE.

Mentions (Jonas, 10/12/2026 : le funding « ne coupe ni n'invalide, il est marque ») : la
dependance au funding (esperance hors funding <= 0, ou <= 0 sous funding stresse : cout x 2,
revenu x 0,5) et le biais de survie non verifie d'une strategie multi-paires. Elles sont
ecrites a cote du verdict, jamais dans `portes`.

Trois regles portees par le code :

1. **Arret au premier echec de phase.** Une phase ne tourne que si la precedente est
   entierement franchie. Les portes non atteintes valent `None` (non executees), jamais `True`.
2. **Le hors echantillon ne s'ouvre que si les phases 0 a 2 sont TOUTES franchies**, et sa
   puissance attendue suffisante : `hors_echantillon` est une fonction que ce module appelle
   au plus une fois, et seulement a ce moment-la. L'ouvrir pour une candidate deja infirmee le
   brulerait pour rien.
3. **Une porte sans objet n'est pas une porte non executee.** La PBO d'un lot de moins de 10
   candidates, les references de la phase 4 qui ne sont pas celles de son type : absentes de
   `portes`,
   expliquees dans `detail["sans_objet"]`. Une porte requise et non executee, elle, interdit
   VALIDEE.

Le module ne connait que des series et des fonctions qui en rendent : jamais une strategie,
jamais le lake (regle n° 3 de `beta/stats/CLAUDE.md`). Le moteur fournit les series.
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
import pandas as pd
from scipy import stats

from beta.stats import (
    bootstrap,
    descriptif,
    multitest,
    pbo,
    placebo,
    puissance,
    reference,
    risque,
    robustesse,
)

VERSION = "v2"

# Seuils du texte de Jonas (09/12/2026). Les modifier est une decision a consigner dans
# DECISIONS.md, jamais un reglage apres avoir vu un resultat.
MULTIPLE_COUTS = 2.0                  # F1 : frais + slippage + spread multiplies par 2
SEUIL_SHARPE_ANNUEL = 0.5             # F2
SEUIL_P_PLACEBO = 0.05                # C1, volatilite sans saut
# C1 quand une serie du run montre un saut de volatilite (Jonas 10/12/2026, V2-16) : le plus
# petit 5e centile des p nulles dans `scripts/calibrer_placebo_v2.py` (0,0409 le 10/12, 1 000
# repetitions x 1 000 tirages, quatre longueurs de bloc), arrondi du cote severe.
SEUIL_P_PLACEBO_SAUT = 0.04
SEUIL_DSR = 0.95                      # C2
NIVEAU_IC = 0.95                      # C3 : IC bilateral, borne basse au 2,5e centile
SEUIL_PLATEAU = 0.70                  # C5
SEUIL_PBO = 0.20                      # C7
N_MIN_LOT_PBO = 10                    # C7 : sans objet sous 10 candidates
RATIO_HORS_ECHANTILLON = 0.50         # H2
NIVEAU_IC_ALPHA = 0.95                # A1 : IC bilateral de la constante
DRAWDOWN_VISE_PCT = 25.0              # informatif : taille de position max
# Funding stresse (Jonas 10/12/2026, V2-7) : dans le sens defavorable. Une mention, pas une porte.
STRESS_FUNDING_COUT = 2.0             # funding paye : x 2
STRESS_FUNDING_REVENU = 0.5           # funding encaisse : x 0,5
# A3 (neutre au marche) : |correlation| du P&L marque au marche avec le BTC. A confirmer.
SEUIL_CORRELATION_NEUTRE = 0.20

# Types de strategie (Jonas 10/12/2026, invariant n° 6), declares au preenregistrement.
LONG_SEUL, MONO_ACTIF, MULTI_PAIRES, NEUTRE_MARCHE = (
    "long_seul", "mono_actif", "multi_paires", "neutre")
TYPES_STRATEGIE = (LONG_SEUL, MONO_ACTIF, MULTI_PAIRES, NEUTRE_MARCHE)
FACTEUR_MARCHE = "BTC"

# Parametres de METHODE, fixes avant tout resultat (regle n° 4 du dossier).
SEUIL_COUVERTURE_FUNDING = 0.99       # J1 : part des bougies d'un perpetuel au funding connu
REMPLISSAGE_EXIGE = "traverse"        # J4 : un ordre limite (la cible) doit etre traverse
N_REPETITIONS_BOOTSTRAP = bootstrap.N_REPETITIONS

JUSTESSE = ("J1_couts_inclus", "J2_causalite", "J4_ordres_limites", "J5_journal_des_essais",
            "J7_type_strategie")
PUISSANCE = ("J6_puissance",)
FILTRES = ("F1_couts_x2", "F2_sharpe_annuel")
CHANCE = ("C1_placebo", "C2_sharpe_degonfle", "C3_intervalle_bootstrap", "C4_concentration",
          "C5_plateau", "C6_stabilite", "C7_pbo")
HORS_ECHANTILLON = ("H1_puissance_hors_echantillon", "H2_hors_echantillon")
# La phase 4 juge contre la reference du TYPE declare : une seule de ces portes par candidate.
REFERENCE_DU_TYPE = {LONG_SEUL: "A2_buy_and_hold", MONO_ACTIF: "A1_alpha_actif",
                     MULTI_PAIRES: "A1_alpha_btc", NEUTRE_MARCHE: "A3_neutralite_btc"}
ALPHA = ("A1_alpha_actif", "A1_alpha_btc", "A2_buy_and_hold", "A3_neutralite_btc")
PORTES = JUSTESSE + PUISSANCE + FILTRES + CHANCE + HORS_ECHANTILLON + ALPHA

# J3 (biais de survie) n'est pas une porte : c'est un STATUT, « verifie » ou « non verifie »
# (texte de Jonas). Il est publie dans `detail` et dans les reserves, il ne bloque rien.
SURVIE = "J3_biais_de_survie"


# =========================================================================================
# Le verdict
# =========================================================================================

def issue(portes: dict) -> str:
    """Traduit les portes en verdict v2, par ordre de priorite. `portes` = les requises seules.

    Un groupe « echoue » si une de ses portes vaut False ; il « manque » si une de ses portes
    n'est pas True (False ou None). Une porte sans objet n'est pas dans `portes`.
    """
    from beta.moteur.contrats import (
        INDECIDABLE,
        INFIRMEE,
        INVALIDE,
        NEUTRE,
        VALIDEE,
    )

    def echoue(groupe: tuple[str, ...]) -> bool:
        return any(portes.get(p) is False for p in groupe if p in portes)

    def manque(groupe: tuple[str, ...]) -> bool:
        return any(portes[p] is not True for p in groupe if p in portes)

    if not portes:
        return INDECIDABLE
    if echoue(JUSTESSE):
        return INVALIDE
    if manque(PUISSANCE):
        return INDECIDABLE
    if echoue(FILTRES) or echoue(CHANCE):
        return INFIRMEE
    if manque(JUSTESSE + FILTRES + CHANCE):
        return INDECIDABLE
    if echoue(("H2_hors_echantillon",)):
        return INFIRMEE
    if manque(HORS_ECHANTILLON):
        return INDECIDABLE
    if echoue(ALPHA):
        return NEUTRE
    if manque(ALPHA):
        return INDECIDABLE
    return VALIDEE


def requises(taille_lot: int, type_strategie: str | None) -> tuple[str, ...]:
    """Les portes qui s'appliquent a cette candidate, dans l'ordre de `PORTES`.

    Phase 4 : la seule reference de son type. Type inconnu : les quatre restent requises et
    J7 echoue (INVALIDE) — un type absent ne choisit pas la reference la plus facile.
    """
    exclues = set()
    if taille_lot < N_MIN_LOT_PBO:
        exclues.add("C7_pbo")
    if type_strategie in REFERENCE_DU_TYPE:
        exclues |= set(ALPHA) - {REFERENCE_DU_TYPE[type_strategie]}
    return tuple(p for p in PORTES if p not in exclues)


# =========================================================================================
# Petits calculs sur les trades
# =========================================================================================

def _r(trades: pd.DataFrame) -> np.ndarray:
    if trades is None or trades.empty or "r" not in trades.columns:
        return np.empty(0, dtype=float)
    r = pd.to_numeric(trades["r"], errors="coerce").to_numpy(dtype=float)
    return r[np.isfinite(r)]


def _chronologique(trades: pd.DataFrame) -> np.ndarray:
    """Les R dans l'ordre des SORTIES : celui ou la courbe d'equity les encaisse."""
    if trades.empty or "r" not in trades.columns:
        return np.empty(0, dtype=float)
    t = trades.sort_values("ts_sortie") if "ts_sortie" in trades.columns else trades
    r = pd.to_numeric(t["r"], errors="coerce").to_numpy(dtype=float)
    return r[np.isfinite(r)]


def _instants(valeurs) -> pd.DatetimeIndex:
    """Des horodatages UTC en nanosecondes, quelle que soit l'unite d'origine."""
    return pd.DatetimeIndex(pd.to_datetime(valeurs, utc=True)).as_unit("ns")


def pnl_journalier_marque(trades: pd.DataFrame,
                          series: dict[str, pd.DataFrame]) -> pd.Series:
    """P&L journalier en R MARQUE AU MARCHE : chaque trade reparti sur les jours ou il est tenu.

    La SEULE serie journaliere de la v2 : F2 (Sharpe) et la phase 4 la lisent toutes deux
    (Jonas 10/12/2026, V2-8 : en R clotures, la volatilite des trades de plusieurs jours est
    ecrasee et le Sharpe gonfle). Relecture critique du 09/12/2026 : un trade tenu dix jours
    dont tout le R
    tombe le jour de sa sortie se regresse sur le seul rendement du BTC de ce jour-la : le beta
    s'effondre et la derive du marche passe dans l'alpha. En simulation (pur beta : toujours
    long, trades de dix jours, BTC a +0,15 %/jour et 3,5 % de volatilite sur quatre ans), A1
    passait 14 fois sur 40 en R clotures, 0 sur 40 marque au marche. Ici, chaque bougie tenue
    rapporte sens x (cloture - cloture precedente) / risque, la premiere depuis le prix
    d'entree, au jour UTC de la bougie ; le reste du R (sortie a la barriere plutot qu'a la
    cloture, couts) tombe le jour de la sortie. La somme par trade vaut donc exactement son R.
    Un trade dont la serie manque tombe en entier le jour de sa sortie.
    """
    colonnes = {"paire", "ts_entree", "ts_sortie", "sens", "risque", "prix_entree", "r"}
    if trades is None or trades.empty or not colonnes <= set(trades.columns):
        return pd.Series(dtype=float)
    jours: list[np.ndarray] = []
    valeurs: list[np.ndarray] = []
    for paire, groupe in trades.groupby("paire", sort=False):
        groupe = groupe.dropna(subset=["r", "ts_sortie"])
        # Tout en nanosecondes : pandas 3 garde l'unite du lake (us), et `asi8` la suit.
        sorties = _instants(groupe["ts_sortie"]).floor("D")
        r = pd.to_numeric(groupe["r"], errors="coerce").to_numpy(dtype=float)
        df = series.get(paire)
        if df is None or df.empty or not {"date", "close"} <= set(df.columns):
            jours.append(sorties.asi8)
            valeurs.append(r)
            continue
        dates = _instants(df["date"])
        jours_bougie = dates.floor("D").asi8
        cloture = pd.to_numeric(df["close"], errors="coerce").to_numpy(dtype=float)
        entrees = dates.searchsorted(_instants(groupe["ts_entree"]))
        fins = dates.searchsorted(_instants(groupe["ts_sortie"]))
        sens = np.where(groupe["sens"].astype(str).str.lower() == "short", -1.0, 1.0)
        risque = pd.to_numeric(groupe["risque"], errors="coerce").to_numpy(dtype=float)
        prix = pd.to_numeric(groupe["prix_entree"], errors="coerce").to_numpy(dtype=float)
        for k in range(len(groupe)):
            i, e = int(entrees[k]), min(int(fins[k]), len(dates) - 1)
            if not (np.isfinite(risque[k]) and risque[k] > 0 and np.isfinite(prix[k])) \
                    or e <= i or i >= len(dates):
                jours.append(sorties.asi8[k:k + 1])
                valeurs.append(r[k:k + 1])
                continue
            chemin = np.concatenate([[prix[k]], cloture[i + 1:e + 1]])
            increments = sens[k] * np.diff(chemin) / risque[k]
            increments = np.where(np.isfinite(increments), increments, 0.0)
            increments[-1] += r[k] - float(increments.sum())
            jours.append(jours_bougie[i + 1:e + 1])
            valeurs.append(increments)
    if not jours:
        return pd.Series(dtype=float)
    par_jour = pd.Series(np.concatenate(valeurs)).groupby(np.concatenate(jours)).sum()
    index = pd.to_datetime(par_jour.index.to_numpy(dtype=np.int64), utc=True)
    pnl = pd.Series(par_jour.to_numpy(dtype=float), index=index)
    calendrier = pd.date_range(index.min(), index.max(), freq="D")
    return pnl.reindex(calendrier, fill_value=0.0)


def serie_de_pertes_max(r: np.ndarray) -> int:
    """La plus longue suite de trades perdants consecutifs (R < 0)."""
    plus_longue = courante = 0
    for valeur in r:
        courante = courante + 1 if valeur < 0 else 0
        plus_longue = max(plus_longue, courante)
    return plus_longue


def drawdown_max_r(r: np.ndarray) -> float:
    """Le plus grand recul de la somme cumulee des R, depuis un sommet (zero compris)."""
    if not len(r):
        return float("nan")
    cumul = np.cumsum(r)
    sommets = np.maximum.accumulate(np.concatenate([[0.0], cumul]))[1:]
    return float(np.max(sommets - cumul))


def _metriques(trades: pd.DataFrame, pnl: pd.Series) -> dict:
    """Le profil de la candidate : ce que tout lecteur cherche, sans seuil ni verdict."""
    m = descriptif.resumer(trades)
    r = _chronologique(trades)
    gains, pertes = r[r > 0], r[r < 0]
    dd = drawdown_max_r(r)
    m.update({
        "rr": (float(gains.mean() / abs(pertes.mean())) if len(gains) and len(pertes)
               else float("nan")),
        "profit_factor_r": (float(gains.sum() / abs(pertes.sum())) if len(pertes)
                            else float("nan")),
        "serie_pertes_max": serie_de_pertes_max(r),
        "drawdown_max_r": dd,
        # Courbe a risque fixe, non composee : le drawdown en % du capital initial vaut
        # risque par trade x drawdown en R. D'ou le risque par trade qui le tient sous 25 %.
        "risque_par_trade_max_pct": (DRAWDOWN_VISE_PCT / dd if np.isfinite(dd) and dd > 0
                                     else float("nan")),
        "sharpe_annuel": reference.sharpe_annuel(pnl),
    })
    return m


def _jours(series: dict[str, pd.DataFrame]) -> float:
    """Duree couverte par les series du run, en jours : premiere a derniere bougie, toutes
    paires confondues."""
    debuts, fins = [], []
    for df in series.values():
        if df is not None and not df.empty and "date" in df.columns:
            dates = pd.to_datetime(df["date"], utc=True)
            debuts.append(dates.min())
            fins.append(dates.max())
    if not debuts:
        return float("nan")
    return float((max(fins) - min(debuts)) / pd.Timedelta(days=1)) + 1.0


# =========================================================================================
# Phase 0 — justesse
# =========================================================================================

def couts_inclus(execution: dict, series: dict[str, pd.DataFrame]) -> tuple[bool, dict]:
    """J1 : frais, slippage, spread et funding factures, et le funding connu sur 99 % des
    bougies de chaque perpetuel. Le reste est facture au PIRE funding observe sur la serie,
    dans le sens du trade (Jonas 10/12/2026, V2-9 ; `espace_r.evaluer(funding_manquant_pire=)`),
    jamais a zero : J1 exige donc aussi ce remplissage."""
    manques = []
    if not float(execution.get("frais_pct") or 0) > 0:
        manques.append("frais nuls")
    if not float(execution.get("slippage_pct") or 0) > 0:
        manques.append("slippage nul")
    if not execution.get("spread"):
        manques.append("spread non facture")
    if not execution.get("funding"):
        manques.append("funding non facture")
    elif not execution.get("funding_manquant_pire"):
        manques.append("bougies sans funding facturees a zero, pas au pire funding observe")
    couverture = {}
    for paire in execution.get("perpetuels") or ():
        df = series.get(paire)
        if df is None or df.empty:
            continue
        taux = (pd.to_numeric(df["funding_rate"], errors="coerce") if "funding_rate" in df
                else pd.Series(np.nan, index=df.index))
        couverture[paire] = float(np.isfinite(taux.to_numpy(dtype=float)).mean())
        if couverture[paire] < SEUIL_COUVERTURE_FUNDING:
            manques.append(f"funding de {paire} connu sur {couverture[paire]:.1%} des bougies "
                           f"(seuil {SEUIL_COUVERTURE_FUNDING:.0%})")
    return not manques, {"manques": manques, "couverture_funding": couverture,
                         "seuil_couverture": SEUIL_COUVERTURE_FUNDING}


def type_conforme(type_strategie: str | None, trades: pd.DataFrame,
                  paires: list[str]) -> tuple[bool | None, dict]:
    """J7 : le type declare au preenregistrement colle-t-il aux trades et aux paires du run ?

    Il choisit la reference de la phase 4 : un type faux choisirait la plus facile (un « un
    actif » qui ne prend que des longs echapperait au hold). D'ou : long seul = aucun short ;
    un actif = une seule paire et des shorts ; plusieurs paires = au moins deux paires et des
    shorts ; neutre = au moins deux paires, des longs et des shorts.
    """
    if type_strategie not in TYPES_STRATEGIE:
        return False, {"raison": f"type de strategie {type_strategie!r} inconnu ou absent "
                                 f"(connus : {TYPES_STRATEGIE})"}
    sens = (trades["sens"].astype(str).str.lower() if len(trades) and "sens" in trades.columns
            else pd.Series(dtype=str))
    longs, shorts = bool((sens == "long").any()), bool((sens == "short").any())
    n_paires = len(paires)
    ecarts = []
    if type_strategie == LONG_SEUL and shorts:
        ecarts.append("declare long seul, mais prend des shorts")
    if type_strategie != LONG_SEUL and longs and not shorts:
        ecarts.append("ne prend que des longs : c'est une strategie long seul (reference : "
                      "le hold)")
    if type_strategie == MONO_ACTIF and n_paires != 1:
        ecarts.append(f"declare sur un actif, mais trade {n_paires} paires")
    if type_strategie in (MULTI_PAIRES, NEUTRE_MARCHE) and n_paires < 2:
        ecarts.append(f"declare sur plusieurs paires, mais n'en trade que {n_paires}")
    return not ecarts, {"type": type_strategie, "ecarts": ecarts, "n_paires": n_paires,
                        "longs": longs, "shorts": shorts}


def puissance_realisee(r: np.ndarray, preenregistrement: dict,
                       take_profit_r: float | None) -> tuple[bool | None, dict]:
    """J6 : le nombre effectif de trades suffit-il pour l'edge vise ?

    L'ecart-type est le plus grand de celui suppose au preenregistrement et de celui realise :
    la dispersion des R n'est pas l'effet mesure, la lire ne flatte rien, et elle ne peut que
    durcir la porte si l'hypothese etait optimiste.
    """
    edge = preenregistrement.get("edge_vise_r")
    if edge is None:
        return None, {"raison": "aucun edge vise au preenregistrement (`edge_vise_r`)"}
    # La cible declaree au preenregistrement fixe la borne, comme dans `verifier_v2` ; le
    # moteur refuse un run v2 qui en change. Celle du run ne sert qu'a defaut.
    cible = preenregistrement.get("take_profit_r") or take_profit_r
    sigma, source = puissance.sigma_suppose(preenregistrement.get("sigma_r_suppose"), cible)
    realise = float(np.std(r, ddof=1)) if len(r) > 1 else float("nan")
    retenu = max(sigma, realise) if np.isfinite(realise) else sigma
    requis = puissance.n_requis(float(edge), retenu)
    effectif = descriptif.n_effectif(r) if len(r) else 0.0
    return bool(effectif >= requis), {
        "edge_vise_r": float(edge), "sigma_r_suppose": sigma, "source_sigma": source,
        "sigma_r_realise": realise, "sigma_r_retenu": retenu, "n_requis": requis,
        "n": int(len(r)), "n_effectif": float(effectif),
        "n_trades_attendu": preenregistrement.get("n_trades_attendu")}


# =========================================================================================
# Phase 1 — filtres rapides
# =========================================================================================

def couts_x2(trades: pd.DataFrame) -> tuple[bool | None, dict]:
    """F1 : esperance a frais + slippage + spread multiplies par MULTIPLE_COUTS.

    Le funding n'est PAS multiplie : il peut etre un revenu (un short quand il est positif), et
    le doubler AMELIORERAIT le R. Il a sa propre porte, F3. Memes trades, memes sorties : seuls
    les couts d'execution changent, comme `robustesse.stress_couts`.
    """
    colonnes = {"r", "frais_r", "spread_r"}
    if not colonnes <= set(trades.columns):
        return None, {"raison": "trades sans detail des couts (frais_r, spread_r)"}
    t = trades[list(colonnes)].apply(pd.to_numeric, errors="coerce").dropna()
    if t.empty:
        return None, {"raison": "aucun trade"}
    r = t["r"] - (MULTIPLE_COUTS - 1.0) * (t["frais_r"] + t["spread_r"])
    moyenne = float(r.mean())
    return bool(moyenne > 0), {"multiple": MULTIPLE_COUTS, "r_moyen": float(t["r"].mean()),
                               "r_moyen_couts_x2": moyenne, "n": int(len(t))}


def sharpe_annuel(pnl: pd.Series) -> tuple[bool | None, dict]:
    """F2 : Sharpe annualise (racine de 365) du P&L journalier en R MARQUE AU MARCHE, couts
    normaux (V2-8 : la meme serie que la phase 4)."""
    sr = reference.sharpe_annuel(pnl)
    if not np.isfinite(sr):
        return None, {"raison": f"Sharpe incalculable sur {len(pnl)} jour(s)"}
    return bool(sr > SEUIL_SHARPE_ANNUEL), {"sharpe_annuel": sr, "seuil": SEUIL_SHARPE_ANNUEL,
                                            "n_jours": int(len(pnl))}


def dependance_au_funding(trades: pd.DataFrame) -> tuple[list[str], dict]:
    """La strategie depend-elle du funding ? Une MENTION, jamais une porte (Jonas 10/12/2026 :
    « je ne veux pas que ca coupe ou invalide la strategie, seulement que ce soit marque »).

    Deux lectures, sur les memes trades :
    - hors funding (V2-5) : le funding rendu, l'esperance reste-t-elle > 0 ?
    - funding stresse dans le sens defavorable (V2-7) : paye x 2, encaisse x 0,5.
    Rend les mentions (vide si rien a marquer) et le detail chiffre. Une strategie dont
    l'esperance nette n'est deja pas positive ne « depend » pas du funding : rien a marquer
    (constate au premier diagnostic du 10/12/2026, R2 perdante marquee a tort).
    """
    if not {"r", "funding_r"} <= set(trades.columns):
        return [], {"raison": "trades sans detail du funding (funding_r)"}
    t = trades[["r", "funding_r"]].apply(pd.to_numeric, errors="coerce").dropna()
    if t.empty:
        return [], {"raison": "aucun trade"}
    f = t["funding_r"]                        # > 0 : un cout paye ; < 0 : un revenu encaisse
    hors = float((t["r"] + f).mean())
    stresse = float((t["r"] - np.where(f > 0, (STRESS_FUNDING_COUT - 1.0) * f,
                                       (STRESS_FUNDING_REVENU - 1.0) * f)).mean())
    mentions = []
    net = float(t["r"].mean())
    if net > 0 and not hors > 0:
        mentions.append(f"DEPEND DU FUNDING : esperance hors funding {hors:+.4f} R par trade")
    if net > 0 and not stresse > 0:
        mentions.append(f"FRAGILE AU FUNDING : esperance {stresse:+.4f} R par trade sous funding "
                        f"stresse (paye x {STRESS_FUNDING_COUT:g}, encaisse x "
                        f"{STRESS_FUNDING_REVENU:g})")
    return mentions, {"r_moyen": net, "funding_r_moyen": float(f.mean()),
                      "r_moyen_hors_funding": hors, "r_moyen_funding_stresse": stresse,
                      "stress_cout": STRESS_FUNDING_COUT, "stress_revenu": STRESS_FUNDING_REVENU}


# =========================================================================================
# Phase 2 — chance ou edge
# =========================================================================================

def intervalle_bootstrap(r: np.ndarray, graine: int = 0) -> tuple[bool | None, dict]:
    """C3 : borne basse de l'IC a 95 % de l'esperance > 0, sur les trois longueurs de bloc."""
    if len(r) < 3:
        return None, {"raison": f"{len(r)} trade(s)"}
    lignes = [{**bootstrap.intervalle(r, ell=float(ell),
                                      n_repetitions=N_REPETITIONS_BOOTSTRAP,
                                      alpha=1.0 - NIVEAU_IC, graine=graine),
               "ell_demande": ell} for ell in bootstrap.LONGUEURS_SENSIBILITE]
    passe = all(np.isfinite(x["ic_bas"]) and x["ic_bas"] > 0 for x in lignes)
    return bool(passe), {"niveau": NIVEAU_IC, "longueurs": lignes,
                         "ic_bas_min": float(min(x["ic_bas"] for x in lignes))}


def concentration(trades: pd.DataFrame) -> tuple[bool | None, dict]:
    """C4 : esperance > 0 sans le meilleur mois, et sans la meilleure paire (si plusieurs)."""
    if trades.empty or not {"ts_entree", "r"} <= set(trades.columns):
        return None, {"raison": "trades sans date d'entree ou sans R"}
    t = trades.dropna(subset=["r"])
    mois = pd.to_datetime(t["ts_entree"], utc=True).dt.strftime("%Y-%m")
    totaux = t.groupby(mois.to_numpy())["r"].sum()
    meilleur = str(totaux.idxmax())
    reste = t.loc[mois.to_numpy() != meilleur, "r"]
    r_sans_mois = float(reste.mean()) if len(reste) else float("nan")
    mois_ok = bool(np.isfinite(r_sans_mois) and r_sans_mois > 0)
    detail = {"meilleur_mois": meilleur, "r_total_meilleur_mois": float(totaux.max()),
              "r_moyen_sans_meilleur_mois": r_sans_mois}
    paires = robustesse.sans_une_paire(t)
    if paires.get("raison"):
        detail["paire"] = f"sans objet : {paires['raison']}"
        return mois_ok, detail
    detail.update({"meilleure_paire": paires["pire"],
                   "r_moyen_sans_meilleure_paire": paires["r_moyen_sans_pire"]})
    paire_ok = bool(np.isfinite(paires["r_moyen_sans_pire"]) and paires["r_moyen_sans_pire"] > 0)
    return mois_ok and paire_ok, detail


def stabilite(trades: pd.DataFrame) -> tuple[bool | None, dict]:
    """C6 : esperance > 0 sur la majorite STRICTE des annees, et des paires (si plusieurs)."""
    annees = robustesse.par_annee(trades)
    if not annees.get("n_annees"):
        return None, {"raison": "aucune annee mesurable"}
    annees_ok = annees["annees_positives"] > annees["n_annees"] / 2.0
    detail = {"annees_positives": annees["annees_positives"], "n_annees": annees["n_annees"],
              "annees": annees["annees"]}
    if "paire" not in trades.columns or trades["paire"].nunique() < 2:
        detail["paires"] = "sans objet : une seule paire"
        return bool(annees_ok), detail
    par_paire = trades.dropna(subset=["r"]).groupby("paire")["r"].mean()
    positives = int((par_paire > 0).sum())
    detail.update({"paires_positives": positives, "n_paires": int(len(par_paire)),
                   "r_moyen_par_paire": {str(k): float(v) for k, v in par_paire.items()}})
    return bool(annees_ok and positives > len(par_paire) / 2.0), detail


def plateau(voisins: list[dict]) -> tuple[bool | None, dict]:
    """C5 : au moins 70 % des voisins INFORMATIFS a +/-1 cran ont une esperance positive.

    Le denominateur est celui des voisins prevus, deux par cran preenregistre (relecture
    critique du 09/12/2026 : un voisin positif sur quatre prevus passait a 100 %), moins les
    voisins NON INFORMATIFS (Jonas 10/12/2026, V2-13) : un voisin sans effet, meme a cran
    double par le moteur, dit que le parametre est inerte — un plateau plat, signe de
    robustesse, pas un rate. Il est marque `non_informatif` et sort du compte. Un voisin sans
    trade ou impossible (hors domaine, parametre inconnu, cran non entier, rejeu casse)
    compte toujours du mauvais cote. Si tous les voisins sont non informatifs, aucun
    parametre n'agit : le plateau est plat partout, la porte est franchie et le detail le dit.
    """
    if not voisins:
        return None, {"raison": "aucun voisin prevu"}
    inertes = [v for v in voisins if v.get("non_informatif")]
    comptes = [v for v in voisins if not v.get("non_informatif")]
    mesures = [v for v in comptes if not v.get("raison")]
    ecartes = [v for v in comptes if v.get("raison")]
    detail = {"seuil": SEUIL_PLATEAU, "n_voisins": len(voisins), "n_comptes": len(comptes),
              "n_mesures": len(mesures), "voisins": mesures, "ecartes": ecartes,
              "non_informatifs": inertes}
    if not comptes:
        return True, {**detail, "part_positifs": float("nan"),
                      "plat": "tous les parametres sont inertes : plateau plat partout"}
    positifs = sum(1 for v in mesures
                   if v.get("r_moyen") is not None and np.isfinite(v["r_moyen"])
                   and v["r_moyen"] > 0)
    part = positifs / len(comptes)
    return bool(part >= SEUIL_PLATEAU), {**detail, "part_positifs": part}


# =========================================================================================
# Phase 3 — hors echantillon
# =========================================================================================

def puissance_hors_echantillon(r: np.ndarray, jours_echantillon: float,
                               jours_hors_echantillon: float | None,
                               n_requis: int) -> tuple[bool | None, dict]:
    """H1 (attendue) : la frequence de trades en echantillon, projetee sur la duree hors
    echantillon, donne-t-elle assez de trades effectifs ? Calculee SANS lire un seul prix du
    hors echantillon : seule sa duree entre dans le calcul."""
    if jours_hors_echantillon is None or not np.isfinite(jours_hors_echantillon) \
            or not np.isfinite(jours_echantillon) or jours_echantillon <= 0 or not len(r):
        return None, {"raison": "duree du hors echantillon inconnue"}
    attendu = len(r) / jours_echantillon * float(jours_hors_echantillon)
    ratio = descriptif.n_effectif(r) / len(r)
    effectif = attendu * ratio
    return bool(effectif >= n_requis), {
        "jours_echantillon": float(jours_echantillon),
        "jours_hors_echantillon": float(jours_hors_echantillon),
        "n_attendu": float(attendu), "n_effectif_attendu": float(effectif),
        "n_requis": int(n_requis)}


def hors_echantillon_juge(r_echantillon: np.ndarray,
                          r_hors: np.ndarray) -> tuple[bool | None, dict]:
    """H2 : esperance hors echantillon > 0 et >= 50 % de l'esperance en echantillon."""
    if not len(r_hors):
        return False, {"raison": "aucun trade hors echantillon", "n": 0}
    moyenne_is, moyenne_oos = float(r_echantillon.mean()), float(r_hors.mean())
    seuil = RATIO_HORS_ECHANTILLON * moyenne_is
    return bool(moyenne_oos > 0 and moyenne_oos >= seuil), {
        "r_moyen_echantillon": moyenne_is, "r_moyen_hors_echantillon": moyenne_oos,
        "seuil": seuil, "ratio": RATIO_HORS_ECHANTILLON, "n": int(len(r_hors))}


# =========================================================================================
# Phase 4 — alpha
# =========================================================================================

def alpha_contre(pnl: pd.Series, rendements: pd.Series | None,
                 actif: str = FACTEUR_MARCHE) -> tuple[bool | None, dict]:
    """A1 : P&L journalier = alpha + beta x rendement de `actif`, erreurs de Newey-West.

    `actif` : le BTC pour une strategie multi-paires, l'actif trade pour une strategie sur un
    seul actif (Jonas 10/12/2026). Franchie si la constante est > 0 et si la borne basse de son
    IC bilateral a 95 % l'est aussi. L'alpha est en R par jour (echelle du moteur) : seuls son
    signe et son t se lisent.
    """
    if rendements is None or rendements.empty or pnl.empty:
        return None, {"raison": f"rendements de {actif} indisponibles" if pnl.size
                      else "aucun P&L journalier", "reference": actif}
    ab = {**risque.alpha_beta(pnl, rendements), "reference": actif}
    if not np.isfinite(ab.get("alpha", float("nan"))) \
            or not np.isfinite(ab.get("es_alpha", float("nan"))):
        return None, {"raison": f"regression incalculable ({ab.get('n')} jours communs)",
                      **ab}
    t_critique = float(stats.t.ppf(0.5 + NIVEAU_IC_ALPHA / 2.0, ab["n"] - 2))
    ic_bas = ab["alpha"] - t_critique * ab["es_alpha"]
    return bool(ab["alpha"] > 0 and ic_bas > 0), {**ab, "niveau": NIVEAU_IC_ALPHA,
                                                  "t_critique": t_critique,
                                                  "ic_bas_alpha": float(ic_bas)}


def neutralite_btc(pnl: pd.Series, rendements_btc: pd.Series | None) -> tuple[bool | None, dict]:
    """A3 (neutre au marche) : |correlation| du P&L marque au marche avec le BTC <= seuil.

    L'esperance > 0 est deja exigee par les phases 1 a 3 ; ici on verifie que le marche n'y
    est pour rien. L'alpha et le beta sont affiches a cote (`risque.alpha_beta`), sans seuil.
    """
    if rendements_btc is None or rendements_btc.empty or pnl.empty:
        return None, {"raison": "rendements du BTC indisponibles" if pnl.size
                      else "aucun P&L journalier"}
    communs = pd.concat([pnl, rendements_btc], axis=1, join="inner").dropna()
    if len(communs) < 3 or communs.std().min() == 0:
        return None, {"raison": f"correlation incalculable ({len(communs)} jours communs)"}
    rho = float(communs.iloc[:, 0].corr(communs.iloc[:, 1]))
    return bool(abs(rho) <= SEUIL_CORRELATION_NEUTRE), {
        "correlation": rho, "seuil": SEUIL_CORRELATION_NEUTRE, "n": int(len(communs)),
        "alpha_beta": risque.alpha_beta(pnl, rendements_btc)}


def buy_and_hold(pnl: pd.Series, series: dict[str, pd.DataFrame],
                 execution: dict) -> tuple[bool | None, dict]:
    """A2 (long seul) : bat-elle le hold des memes paires, a volatilite egale ?

    A volatilite egale, l'ecart de rendement annuel vaut (Sharpe candidate - Sharpe hold) x vol
    du hold (`risque.a_volatilite_egale`) : la comparaison ne depend pas du 1 % risque par
    trade, ce qui rendait S8 injuste en rendement brut (dette AU2). Le Sharpe du hold ne voit
    pas ses couts de detention (comportement de `reference.hold`) : cela l'avantage, donc
    durcit la porte.
    """
    ref = reference.hold(series, float(execution.get("cout_aller_retour_pct") or 0.0),
                         spread=bool(execution.get("spread")),
                         funding=bool(execution.get("funding")),
                         spread_modele=execution.get("spread_modele")
                         or reference.espace_r.MODELE_SPREAD)
    courbe = ref.get("courbe") or {}
    if not courbe.get("ts") or pnl.empty:
        return None, {"raison": "hold ou P&L indisponible"}
    valeurs = pd.Series(courbe["valeur"], index=pd.to_datetime(courbe["ts"], utc=True))
    egale = risque.a_volatilite_egale(pnl, valeurs.pct_change().dropna())
    ecart = egale.get("ecart_annuel", float("nan"))
    if not np.isfinite(ecart):
        return None, {"raison": f"comparaison incalculable ({egale.get('n')} jours communs)"}
    return bool(ecart > 0), {**egale, "hold_rendement_total_pct": ref.get("rendement_total_pct"),
                             "hold_debut": ref.get("debut"), "hold_fin": ref.get("fin")}


# =========================================================================================
# L'orchestration
# =========================================================================================

def _tous_franchis(portes: dict, groupe: tuple[str, ...]) -> bool:
    return all(portes[p] is True for p in groupe if p in portes)


def evaluer(trades: pd.DataFrame, *, series_marche: dict[str, pd.DataFrame], n_essais: int,
            preenregistrement: dict, execution: dict, epreuve: dict | None = None,
            rendements_marche: Callable[[str], pd.Series | None] | None = None,
            voisins: Callable[[], list[dict]] | None = None,
            trades_lot: dict[str, pd.DataFrame] | None = None,
            hors_echantillon: Callable[[], dict] | None = None,
            jours_hors_echantillon: float | None = None, taille_lot: int | None = None,
            graine: int = 0) -> dict:
    """Passe une candidate a la batterie v2. Rend metriques, portes, mentions, reserves,
    detail, issue.

    `trades` : la sequence ENCHAINEE du moteur, en echantillon. `series_marche` : l'OHLCV que
    le run a lu (placebo, couverture du funding, P&L marque au marche, hold). `execution` : la
    politique de couts et d'execution du run (`frais_pct`, `slippage_pct`, `spread`,
    `funding`, `spread_modele`, `remplissage_tp`, `take_profit_r`, `cout_aller_retour_pct`,
    `perpetuels`, `paires_retirees_incluses`). `epreuve` : le rapport de causalite du moteur.
    Le type de strategie (`type_strategie`) est lu au preenregistrement.

    Les trois fonctions sont appelees au plus une fois, et seulement si leur phase est
    atteinte : `voisins()` (le plateau, des rejeux couteux), `hors_echantillon()` (le coffre :
    rend `{"trades": ...}` ou `{"raison": ...}` ; l'ouvrir le consomme), et
    `rendements_marche(actif)` (rendements journaliers de la reference de la phase 4).

    `taille_lot` : le nombre de candidates entre lesquelles l'experience choisit, compte par
    le moteur (lot mesure ensemble, tailles declarees, candidates deja journalisees). C7 est
    requise des 10, meme si cette candidate est mesuree seule : elle n'est alors pas
    executee, et l'issue ne depasse pas INDECIDABLE (relecture critique du 09/12/2026 : dix
    runs separes evitaient la PBO).
    """
    r = _r(trades)
    lot = max(len(trades_lot) if trades_lot else 1, int(taille_lot or 0))
    type_strategie = preenregistrement.get("type_strategie")
    paires = sorted(k for k, df in series_marche.items() if df is not None and not df.empty)
    portes: dict[str, bool | None] = dict.fromkeys(requises(lot, type_strategie))
    detail: dict = {"sans_objet": {}}
    mentions: list[str] = []
    reserves: list[str] = []
    if "C7_pbo" not in portes:
        detail["sans_objet"]["C7_pbo"] = (f"lot de {lot} candidate(s), la PBO ne juge qu'un "
                                          f"lot d'au moins {N_MIN_LOT_PBO}")
    for porte in ALPHA:
        if porte not in portes:
            detail["sans_objet"][porte] = (f"strategie de type {type_strategie} : sa reference "
                                           f"est {REFERENCE_DU_TYPE.get(type_strategie)}")
    pnl = pnl_journalier_marque(trades, series_marche)
    metriques = _metriques(trades, pnl)
    metriques["n_essais_cumules"] = int(n_essais or 0)
    resultat = {"batterie": VERSION, "metriques": metriques, "portes": portes,
                "detail": detail, "phase_atteinte": "justesse", "hors_echantillon_trades": None}

    def fin(motif: str | None = None) -> dict:
        if motif:
            reserves.append(motif)
        resultat["mentions"] = tuple(mentions)
        resultat["reserves"] = tuple(reserves)
        resultat["issue"] = issue(portes)
        return resultat

    # --- mentions : elles accompagnent le verdict quel qu'il soit, sans le changer ----------
    survie = bool(execution.get("paires_retirees_incluses"))
    if survie:
        detail[SURVIE] = {"statut": "verifie"}
    elif len(paires) >= 2:
        detail[SURVIE] = {"statut": "non verifie"}
        mentions.append("BIAIS DE SURVIE NON VERIFIE : aucune paire retiree de la cote dans les "
                        f"donnees, sur une strategie a {len(paires)} paires")
    else:
        detail[SURVIE] = {"statut": "sans objet : une seule paire"}
    funding_mentions, detail["funding"] = dependance_au_funding(trades)
    mentions += funding_mentions
    metriques["r_moyen_hors_funding"] = detail["funding"].get("r_moyen_hors_funding",
                                                              float("nan"))
    metriques["r_moyen_funding_stresse"] = detail["funding"].get("r_moyen_funding_stresse",
                                                                 float("nan"))

    # --- phase 0 : justesse -----------------------------------------------------------------
    portes["J1_couts_inclus"], detail["J1_couts_inclus"] = couts_inclus(execution, series_marche)
    portes["J2_causalite"] = None if epreuve is None else bool(epreuve.get("ok"))
    detail["J2_causalite"] = ({"raison": "aucune epreuve de causalite fournie"} if epreuve is None
                              else {"ok": epreuve.get("ok"), "refus": epreuve.get("refus")})
    remplissage = execution.get("remplissage_tp")
    portes["J4_ordres_limites"] = remplissage == REMPLISSAGE_EXIGE
    detail["J4_ordres_limites"] = {"remplissage_tp": remplissage, "exige": REMPLISSAGE_EXIGE}
    portes["J5_journal_des_essais"] = bool(preenregistrement.get("id")) and int(n_essais or 0) >= 1
    detail["J5_journal_des_essais"] = {"experience": preenregistrement.get("id"),
                                       "n_essais": int(n_essais or 0)}
    portes["J7_type_strategie"], detail["J7_type_strategie"] = type_conforme(
        type_strategie, trades, paires)
    portes["J6_puissance"], detail["J6_puissance"] = puissance_realisee(
        r, preenregistrement, execution.get("take_profit_r"))
    for nom in ("J1_couts_inclus", "J4_ordres_limites", "J5_journal_des_essais",
                "J7_type_strategie"):
        if portes[nom] is False:
            reserves.append(f"{nom} echoue : {detail[nom]}")
    if any(portes[p] is not True for p in JUSTESSE + PUISSANCE):
        return fin("arret apres la phase 0 (justesse) : une porte n'est pas franchie")

    # --- phase 1 : filtres rapides ----------------------------------------------------------
    resultat["phase_atteinte"] = "filtres"
    portes["F1_couts_x2"], detail["F1_couts_x2"] = couts_x2(trades)
    portes["F2_sharpe_annuel"], detail["F2_sharpe_annuel"] = sharpe_annuel(pnl)
    metriques["r_moyen_couts_x2"] = detail["F1_couts_x2"].get("r_moyen_couts_x2", float("nan"))
    if not _tous_franchis(portes, FILTRES):
        return fin("arret apres la phase 1 (filtres rapides)")

    # --- phase 2 : chance ou edge (du moins cher au plus cher) -------------------------------
    resultat["phase_atteinte"] = "chance"
    portes["C4_concentration"], detail["C4_concentration"] = concentration(trades)
    portes["C6_stabilite"], detail["C6_stabilite"] = stabilite(trades)
    portes["C3_intervalle_bootstrap"], detail["C3_intervalle_bootstrap"] = \
        intervalle_bootstrap(r, graine)
    dsr = multitest.sharpe_degonfle(r, int(n_essais or 0))
    portes["C2_sharpe_degonfle"] = bool(np.isfinite(dsr["dsr"]) and dsr["dsr"] >= SEUIL_DSR)
    detail["C2_sharpe_degonfle"] = {**dsr, "seuil": SEUIL_DSR}
    plc = placebo.tirer(trades, series_marche, spread=bool(execution.get("spread")),
                        funding=bool(execution.get("funding")),
                        spread_modele=execution.get("spread_modele")
                        or reference.espace_r.MODELE_SPREAD,
                        funding_manquant_pire=bool(execution.get("funding_manquant_pire")),
                        graine=graine)
    saut = placebo.saut_de_volatilite(series_marche)
    # Saut inconnu (None) : seuil resserre — l'inconnu ne relache rien.
    seuil_placebo = SEUIL_P_PLACEBO if saut["saut"] is False else SEUIL_P_PLACEBO_SAUT
    portes["C1_placebo"] = (None if plc.get("raison")
                            else bool(plc["p_value"] <= seuil_placebo))
    detail["C1_placebo"] = {**plc, "seuil": seuil_placebo, "saut_de_volatilite": saut}
    metriques["part_tete_reelle"] = plc.get("part_tete_reelle", float("nan"))
    metriques["part_tete_placebo_mediane"] = plc.get("part_tete_placebo_mediane", float("nan"))
    if "C7_pbo" in portes:
        if not trades_lot or len(trades_lot) < 2:
            detail["C7_pbo"] = {"raison": f"le choix porte sur {lot} candidates, mais aucun lot "
                                          "n'a ete mesure ensemble : la PBO se calcule dans un "
                                          "criblage (`pipeline.cribler`)"}
        else:
            res = pbo.calculer(pbo.rendements_lot(trades_lot), SEUIL_PBO)
            portes["C7_pbo"], detail["C7_pbo"] = res["passe"], res
    deja = tuple(p for p in CHANCE if p != "C5_plateau")
    if not _tous_franchis(portes, deja):
        detail["C5_plateau"] = {"raison": "non execute : une autre porte de la phase 2 a deja "
                                          "echoue ou manque (rejeux couteux epargnes)"}
        return fin("arret dans la phase 2 (chance ou edge)")
    if voisins is None:
        detail["C5_plateau"] = {"raison": "aucun rejeu des voisins fourni"}
    else:
        portes["C5_plateau"], detail["C5_plateau"] = plateau(voisins())
    if not _tous_franchis(portes, CHANCE):
        return fin("arret dans la phase 2 (chance ou edge)")

    # --- phase 3 : le coffre (ouvert une fois, et seulement maintenant) ---------------------
    resultat["phase_atteinte"] = "hors_echantillon"
    requis = int(detail["J6_puissance"]["n_requis"])
    portes["H1_puissance_hors_echantillon"], detail["H1_puissance_hors_echantillon"] = \
        puissance_hors_echantillon(r, _jours(series_marche), jours_hors_echantillon, requis)
    if portes["H1_puissance_hors_echantillon"] is not True:
        return fin("coffre NON ouvert : sa puissance attendue est insuffisante ou inconnue")
    if hors_echantillon is None:
        detail["H2_hors_echantillon"] = {"raison": "aucun acces au coffre fourni"}
        return fin("coffre non ouvert : aucun acces fourni")
    ouvert = hors_echantillon() or {}
    if ouvert.get("raison"):
        detail["H2_hors_echantillon"] = {"raison": ouvert["raison"]}
        return fin(f"coffre non juge : {ouvert['raison']}")
    trades_oos = ouvert.get("trades")
    trades_oos = trades_oos if trades_oos is not None else pd.DataFrame()
    resultat["hors_echantillon_trades"] = trades_oos
    r_oos = _r(trades_oos)
    effectif_oos = descriptif.n_effectif(r_oos) if len(r_oos) else 0.0
    detail["H1_puissance_hors_echantillon"].update(
        {"n_realise": int(len(r_oos)), "n_effectif_realise": float(effectif_oos)})
    if effectif_oos < requis:
        portes["H1_puissance_hors_echantillon"] = False
        return fin(f"coffre ouvert mais sous-puissant : {effectif_oos:.0f} trades effectifs "
                   f"pour {requis} requis")
    portes["H2_hors_echantillon"], detail["H2_hors_echantillon"] = hors_echantillon_juge(r, r_oos)
    detail["H2_hors_echantillon"].update({k: ouvert[k] for k in ("run_id", "debut", "fin")
                                          if k in ouvert})
    if portes["H2_hors_echantillon"] is not True:
        return fin("arret apres la phase 3 (coffre)")

    # --- phase 4 : la reference du type (invariant n° 6) ------------------------------------
    resultat["phase_atteinte"] = "alpha"
    porte = REFERENCE_DU_TYPE[type_strategie]       # J7 franchie : le type est connu

    def rendements(actif: str) -> pd.Series | None:
        return rendements_marche(actif) if rendements_marche is not None else None

    if porte == "A2_buy_and_hold":
        portes[porte], detail[porte] = buy_and_hold(pnl, series_marche, execution)
    elif porte == "A1_alpha_actif":
        portes[porte], detail[porte] = alpha_contre(pnl, rendements(paires[0]), paires[0])
    elif porte == "A1_alpha_btc":
        portes[porte], detail[porte] = alpha_contre(pnl, rendements(FACTEUR_MARCHE))
    else:
        portes[porte], detail[porte] = neutralite_btc(pnl, rendements(FACTEUR_MARCHE))
    return fin()
