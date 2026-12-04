"""Onglet Cascade du dashboard : relit l'Hypothese cascade de liquidation – version 1.

Lecture seule. Rien n'est recalcule ici : le registre (EXPERIMENTS.jsonl), le fichier ecrit
par le programme de mesure (CASCADE_LIQUIDATION_V1/RESULTATS.json) et les trades qu'il a
ecrits (data/cascade_liquidation/mesure/). Les 12 essais apparaissent aussi, comme tous les
tests de BETA, dans l'onglet Candidates (data/runs/).
"""

from __future__ import annotations

import json
import re

import pandas as pd

from beta import config
from beta.protocole import experiences

ID = "CASCADE_LIQUIDATION_V1"
DOSSIER = config.RACINE / ID
MESURE = config.CASCADE / "mesure"
NOM_VALIDE = re.compile(r"^cascade_v1_entree_[ABC]_h(5|15)_stab[12]$")


def vue(params: dict) -> dict:
    lignes = [x for x in experiences._lignes(None) if x.get("id") == ID]
    pre = next((x for x in lignes if x.get("statut") == "preenregistre"), None)
    cloture = next((x for x in reversed(lignes) if x.get("statut") == "clos"), None)
    resultats = None
    chemin = DOSSIER / "RESULTATS.json"
    if chemin.exists():
        resultats = json.loads(chemin.read_text(encoding="utf-8"))
    statut = ("close" if cloture else "preenregistree" if pre else "non preenregistree")
    return {"id": ID, "statut": statut, "preenregistrement": pre, "cloture": cloture,
            "resultats": resultats,
            "texte_fige": (DOSSIER / "PREENREGISTREMENT.md").read_text(encoding="utf-8")
            if (DOSSIER / "PREENREGISTREMENT.md").exists() else None}


def trades(params: dict) -> dict:
    """Tous les trades 2024 d'un essai, colonne par colonne, tels que la mesure les a ecrits."""
    nom = params.get("essai") or ""
    nom = str(nom[0] if isinstance(nom, list) and nom else nom)
    if not NOM_VALIDE.match(nom):
        return {"erreur": f"essai inconnu : {nom!r}"}
    chemin = MESURE / f"trades_2024_{nom}.parquet"
    if not chemin.exists():
        return {"essai": nom, "trades": [], "colonnes": [],
                "message": "aucun trade ecrit pour cet essai (pas mesure, ou zero trade)"}
    df = pd.read_parquet(chemin)
    for c in df.columns:
        if pd.api.types.is_datetime64_any_dtype(df[c]):
            df[c] = df[c].dt.strftime("%Y-%m-%d %H:%M")
    return {"essai": nom, "colonnes": list(df.columns), "trades": df.to_dict(orient="records")}
