"""Diagnostic v2 : chaque candidate de `beta/candidates/` passee dans la batterie v2, COFFRE FERME.

Jonas, 10/12/2026 : « fais passer toutes les strategies par la v2 », en diagnostic (choix de
Jonas parmi deux options) : phases 0 a 2 seulement, journalise au registre sans avancer le
compteur (`diagnostic=True`), et le coffre (2025+) JAMAIS ouvert — la batterie recoit
`hors_echantillon=None`, donc une candidate qui franchit tout s'arrete a « aucun acces au
coffre fourni » (INDECIDABLE). Le diagnostic dit qui merite un vrai preenregistrement v2, il
ne valide rien.

Regles fixees AVANT de lancer (dans le preenregistrement) :
- les reglages de mesure de chaque candidate sont ceux de sa mesure d'origine quand ils sont
  connus (`REGLAGES`) ; sinon ceux du moteur par defaut (6 paires, 4h, cible 2 R, 96 bougies),
  et le rapport le dit ;
- en train seulement, cible remplie si traversee, funding manquant au pire observe ;
- edge vise uniforme de EDGE_VISE_R par trade ; graine 0 ;
- crans du plateau : cible +/- 0,5 R, horizon +/- un quart de l'horizon ;
- type de strategie lu sur les trades (long seul / un actif / plusieurs paires) ;
- N du Sharpe degonfle = le compteur de la famille de l'experience d'origine.

    python scripts/diagnostic_v2.py [--candidates nom1,nom2]

Sortie : `rapports/DIAGNOSTIC_V2_2026-12-10/RAPPORT.md` et `RESUME_DISCORD.md`, ecrits par le
programme. Rien n'est ecrit dans RUNS.jsonl : un diagnostic n'est pas une mesure jugee.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402

from beta import config  # noqa: E402
from beta.lake.univers import PAIRES  # noqa: E402
from beta.moteur import espace_r, pipeline, registre  # noqa: E402
from beta.moteur.contrats import TRAVERSE, Run  # noqa: E402
from beta.protocole import experiences  # noqa: E402
from beta.stats import batterie_v2  # noqa: E402

log = logging.getLogger("diagnostic_v2")

ID_DIAGNOSTIC = "DIAG_V2_2026-12-10"
SORTIE = config.RACINE / "rapports" / ID_DIAGNOSTIC
EDGE_VISE_R = 0.25
GRAINE = 0
CRAN_CIBLE_R = 0.5
FRACTION_CRAN_HORIZON = 0.25

NOMS_PAIRES = tuple(p.base for p in PAIRES)
DEFAUT = {"paires": NOMS_PAIRES, "timeframe": "4h", "take_profit_r": 2.0,
          "horizon_bougies": 96, "debut": None, "origine": "defaut du moteur"}
_R8 = {"paires": NOMS_PAIRES, "timeframe": "5m", "take_profit_r": 3.0,
       "horizon_bougies": 72, "debut": None, "origine": "run R8 d'origine"}
_R13 = {"paires": ("XAU_SPOT",), "timeframe": "5m", "take_profit_r": 3.0,
        "horizon_bougies": 72, "debut": "2023-06-21", "origine": "scripts/mesurer_r13_r14.py"}
_R14 = {"paires": ("NDX",), "timeframe": "1h", "take_profit_r": 3.0, "horizon_bougies": 6,
        "debut": "2023-11-22", "origine": "scripts/mesurer_r13_r14.py"}
REGLAGES = {
    "r2_mean_reversion": {**DEFAUT, "paires": ("BTC", "ETH"), "origine": "CHANTIERS (R2)"},
    "auto_r7_01": {**DEFAUT, "origine": "run R7 d'origine"},
    "auto_r7_03": {**DEFAUT, "origine": "run R7 d'origine"},
    **{f"liquidity_ny_stop_{s}": _R8 for s in ("050", "100", "150")},
    **{f"r13_ny_or_stop_{s}": _R13 for s in ("050", "100", "150")},
    **{f"r14_ny_ndx1h_stop_{s}": _R14 for s in ("050", "100", "150")},
}


class NonMesurable(Exception):
    """La candidate ne peut pas etre rejouee ici (donnees absentes) : dit, jamais chiffre."""


def preenregistrer() -> None:
    """Le diagnostic au registre, sans avancer le compteur. Ne refait rien s'il existe."""
    if ID_DIAGNOSTIC in experiences.etat():
        return
    experiences.preenregistrer(
        ID_DIAGNOSTIC,
        "Diagnostic : les candidates existantes de beta/candidates/ passees dans la batterie "
        "v2 (corrigee le 10/12), en train, coffre ferme. Aucune nouvelle hypothese.",
        "phase atteinte et portes de la batterie v2 (phases 0 a 2)",
        {"diagnostic": "aucun verdict : le coffre n'est jamais ouvert, une candidate qui "
                       "franchit les phases 0 a 2 devient candidate a un vrai "
                       "preenregistrement v2"},
        deja_connu="toutes ces candidates ont deja ete mesurees en v1 (R2, R4, R7 a R11, R13, "
                   "R14), leurs verdicts v1 sont connus",
        diagnostic=True, funding_manquant_pire=True, edge_vise_r=EDGE_VISE_R, graine=GRAINE,
        crans_regle=f"take_profit_r +/- {CRAN_CIBLE_R} R, horizon_bougies +/- "
                    f"{FRACTION_CRAN_HORIZON:.0%} de l'horizon")


