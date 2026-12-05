"""Simulateur evenementiel a la minute : signaux -> trades cascade et sweep, frais compris.

Conventions (toutes ecrites avant la mesure) :
- decision a la cloture de la minute i ; un ordre « au marche » decide en i s'execute a
  l'OUVERTURE de i+1 (dernier prix), slippage contre nous ;
- entree A (avant le niveau) : limite au dernier prix de cloture du signal, valable 5 min,
  remplie seulement si le prix la TRAVERSE strictement (maker, sans slippage) ;
- entree B (a la cassure) : au marche des le premier contact du MARK avec le niveau (taker,
  slippage pessimiste de cascade) ; entree C (pendant la cascade) : au marche des la
  confirmation (taker, slippage pessimiste) ;
- stop pose des l'entree a STOP_SIGMAS x sigma_1m x sqrt(30) ; il est surveille sur le dernier
  prix a partir de la minute qui suit le remplissage ; stop et sortie dans la meme minute : le
  stop d'abord (pessimiste) ;
- cascade non confirmee dans les 30 min apres le contact (ou pas de contact dans les 30 min
  apres le signal) : sortie au marche ; confirmee : sortie quand l'OI se stabilise (definition
  1 ou 2), au plus tard 120 min apres l'entree ;
- sweep : contact sans cascade dans les 30 min ET mark revenu du bon cote du niveau -> trade
  inverse au marche, objectif = 0,5 x amplitude des 3 dernieres heures (limite, maker), stop
  comme ci-dessus, sortie au marche au bout de 30 min ;
- un seul signal par cote toutes les 30 min ; aucune limite de positions simultanees (Jonas) ;
  pause de 24 h apres 5 pertes d'affilee (pertes connues a leur heure de sortie) ;
- risque 2 % du capital INITIAL par trade (taille = 2 % / distance du stop) ; funding paye si
  la position traverse 00, 08 ou 16 h UTC.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from beta.cascade_liquidation import parametres as P
from beta.cascade_liquidation.probabilites import COTES, confirmation


@dataclass(frozen=True)
class Config:
    entree: str              # "A" (avant le niveau), "B" (a la cassure), "C" (pendant la cascade)
    horizon: int             # 5 ou 15 minutes (horizon de P(toucher))
    stabilisation: int       # definition 1 ou 2

    @property
    def nom(self) -> str:
        return f"cascade_v1_entree_{self.entree}_h{self.horizon}_stab{self.stabilisation}"

    @property
    def titre(self) -> str:
        entree = {"A": "avant niveau", "B": "a la cassure", "C": "pendant la cascade"}[self.entree]
        return (f"Test entree {entree} - horizon {self.horizon} minutes - "
                f"sortie stabilisation OI definition {self.stabilisation}")


class Marche:
    """Les colonnes du simulateur en tableaux numpy (une seule conversion)."""

    def __init__(self, df: pd.DataFrame):
        self.date = df["date"].dt.tz_convert(None).to_numpy()      # datetime64 UTC naif
        for col in ("o", "h", "b", "c", "mark_b", "mark_h", "mark_c", "oi", "sigma_1m",
                    "funding_rate"):
            setattr(self, col, df[col].to_numpy(dtype=float))
        self.oi_pas = df["oi_pas"].fillna(-1).to_numpy(dtype=np.int64)
        pas = df.dropna(subset=["oi_pas"]).drop_duplicates("oi_pas")
        self.oi_par_pas = pd.Series(pas["oi"].to_numpy(), index=pas["oi_pas"].astype(int))
        heures = df["date"].dt.hour.to_numpy()
        minutes = df["date"].dt.minute.to_numpy()
        self.reglement = np.isin(heures, P.HEURES_FUNDING) & (minutes == 0)
        self.n = len(df)


def _ts(m: "Marche", i: int) -> pd.Timestamp:
    return pd.Timestamp(m.date[i]).tz_localize("UTC")


def _stabilisee(m: Marche, k: int, jconf: int, definition: int) -> bool:
    """L'OI CONNU en k est-il stable au sens de la definition, avec un pas publie apres la
    confirmation ?"""
    regle = P.STABILISATIONS[definition]
    pas_k, pas_c = m.oi_pas[k], m.oi_pas[jconf]
    if pas_k <= pas_c or pas_k - regle["pas"] not in m.oi_par_pas.index:
        return False
    var = m.oi_par_pas[pas_k] / m.oi_par_pas[pas_k - regle["pas"]] - 1.0
    return abs(var) < regle["seuil"]


def _trade(m: Marche, *, sens: int, i_entree: int, prix_entree: float, frais_entree: float,
           i_sortie: int, prix_sortie: float, frais_sortie: float, stop_frac: float,
           raison: str, extra: dict) -> dict:
    risque_prix = prix_entree * stop_frac
    r_brut = sens * (prix_sortie - prix_entree) / risque_prix
    traverse = m.reglement[i_entree + 1:i_sortie + 1]
    funding = 0.0
    if traverse.any():
        taux = m.funding_rate[i_entree + 1:i_sortie + 1][traverse]
        funding = float(np.nansum(sens * taux))           # > 0 : on paie
    cout_r = (frais_entree + frais_sortie + funding) / stop_frac
    notionnel = P.CAPITAL * P.RISQUE_PAR_TRADE_PCT / 100.0 / stop_frac
    return {"paire": "BTC", "ts_entree": _ts(m, i_entree),
            "ts_sortie": _ts(m, i_sortie), "sens": sens,
            "prix_entree": prix_entree, "prix_sortie": prix_sortie,
            "stop": prix_entree * (1 - sens * stop_frac), "risque": risque_prix,
            "r_brut": r_brut, "cout_r": cout_r, "funding_r": funding / stop_frac,
            "r": r_brut - cout_r,
            "rendement_pct": (sens * (prix_sortie / prix_entree - 1.0)
                              - frais_entree - frais_sortie - funding) * 100.0,
            "raison_sortie": raison, "notionnel": notionnel,
            "duree_min": int(i_sortie - i_entree), "_i_sortie": int(i_sortie), **extra}


def _cascade(m: Marche, cfg: Config, i0: int, cote: str, niveau: float, stop_frac: float,
             tau: int, jconf: int, sortie: str) -> dict | None:
    """Le trade cascade d'un signal (None si l'entree ne s'execute pas)."""
    sens = COTES[cote]
    if cfg.entree == "A":
        lim = m.c[i0]
        fin = min(i0 + P.VALIDITE_LIMITE_MIN, m.n - 2)
        rempli = -1
        for f in range(i0 + 1, fin + 1):
            if (sens < 0 and m.h[f] > lim) or (sens > 0 and m.b[f] < lim):
                rempli = f
                break
        if rempli < 0:
            return None
        i_e, prix_e, frais_e, debut = rempli, lim, P.MAKER, rempli + 1
    elif cfg.entree == "B":
        if tau < 0 or tau + 1 >= m.n:
            return None
        i_e, debut = tau + 1, tau + 1
        prix_e, frais_e = m.o[i_e] * (1 + sens * P.SLIPPAGE_CASCADE), P.TAKER
    else:
        if jconf < 0 or jconf + 1 >= m.n:
            return None
        i_e, debut = jconf + 1, jconf + 1
        prix_e, frais_e = m.o[i_e] * (1 + sens * P.SLIPPAGE_CASCADE), P.TAKER
    if not np.isfinite(prix_e):
        return None
    stop = prix_e * (1 - sens * stop_frac)
    refus = (tau + P.FENETRE_MIN) if tau >= 0 else (i0 + P.FENETRE_MIN)
    limite = i_e + P.DUREE_MAX_CASCADE_MIN
    extra = {"type": "cascade", "cote": cote, "niveau": niveau,
             "ts_signal": _ts(m, i0), "entree": cfg.entree,
             "cascade_confirmee": jconf >= 0}
    for k in range(debut, min(limite, m.n - 2) + 1):
        if (sens < 0 and m.h[k] >= stop) or (sens > 0 and m.b[k] <= stop):
            return _trade(m, sens=sens, i_entree=i_e, prix_entree=prix_e, frais_entree=frais_e,
                          i_sortie=k, prix_sortie=stop * (1 - sens * P.SLIPPAGE),
                          frais_sortie=P.TAKER, stop_frac=stop_frac, raison="stop", extra=extra)
        motif = None
        if jconf < 0 or k < jconf:
            if k >= refus:
                motif = "cascade_refusee"
        elif sortie == "stabilisation" and _stabilisee(m, k, jconf, cfg.stabilisation):
            motif = f"stabilisation_oi_{cfg.stabilisation}"
        elif sortie == "temps" and k >= jconf + P.SORTIE_TEMPS_MIN:
            motif = "sortie_temps"
        if motif is None and k >= limite:
            motif = "duree_max"
        if motif:
            prix_s = m.o[k + 1] * (1 - sens * P.SLIPPAGE)
            if not np.isfinite(prix_s):
                prix_s = m.c[k] * (1 - sens * P.SLIPPAGE)
            return _trade(m, sens=sens, i_entree=i_e, prix_entree=prix_e, frais_entree=frais_e,
                          i_sortie=k + 1, prix_sortie=prix_s, frais_sortie=P.TAKER,
                          stop_frac=stop_frac, raison=motif, extra=extra)
    return None                                   # fin des donnees : trade non clos, ecarte


