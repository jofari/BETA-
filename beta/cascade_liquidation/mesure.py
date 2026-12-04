"""Branchement des 12 essais de la cascade sur la batterie de BETA, comme les autres tests.

Le simulateur de la cascade (`simulation.py`) produit ses trades lui-meme : minute par minute,
avec niveaux, OI et carnet, ce que `pipeline.trades_du_run` (triple barriere sur un OHLCV) ne
sait pas faire. Tout le reste est celui du moteur, sans copie de regle :
- un `Run` par essai (son constructeur appelle `experiences.exiger`) ;
- N fige pour le lot = compteur trading + 12, avant le premier passage ;
- `batterie.evaluer` en deux passages (S1 sur la famille de 12, S7, S9, S10 sur le lot) ;
- `batterie.issue`, `Verdict`, et `pipeline._ecrire` (RUNS.jsonl, EXPERIMENTS.jsonl,
  data/runs/<run>/).

Differences declarees au preenregistrement :
- AUCUNE elimination des chevauchements (`espace_r.enchainer` n'est pas appele) : la mission
  dit « aucune limite de positions ». La courbe somme les R de positions simultanees et le
  rapport affiche l'exposition maximale ;
- S5 (marches synthetiques) non executable : la cascade lit l'OI, le carnet et le mark
  ensemble, aucun generateur de BETA ne les simule conjointement. Issue plafonnee a
  INDECIDABLE.
"""

from __future__ import annotations

import hashlib
import logging
import pathlib

import pandas as pd

from beta.cascade_liquidation import parametres as P
from beta.cascade_liquidation.simulation import Config
from beta.moteur import espace_r, pipeline
from beta.moteur.contrats import Candidate, Run, Verdict
from beta.protocole import experiences
from beta.stats import batterie, multitest

log = logging.getLogger(__name__)

ID_EXPERIENCE = "CASCADE_LIQUIDATION_V1"
DOSSIER_CODE = pathlib.Path(__file__).resolve().parent
FRAIS_PCT = (P.TAKER * 2) * 100          # aller-retour taker, pour la reference S8
SLIPPAGE_PCT = (P.SLIPPAGE * 2) * 100


def empreinte_code() -> str:
    """SHA-256 des fichiers du module : le script de mesure refuse un code different."""
    h = hashlib.sha256()
    for f in sorted(DOSSIER_CODE.glob("*.py")):
        h.update(f.name.encode())
        h.update(f.read_bytes())
    return h.hexdigest()[:16]


def _hors_moteur(df: pd.DataFrame) -> pd.DataFrame:
    """Les trades de la cascade viennent de `simulation.simuler`, jamais d'ici."""
    raise RuntimeError("cascade de liquidation : signaux produits par simulation.simuler")


def candidate(cfg: Config) -> Candidate:
    return Candidate(nom=cfg.nom, hypothese=ID_EXPERIENCE, signaux=_hors_moteur,
                     parametres={"entree": cfg.entree, "horizon_min": cfg.horizon,
                                 "stabilisation": cfg.stabilisation,
                                 "code": empreinte_code()},
                     description=cfg.titre, titre=cfg.titre)


def run(cfg: Config) -> Run:
    return Run(candidate=candidate(cfg), paires=("BTC",), timeframe="1m",
               id_experience=ID_EXPERIENCE, debut=P.MESURE_DEBUT, fin=P.MESURE_FIN,
               stop_atr=P.STOP_SIGMAS, horizon_bougies=P.DUREE_MAX_CASCADE_MIN,
               frais_pct=FRAIS_PCT, slippage_pct=SLIPPAGE_PCT, spread=False, funding=True)


def _passage(r: Run, trades: pd.DataFrame, series: dict, n_lot: int, **lot) -> tuple[Verdict, dict]:
    courbe = espace_r.equity(trades, P.CAPITAL, P.RISQUE_PAR_TRADE_PCT)
    res = batterie.evaluer(trades, equity=courbe, series_marche=series, n_essais=n_lot,
                           cout_aller_retour_pct=r.cout_aller_retour_pct, spread=False,
                           funding=True, resultats_synthetiques=[], nom=r.candidate.nom,
                           graine=r.graine, **lot)
    reserves = list(res["reserves"])
    reserves.append("S5 non executable : aucun generateur de BETA ne simule ensemble prix, "
                    "mark, OI et carnet — declare au preenregistrement")
    reserves.append(f"{len(trades)} trades, AUCUNE elimination des chevauchements (mission : "
                    "aucune limite de positions)")
    verdict = Verdict(run=r, issue=batterie.issue(res["portes"], len(trades)),
                      metriques=res["metriques"], portes=res["portes"],
                      reserves=tuple(reserves), n_essais_cumules=n_lot)
    art = {"trades": trades, "sequence": trades, "equity": courbe, "detail": res["detail"],
           "series": list(series), "epreuve": None}
    return verdict, art


def cribler(trades_par_config: dict[str, pd.DataFrame], configs: list[Config],
            enregistrer: bool = True) -> dict[str, Verdict]:
    """Les 12 essais en deux passages, exactement comme `pipeline.cribler`."""
    n_lot = experiences.compteur(famille="trading") + len(configs)
    log.info("criblage de %d essais a N = %d (fige)", len(configs), n_lot)
    series = pipeline.charger_series(("BTC",), "1h", P.MESURE_DEBUT, P.MESURE_FIN)
    vide = pd.DataFrame(columns=["paire", "ts_entree", "ts_sortie", "r", "sens"])
    premiers = {}
    for cfg in configs:
        t = trades_par_config.get(cfg.nom)
        t = vide if t is None or t.empty else t
        premiers[cfg.nom] = _passage(run(cfg), t, series, n_lot)
    famille = pipeline._famille_du_lot(premiers)
    trades_lot = {n: a["sequence"] for n, (_, a) in premiers.items()}
    univers = multitest.univers_journalier(trades_lot)
    equities = {n: a["equity"] for n, (_, a) in premiers.items()}
    verdicts = {}
    for nom, (v, a) in premiers.items():
        final, art = _passage(v.run, a["sequence"], series, n_lot, famille=famille,
                              trades_lot=trades_lot, univers_candidates=univers,
                              equities_voisines={k: e for k, e in equities.items() if k != nom})
        if enregistrer:
            pipeline._ecrire(final, art)
        verdicts[nom] = final
    return verdicts


def verdict_experience(issues: list[str]) -> str:
    """La regle du preenregistrement, telle quelle (meme regle que R13/R14)."""
    if "confirmee" in issues:
        return "confirmee"
    if "indecidable" in issues:
        return "indecidable"
    return "infirmee"