def type_lu(sequence) -> str:
    if sequence.empty or (sequence["sens"].astype(str).str.lower() == "long").all():
        return batterie_v2.LONG_SEUL
    if sequence["paire"].nunique() == 1:
        return batterie_v2.MONO_ACTIF
    return batterie_v2.MULTI_PAIRES


def diagnostiquer(nom: str, candidate) -> dict:
    reglage = REGLAGES.get(nom, DEFAUT)
    origine = candidate.hypothese
    candidate = dataclasses.replace(candidate, hypothese=ID_DIAGNOSTIC)
    run = Run(candidate=candidate, paires=reglage["paires"], timeframe=reglage["timeframe"],
              take_profit_r=reglage["take_profit_r"],
              horizon_bougies=reglage["horizon_bougies"], debut=reglage["debut"],
              remplissage_tp=TRAVERSE, graine=GRAINE)
    crans = {"take_profit_r": CRAN_CIBLE_R,
             "horizon_bougies": max(1, round(FRACTION_CRAN_HORIZON
                                             * reglage["horizon_bougies"]))}
    series = {k: df for k, df in pipeline.series_du_run(run).items() if not df.empty}
    absentes = sorted(set(reglage["paires"]) - set(series))
    if absentes:
        raise NonMesurable(f"series absentes du lake de cette machine : {absentes}")
    epreuve = pipeline.eprouver_le_run(run, series)
    sequence = espace_r.enchainer(pipeline.trades_du_run(run, series))
    if sequence.empty:
        # Zero trade sur des annees : presque toujours une donnee d'entree absente (serie
        # macro non jointe). Un zero n'est pas une mesure (regle n° 5 de beta/stats).
        raise NonMesurable("aucun trade : une donnee d'entree de la candidate manque "
                           "probablement sur cette machine (serie macro non jointe)")
    type_strategie = type_lu(sequence)
    preenregistrement = {**run.preenregistrement, "id": ID_DIAGNOSTIC,
                         "edge_vise_r": EDGE_VISE_R, "take_profit_r": reglage["take_profit_r"],
                         "type_strategie": type_strategie, "graine": GRAINE, "crans": crans}
    object.__setattr__(run, "preenregistrement", preenregistrement)
    resultat = batterie_v2.evaluer(
        sequence, series_marche=series, n_essais=experiences.n_essais_pour(origine),
        preenregistrement=preenregistrement, execution=pipeline._execution_du_run(run),
        epreuve=epreuve,
        rendements_marche=lambda actif: pipeline._rendements_actif(run, actif),
        voisins=lambda: pipeline._voisins_du_plateau(run, series, sequence),
        hors_echantillon=None, jours_hors_echantillon=pipeline._jours_hors_echantillon(run),
        taille_lot=1, graine=GRAINE)
    return {"candidate": nom, "experience_origine": origine, "reglage": reglage,
            "type": type_strategie, **resultat}


def _f(x, fmt: str = "{:+.4f}") -> str:
    return fmt.format(x) if isinstance(x, (int, float)) and np.isfinite(x) else "—"


