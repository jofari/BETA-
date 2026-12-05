"""Parametres FIGES de l'Hypothese cascade de liquidation – version 1 (04/12/2026).

Tout nombre de la recherche vit ici, ecrit AVANT toute mesure, avec sa raison. Aucun n'a ete
choisi en regardant un resultat : les distributions de l'OI, des niveaux et des rendements
n'ont pas ete regardees pour les fixer. Les modifier apres le gel = un nouvel essai.

Statut des donnees : OBSERVE (publie par la source), ESTIME (construit ici), MANQUANT.
"""

from __future__ import annotations

# --------------------------------------------------------------------------------- periodes
# HAR-RV ajuste sur 2020-2022 (train de BETA), applique ensuite sans re-ajustement.
HAR_DEBUT, HAR_FIN = "2020-01-01", "2022-12-31"
# Reconstruction des niveaux : amorcage de 3 mois avant la premiere decision.
NIVEAUX_AMORCE = "2022-10-01"
# Annee d'ajustement des modeles (P toucher corrigee, P casser, gains/pertes moyens pour
# l'esperance) : 2023. bookDepth n'existe qu'a partir du 01/01/2023.
AJUSTEMENT_DEBUT, AJUSTEMENT_FIN = "2023-01-01", "2023-12-31"
# Annee de MESURE des 12 essais et de la courbe de calibration : 2024, modeles geles.
MESURE_DEBUT, MESURE_FIN = "2024-01-01", "2024-12-31"
# Domaine DS1 (decision de Jonas du 04/12, lecture a confirmer) : periode 1 = 02/10 -> 19/11/2026,
# periode 2 = hold-out scelle 20/11 -> 04/12/2026. Validation des niveaux (diagnostic) sur la
# periode 1 seulement, amorcage des niveaux DANS la periode 1 (rien d'anterieur au 02/10 lu).
DS1_AMORCE = "2026-10-02"
DS1_VALIDATION_DEBUT, DS1_VALIDATION_FIN = "2026-10-19", "2026-11-19"

# ------------------------------------------------------------------- niveaux reconstruits
# ESTIME. Hypotheses de la reconstruction « heatmap » classique, aucune source ne les donne :
BIN_LOG = 0.001                      # largeur d'une tranche de prix : 0,1 % (en log)
PART_LONGS = 0.5                     # une hausse d'OI = autant de longs que de shorts ouverts
LEVIERS = {10: 0.30, 25: 0.30, 50: 0.25, 100: 0.15}   # repartition supposee des leviers
MMR = 0.004                          # marge de maintenance Binance BTCUSDT, palier 1 (0,4 %)
PUBLICATION_OI_MIN = 1               # l'OI d'un pas de 5 min est suppose connu 1 min apres
FENETRE_QUANTILE = 0.10              # cluster = tranche >= quantile 95 des tranches non vides
QUANTILE_CLUSTER = 0.95              #   situees a +-10 % du mark
DISTANCE_MIN, DISTANCE_MAX = 0.001, 0.03   # niveau retenu : le plus proche entre 0,1 % et 3 %

# ------------------------------------------------------------------------------- volatilite
MINUTES_JOUR = 1440
RV_RECENTE_MIN = 60                  # volatilite realisee de la derniere heure (correction)

# ---------------------------------------------------------------------------- probabilites
HORIZONS_MIN = (5, 15)               # mission : 15 minutes ET 5 minutes, testes separement
PAS_ECHANTILLON_MIN = 5              # ajustement et calibration : une minute sur cinq
SEUIL_PROBABILITE = 0.70             # mission : 70 % pour commencer (« estimation grossiere »,
                                     #   Jonas 05/12) ; option 2 du 05/12 : seuil sur
                                     #   P(toucher) seul, P(casser) par l'esperance
N_MIN_ESPERANCE = 10                 # moins de 10 trades cascade en 2023 : filtre d'esperance
                                     #   non applique (reserve ecrite au rapport)
BINS_CALIBRATION = 10

# -------------------------------------------------------------------------------- cascade
FENETRE_MIN = 30                     # mission : 30 minutes
DEPASSEMENT_CASCADE = 0.0025         # cascade = mark au-dela du niveau de 0,25 %
BAISSE_OI_CASCADE = 0.005            #   ET OI connu en baisse d'au moins 0,5 % depuis le contact
DUREE_MAX_CASCADE_MIN = 120          # garde-fou : une position cascade ne vit pas plus de 2 h
VALIDITE_LIMITE_MIN = 5              # entree A : ordre limite valable 5 minutes

# Stabilisation de l'OI (sortie en gain), deux definitions retenues pour les 12 essais :
STABILISATIONS = {
    1: {"pas": 1, "seuil": 0.001},   # definition 1 : |variation| sur un pas de 5 min < 0,1 %
    2: {"pas": 3, "seuil": 0.002},   # definition 2 : |variation| sur 15 min (3 pas) < 0,2 %
}
SORTIE_TEMPS_MIN = 30                # comparaison seulement (pas une regle) : sortie au temps

# ------------------------------------------------------------------------------------ sweep
FRACTION_SWEEP = 0.5                 # objectif = 0,5 x amplitude des 3 dernieres heures
AMPLITUDE_SWEEP_MIN = 180

# --------------------------------------------------------------------------------- risque
CAPITAL = 100_000.0
RISQUE_PAR_TRADE_PCT = 2.0           # choix de Jonas
STOP_SIGMAS = 2.0                    # stop = 2 sigma du mouvement sur la fenetre de 30 min
PAUSE_PERTES = 5                     # mission : pause apres 5 pertes d'affilee
PAUSE_HEURES = 24                    # proposition de Claude (la mission ne dit pas combien)

# ---------------------------------------------------------------------------- frais (VIP 0)
MAKER = 0.0002                       # Binance USDS-M VIP 0 (Jonas, 04/12)
TAKER = 0.0005
SLIPPAGE = 0.0005                    # bareme BETA du BTC (R12) : 5 pb par ordre au marche
SLIPPAGE_CASCADE = 0.0010            # cas pessimiste : on prend la liquidite avec le moteur
                                     #   de liquidation (entrees B et C)
HEURES_FUNDING = (0, 8, 16)