def _sweep(m: Marche, i0: int, cote: str, niveau: float, tau: int) -> dict | None:
    s = tau + P.FENETRE_MIN
    if s + 1 >= m.n - 2 or s - P.AMPLITUDE_SWEEP_MIN < 0:
        return None
    if (cote == "bas" and not m.mark_c[s] > niveau) or (cote == "haut" and not m.mark_c[s] < niveau):
        return None                               # le prix n'est pas revenu : pas de rejet
    sens = -COTES[cote]
    sigma = m.sigma_1m[s]
    stop_frac = P.STOP_SIGMAS * sigma * np.sqrt(P.FENETRE_MIN)
    prix_e = m.o[s + 1] * (1 + sens * P.SLIPPAGE)
    fen = slice(s - P.AMPLITUDE_SWEEP_MIN + 1, s + 1)
    amplitude = np.nanmax(m.h[fen]) - np.nanmin(m.b[fen])
    if not (np.isfinite(prix_e) and np.isfinite(stop_frac) and stop_frac > 0 and amplitude > 0):
        return None
    cible = prix_e + sens * P.FRACTION_SWEEP * amplitude
    stop = prix_e * (1 - sens * stop_frac)
    extra = {"type": "sweep", "cote": cote, "niveau": niveau,
             "ts_signal": _ts(m, i0), "entree": "sweep",
             "cascade_confirmee": False}
    fin = min(s + 1 + P.FENETRE_MIN, m.n - 2)
    for k in range(s + 1, fin + 1):
        if (sens > 0 and m.b[k] <= stop) or (sens < 0 and m.h[k] >= stop):
            return _trade(m, sens=sens, i_entree=s + 1, prix_entree=prix_e, frais_entree=P.TAKER,
                          i_sortie=k, prix_sortie=stop * (1 - sens * P.SLIPPAGE),
                          frais_sortie=P.TAKER, stop_frac=stop_frac, raison="stop", extra=extra)
        if (sens > 0 and m.h[k] > cible) or (sens < 0 and m.b[k] < cible):
            return _trade(m, sens=sens, i_entree=s + 1, prix_entree=prix_e, frais_entree=P.TAKER,
                          i_sortie=k, prix_sortie=cible, frais_sortie=P.MAKER,
                          stop_frac=stop_frac, raison="objectif_sweep", extra=extra)
        if k == fin:
            prix_s = m.o[k + 1] * (1 - sens * P.SLIPPAGE)
            return _trade(m, sens=sens, i_entree=s + 1, prix_entree=prix_e, frais_entree=P.TAKER,
                          i_sortie=k + 1, prix_sortie=prix_s, frais_sortie=P.TAKER,
                          stop_frac=stop_frac, raison="sweep_temps", extra=extra)
    return None


