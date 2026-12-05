"""Preenregistrement de l'Hypothese cascade de liquidation – version 1 (12 essais, trading).

Mission de Jonas du 04/12/2026, reponses aux questions 1 a 5 du meme jour (DECISIONS.md).
Texte fige : CASCADE_LIQUIDATION_V1/PREENREGISTREMENT.md. Les empreintes du texte et du code
(beta/cascade_liquidation/) sont ecrites au registre : la mesure refuse un code different.

    /root/venvs/beta/bin/python scripts/preenregistrer_cascade_liquidation_v1.py
"""
from __future__ import annotations

import hashlib
import pathlib
import sys

RACINE = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))

from beta.cascade_liquidation import etude, mesure  # noqa: E402
from beta.cascade_liquidation import parametres as P  # noqa: E402
from beta.protocole import experiences  # noqa: E402

TEXTE = RACINE / "CASCADE_LIQUIDATION_V1" / "PREENREGISTREMENT.md"


def main() -> int:
    empreinte_texte = hashlib.sha256(TEXTE.read_bytes()).hexdigest()[:16]
    lot = [c.nom for c in etude.CONFIGS]
    regle = {
        "verdict_par_essai": "batterie.issue de BETA (S0-S10), N fige = compteur trading + 12, "
                             "BH sur la famille de 12, S7/S9/S10 sur le lot, S8 contre le "
                             "buy-and-hold BTC 1h sur 2024",
        "confirmee": "au moins un essai CONFIRME par la batterie",
        "indecidable": "aucun confirme et au moins un indecidable (moins de 30 trades, ou porte "
                       "non executable)",
        "infirmee": "aucun confirme ni indecidable",
        "pbo": "S10 : PBO par CSCV du choix parmi les 12 (beta.stats.pbo), seuil 20 %",
        "plafond": "S5 non executable (pas de generateur conjoint prix/mark/OI/carnet) : chaque "
                   "essai est au mieux INDECIDABLE",
        "critere_de_jonas": "affiche par essai, informatif : esperance positive ET resultat net "
                            "positif apres frais",
        "verdict_par_le_programme": "scripts/mesurer_cascade_liquidation_v1.py applique cette "
                                    "regle et clot l'experience lui-meme",
        "suite_si_survit": "aucun passage au reel ; paper sur DS1 et lecture unique du hold-out "
                           "periode 2 (20/11 -> 04/12/2026), decisions de Jonas",
    }
    entree = experiences.preenregistrer(
        mesure.ID_EXPERIENCE,
        "BTCUSDT perpetuel : pres d'un niveau de liquidation reconstruit, si P(toucher) >= 70 % "
        "et l'esperance estimee avec P(casser | toucher) > 0 (option 2 de Jonas, 05/12), une position dans le sens de la cascade, "
        "avec bascule en sweep si la cascade ne part pas dans les 30 min, a un R moyen net "
        "strictement positif en 2024 (modeles ajustes sur 2023, geles), frais VIP 0, slippage "
        "et funding deduits.",
        "R moyen net par trade de chaque essai en 2024 (cascade et sweep ensemble)",
        regle,
        split_autorise="train",
        issue_attendue="infirmee",
        famille_taille=len(lot),
        famille_compteur="trading",
        deja_connu=(
            "Voir CASCADE_LIQUIDATION_V1/PREENREGISTREMENT.md, section « Ce qui etait deja "
            "connu » : montants quotidiens des liquidations DS1 affiches a l'inventaire (periode "
            "2 comprise) ; essai de fonctionnement sur l'amorcage 01/10-31/12/2022 seulement "
            "(2 minutes avec le produit >= 70 % en trois mois ; option 2 de Jonas le 05/12 apres ce "
            "COMPTE, aucun R lu : 6 signaux a 5 min, 14 a 15 min, n attendu petit) ; couverture des "
            "series 2023-2024 verifiee, aucun rendement lu."),
        decide_par="Jonas, 2026-12-04 : mission, hold-out periode 2, code BETA et DS1, "
                   "exception DS1, 12 essais, frais VIP 0 ; 2026-12-05 : option 2 (seuil de 70 % "
                   "sur P(toucher), P(casser) par l'esperance ; 70 % = estimation grossiere)",
        texte_fige=str(TEXTE.relative_to(RACINE)),
        empreinte_texte=empreinte_texte,
        empreinte_code=mesure.empreinte_code(),
        regles={"actif": "BTC (perpetuel Binance BTCUSDT)", "timeframe": "1m",
                "ajustement": [P.AJUSTEMENT_DEBUT, P.AJUSTEMENT_FIN],
                "mesure": [P.MESURE_DEBUT, P.MESURE_FIN],
                "holdout_ds1_periode_2": ["2026-11-20", "2026-12-04"],
                "candidates": lot, "mesure_pas_avant": "2026-12-06"},
    )
    print(f"{entree['id']} preenregistree — N au preenregistrement : {entree['n_essais_cumules']}")
    print(f"empreinte du texte : {empreinte_texte}  empreinte du code : {mesure.empreinte_code()}")
    print(f"compteur trading courant : {experiences.compteur()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
