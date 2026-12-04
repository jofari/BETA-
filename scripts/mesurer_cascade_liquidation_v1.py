"""Mesure l'Hypothese cascade de liquidation – version 1 et la clot — verdict par le programme.

    /root/venvs/beta/bin/python scripts/mesurer_cascade_liquidation_v1.py

A lancer depuis /root/BETA- (le registre et RUNS.jsonl de main), pas avant la date ecrite au
preenregistrement. Refuse de tourner si le texte fige ou le code ont change depuis le
preenregistrement, ou si l'experience est deja close.

Ecrit :
- data/runs/<run>/ pour chacun des 12 essais (comme tous les tests de BETA) ;
- data/cascade_liquidation/mesure/ : resultats.json (tout le detail), trades de chaque essai
  en 2024 (sortie a la stabilisation et sortie au temps) et en 2023 ;
- CASCADE_LIQUIDATION_V1/RESULTATS.json : le meme resultats.json, versionne (data/ est jetable).
"""
from __future__ import annotations

import hashlib
import json
import logging
import pathlib
import sys
from datetime import UTC, datetime

RACINE = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))

from beta import config  # noqa: E402
from beta.cascade_liquidation import etude, mesure  # noqa: E402
from beta.protocole import experiences  # noqa: E402

log = logging.getLogger("beta.mesurer_cascade_liquidation_v1")
TEXTE = RACINE / "CASCADE_LIQUIDATION_V1" / "PREENREGISTREMENT.md"
SORTIE = config.CASCADE / "mesure"


def verifier() -> dict:
    etat = experiences.etat().get(mesure.ID_EXPERIENCE)
    if not etat:
        raise SystemExit(f"{mesure.ID_EXPERIENCE} n'est pas preenregistree")
    if etat.get("statut") == "clos":
        raise SystemExit(f"{mesure.ID_EXPERIENCE} deja close : on ne remesure pas sous le meme id")
    pre = experiences.exiger(mesure.ID_EXPERIENCE)
    texte = hashlib.sha256(TEXTE.read_bytes()).hexdigest()[:16]
    if texte != pre.get("empreinte_texte"):
        raise SystemExit(f"texte fige modifie depuis le preenregistrement ({texte} != "
                         f"{pre.get('empreinte_texte')})")
    if mesure.empreinte_code() != pre.get("empreinte_code"):
        raise SystemExit(f"code modifie depuis le preenregistrement ({mesure.empreinte_code()} "
                         f"!= {pre.get('empreinte_code')}) : un nouveau code = un nouvel essai")
    pas_avant = (pre.get("regles") or {}).get("mesure_pas_avant")
    if pas_avant and datetime.now(UTC).date().isoformat() < pas_avant:
        raise SystemExit(f"mesure interdite avant le {pas_avant} (une nuit apres le gel)")
    return pre


def _parquet(df, chemin: pathlib.Path) -> None:
    if df is not None and not df.empty:
        df.to_parquet(chemin, index=False)


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)-7s %(name)s %(message)s")
    verifier()
    SORTIE.mkdir(parents=True, exist_ok=True)

    df, infos = etude.preparer()
    etu = etude.executer(df)
    try:
        niveaux = etude.valider_niveaux_ds1()
    except Exception as exc:                        # noqa: BLE001 - diagnostic seulement
        log.error("diagnostic des niveaux DS1 impossible : %s", exc)
        niveaux = {"erreur": str(exc)}

    verdicts = mesure.cribler(etu["trades"], etude.CONFIGS)
    lignes = {}
    for cfg in etude.CONFIGS:
        v = verdicts[cfg.nom]
        m = v.metriques
        t = etu["trades"].get(cfg.nom)
        n = 0 if t is None else len(t)
        r_moyen = None if not n else float(t["r"].mean())
        r_total = None if not n else float(t["r"].sum())
        lignes[cfg.nom] = {
            "titre": cfg.titre, "run": v.run.id, "issue": v.issue, "n": n,
            "r_moyen": r_moyen, "r_total": r_total, "mde_r": m.get("mde_r"),
            "critere_de_jonas": {"esperance_positive": None if r_moyen is None else r_moyen > 0,
                                 "resultat_net_positif": None if r_total is None else r_total > 0},
            "n_trop_petit": n < 30,
            "portes_echouees": v.portes_echouees,
            "portes_non_executees": v.portes_non_executees, "reserves": list(v.reserves)}
        _parquet(t, SORTIE / f"trades_2024_{cfg.nom}.parquet")

    verdict = mesure.verdict_experience([x["issue"] for x in lignes.values()])
    resultats = {"experience": mesure.ID_EXPERIENCE, "verdict": verdict,
                 "mesure_le": datetime.now(UTC).isoformat(), "donnees": infos,
                 "essais": lignes, "etude": etu["resultats"], "niveaux_ds1": niveaux,
                 "compteur_trading_apres": experiences.compteur()}
    texte = json.dumps(resultats, ensure_ascii=False, indent=1, default=str)
    (SORTIE / "resultats.json").write_text(texte, encoding="utf-8")
    (RACINE / "CASCADE_LIQUIDATION_V1" / "RESULTATS.json").write_text(texte, encoding="utf-8")

    resultat = " ; ".join(f"{nom} : {x['issue']}, n={x['n']}, R moyen={x['r_moyen']}"
                          for nom, x in lignes.items())
    experiences.clore(mesure.ID_EXPERIENCE, verdict, resultat, lot=list(lignes),
                      runs=[x["run"] for x in lignes.values()], detail=lignes)
    print(f"\n{mesure.ID_EXPERIENCE} : {verdict.upper()}")
    for nom, x in lignes.items():
        print(f"  {nom:<30} {x['issue']:<12} n={x['n']:<5} R moyen={x['r_moyen']}  "
              f"echouees={x['portes_echouees']}  non executees={x['portes_non_executees']}")
    print(f"\ncompteur trading : {experiences.compteur()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