def signaux(proba: dict[str, dict[str, np.ndarray]], esperance: dict | None
            ) -> list[tuple[int, str, float, float]]:
    """(minute, cote, p_toucher, p_casser) des signaux. Option 2 de Jonas (05/12/2026) :
    P(toucher) >= seuil ; P(casser | toucher) ne passe que par l'esperance
    p_casser x gain moyen - (1 - p_casser) x perte moyenne > 0, si elle est connue.
    Un seul signal par cote toutes les 30 min."""
    sortie = []
    for cote, pr in proba.items():
        pt, pc = pr["toucher"], pr["casser"]
        ok = np.isfinite(pt) & np.isfinite(pc) & (pt >= P.SEUIL_PROBABILITE)
        if esperance is not None:
            ok &= (pc * esperance["gain_moyen"] - (1 - pc) * esperance["perte_moyenne"]) > 0
        dernier = -10**9
        for i in np.nonzero(ok)[0]:
            if i - dernier >= P.FENETRE_MIN:
                sortie.append((int(i), cote, float(pt[i]), float(pc[i])))
                dernier = i
    return sorted(sortie)


def simuler(df: pd.DataFrame, cfg: Config, proba: dict[str, dict[str, np.ndarray]],
            esperance: dict | None = None, sortie: str = "stabilisation") -> pd.DataFrame:
    """Tous les trades d'une configuration sur la grille `df` (avec niveaux et sigma_1m)."""
    m = Marche(df)
    niveaux = {c: df[f"niveau_{c}"].to_numpy(dtype=float) for c in COTES}
    trades: list[dict] = []
    pause_jusqu_a = -1
    for i0, cote, p_t, p_c in signaux(proba, esperance):
        if i0 < pause_jusqu_a or i0 + 2 >= m.n:
            continue
        # pertes d'affilee connues a i0 (dans l'ordre des sorties)
        clos = sorted((t for t in trades if t["_i_sortie"] <= i0), key=lambda t: t["_i_sortie"])
        serie, debut_serie = 0, None
        for t in clos:
            if t.get("_pause_consommee"):
                serie = 0
                continue
            serie = serie + 1 if t["r"] <= 0 else 0
            if serie >= P.PAUSE_PERTES:
                debut_serie = t["_i_sortie"]
                t["_pause_consommee"] = True
                serie = 0
        if debut_serie is not None:
            pause_jusqu_a = debut_serie + P.PAUSE_HEURES * 60
            if i0 < pause_jusqu_a:
                continue
        niveau = niveaux[cote][i0]
        stop_frac = P.STOP_SIGMAS * m.sigma_1m[i0] * np.sqrt(P.FENETRE_MIN)
        if not (np.isfinite(niveau) and np.isfinite(stop_frac) and stop_frac > 0):
            continue
        fin = min(i0 + P.FENETRE_MIN, m.n - 1)
        if cote == "bas":
            touche = np.nonzero(m.mark_b[i0 + 1:fin + 1] <= niveau)[0]
        else:
            touche = np.nonzero(m.mark_h[i0 + 1:fin + 1] >= niveau)[0]
        tau = i0 + 1 + int(touche[0]) if touche.size else -1
        jconf = confirmation(m.mark_b, m.mark_h, m.oi, tau, cote, niveau) if tau >= 0 else -1
        t = _cascade(m, cfg, i0, cote, niveau, stop_frac, tau, jconf, sortie)
        if t is not None:
            t["p_toucher"], t["p_casser"] = p_t, p_c
            trades.append(t)
        if tau >= 0 and jconf < 0:
            s = _sweep(m, i0, cote, niveau, tau)
            if s is not None:
                s["p_toucher"], s["p_casser"] = p_t, p_c
                trades.append(s)
    if not trades:
        return pd.DataFrame()
    out = pd.DataFrame(trades).drop(columns=["_i_sortie", "_pause_consommee"], errors="ignore")
    return out.sort_values("ts_entree").reset_index(drop=True)