def ecrire(lignes: list[dict], erreurs: dict[str, str]) -> None:
    SORTIE.mkdir(parents=True, exist_ok=True)
    tete = [f"# Diagnostic v2 — {ID_DIAGNOSTIC}", "",
            "Écrit par `scripts/diagnostic_v2.py`. **Diagnostic, coffre fermé** : aucune "
            "issue n'est un verdict, le compteur n'a pas bougé, le coffre (2025+) n'a pas été "
            "ouvert. « Coffre » = toutes les phases 0 à 2 franchies : candidate à un vrai "
            "préenregistrement v2.", "",
            "| Candidate | Origine | Réglages | Type | Trades | R moyen | Sharpe (marqué) | "
            "p placebo (seuil) | Phase atteinte | Portes échouées | Mentions |",
            "|---|---|---|---|---|---|---|---|---|---|---|"]
    corps = []
    resume = [f"**Diagnostic v2 (coffre fermé)** — {len(lignes)} candidates rejouées, "
              f"{len(erreurs)} non mesurables ici"]
    for x in lignes:
        m, d = x["metriques"], x["detail"]
        plc = d.get("C1_placebo", {})
        echouees = [p for p, v in x["portes"].items() if v is False]
        jusquau = ("**coffre**" if x["phase_atteinte"] == "hors_echantillon"
                   and x["portes"].get("H1_puissance_hors_echantillon") is not False
                   else x["phase_atteinte"])
        r = x["reglage"]
        corps.append(
            f"| `{x['candidate']}` | {x['experience_origine']} | "
            f"{'/'.join(r['paires'])} {r['timeframe']}, cible {r['take_profit_r']:g} R, "
            f"{r['horizon_bougies']} bougies ({r['origine']}) | {x['type']} | "
            f"{m.get('n', '—')} | {_f(m.get('r_moyen'))} | "
            f"{_f(m.get('sharpe_annuel'), '{:.2f}')} | "
            f"{_f(plc.get('p_value'), '{:.3f}')} ({_f(plc.get('seuil'), '{:.2f}')}) | {jusquau} | "
            f"{', '.join(echouees) or '—'} | {' ; '.join(x['mentions']) or '—'} |")
        resume.append(f"- `{x['candidate']}` : {jusquau}"
                      + (f" (échec : {', '.join(echouees)})" if echouees else ""))
    pied = ["", "## Non mesurables sur cette machine", ""] \
        + [f"- `{k}` : {v}" for k, v in erreurs.items()] if erreurs else []
    resume += [f"- `{k}` : non mesurable ici ({v})" for k, v in erreurs.items()]
    (SORTIE / "RAPPORT.md").write_text("\n".join(tete + corps + pied) + "\n", encoding="utf-8")
    (SORTIE / "RESUME_DISCORD.md").write_text("\n".join(resume) + "\n", encoding="utf-8")
    (SORTIE / "detail.json").write_text(
        json.dumps([{k: v for k, v in x.items() if k != "hors_echantillon_trades"}
                    for x in lignes], indent=2, ensure_ascii=False, default=str),
        encoding="utf-8")


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)-7s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--candidates", default="")
    args = parser.parse_args()
    try:
        preenregistrer()
        toutes = registre.toutes()
    except Exception as exc:  # noqa: BLE001
        log.error("registre inaccessible : %s", exc)
        return 1
    voulues = [c for c in args.candidates.split(",") if c] or sorted(toutes)
    lignes, erreurs = [], {}
    for nom in voulues:
        log.info("diagnostic v2 : %s", nom)
        try:
            lignes.append(diagnostiquer(nom, toutes[nom]))
        except NonMesurable as exc:
            log.warning("%s non mesurable : %s", nom, exc)
            erreurs[nom] = str(exc)
        except Exception as exc:  # noqa: BLE001 - une candidate cassee n'arrete pas le lot
            log.exception("%s : %s", nom, exc)
            erreurs[nom] = f"{type(exc).__name__} : {exc}"
    ecrire(lignes, erreurs)
    log.info("rapport : %s", SORTIE / "RAPPORT.md")
    return 0 if lignes else 1


if __name__ == "__main__":
    sys.exit(main())