def exposition_max(trades: pd.DataFrame) -> dict:
    """Exposition totale maximale (somme des notionnels ouverts en meme temps / capital)."""
    if trades.empty:
        return {"exposition_max_x_capital": 0.0, "positions_simultanees_max": 0}
    ev = pd.concat([pd.DataFrame({"t": trades["ts_entree"], "d": trades["notionnel"], "n": 1}),
                    pd.DataFrame({"t": trades["ts_sortie"], "d": -trades["notionnel"], "n": -1})])
    ev = ev.sort_values(["t", "n"])                 # sorties avant entrees a la meme minute
    return {"exposition_max_x_capital": float(ev["d"].cumsum().max() / P.CAPITAL),
            "positions_simultanees_max": int(ev["n"].cumsum().max())}


def esperance_depuis(trades: pd.DataFrame) -> dict | None:
    """Gain moyen et perte moyenne (en R) des trades CASCADE, pour le filtre d'esperance."""
    if trades.empty:
        return None
    c = trades[trades["type"] == "cascade"]["r"]
    if len(c) < P.N_MIN_ESPERANCE or (c > 0).sum() == 0 or (c <= 0).sum() == 0:
        return None
    return {"gain_moyen": float(c[c > 0].mean()), "perte_moyenne": float(-c[c <= 0].mean()),
            "n": int(len(c))}
