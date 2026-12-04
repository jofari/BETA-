"""Chemins et constantes de BETA. Le SEUL endroit ou un chemin de donnees est ecrit.

Invariant n° 2 : personne d'autre ne construit un chemin OHLCV. Le but du projet est qu'on
ne cherche plus jamais ou sont les donnees.
"""

from __future__ import annotations

import os
import pathlib

RACINE = pathlib.Path(__file__).resolve().parents[1]

DATA = RACINE / "data"
LAKE = DATA / "lake"                     # parquet, une table par (paire, timeframe)
BRUT = DATA / "raw"                      # zone de depot de freqtrade download-data (feather)
USERDIR = DATA / "user_data"             # freqtrade EXIGE un user_data, meme pour un simple
                                         # download : il le cherche dans le CWD si on ne le
                                         # lui donne pas, et sort en erreur s'il manque
CATALOGUE = LAKE / "catalogue.duckdb"    # metadonnees : couverture, trous, provenance
MACRO = DATA / "macro"                   # copie PROPRE a BETA du F&G et des series FRED,
MACRO_GLOBAL = MACRO / "global"          # tenue a jour par `lake.maj` (meme format qu'ARIT)
JOURNAL = DATA / "build_lake.log"
# Historique public de Binance (data.binance.vision) : metrics 5 min, bookDepth 30 s,
# aggTrades agreges a la minute. Un parquet par (jeu, paire, mois) + un etat des jours.
VISION = DATA / "vision"
VISION_ETAT = VISION / "etat.duckdb"
# Hypothese cascade de liquidation – version 1 (04/12/2026) : DVOL horaire de Deribit (copie
# BETA) et artefacts de la recherche (niveaux, calibration, details par essai).
CASCADE = DATA / "cascade_liquidation"

# ARIT est LU, jamais ecrit (invariant n° 1). Surchargeable pour les tests et si le depot
# demenage — mais jamais en dur ailleurs que dans ce fichier.
ARIT = pathlib.Path(os.environ.get("ARIT_HOME", r"C:\Users\jofar\ARIT2.0"))
ARIT_DATA = ARIT / "user_data" / "data" / "binance" / "futures"
ARIT_MACRO = ARIT / "user_data" / "data" / "macro"
ARIT_MACRO_GLOBAL = ARIT_MACRO / "global"

EXCHANGE = "binance"
TRADING_MODE = "futures"

# Un fichier parquet par (paire, timeframe). A 6 paires c'est le bon grain : ~630 k lignes
# en 5m sur 6 ans, soit une quinzaine de Mo compresses, que DuckDB lit sans les charger.
# Repartir par annee ne se justifiera qu'au-dela de ~50 paires — le noter plutot que le
# faire trop tot.

# Tolerance de trous. Au-dela, la serie est marquee SUSPECTE au catalogue : un backtest sur
# une serie trouee produit des resultats faux EN SILENCE (invariant n° 3).
TROUS_PCT_ALERTE = 1.0

# Les indices quotidiens se mesurent contre les jours OUVRES (lundi-vendredi), et les jours
# feries de bourse (~4 % des jours ouvres a New York comme a Paris) ne sont pas des trous :
# une tolerance a 1 % marquerait les 5 series suspectes a vie, et une alerte permanente est
# une alerte que personne ne lit. Deux criteres, chacun attrape ce que l'autre laisse
# passer : une couverture sous 94 % (perte diffuse) OU un trou de plus de 7 jours (perte
# contigue — aucune fermeture reguliere de bourse ne depasse 5 jours calendaires).
TROUS_PCT_ALERTE_OUVRE = 6.0
TROU_MAX_OUVRE_H = 7 * 24.0

TIMEOUT_TELECHARGEMENT_S = 3600          # repere mesure : ~27 min pour 4 paires en sequentiel


def chemin_parquet(slug: str, timeframe: str) -> pathlib.Path:
    return LAKE / f"{slug}-{timeframe}.parquet"


# Les vrais marches (beta.marches) : hors du lake, meme forme de nom de fichier.
MARCHES = DATA / "marches"


def chemin_marches(slug: str, timeframe: str) -> pathlib.Path:
    return MARCHES / f"{slug}-{timeframe}.parquet"


def chemin_feather_arit(slug: str, timeframe: str) -> pathlib.Path:
    return ARIT_DATA / f"{slug}-{timeframe}-{TRADING_MODE}.feather"


FUNDING_SUFFIXE = "1h-funding_rate"     # freqtrade : 1 ligne par periode de 8h malgre le « 1h »


def chemin_feather_funding(slug: str) -> pathlib.Path:
    """Taux de financement 8h d'une paire : la copie de BETA si elle existe, sinon ARIT.

    Depuis le 03/10, BETA tient ses propres feathers a jour (`lake.maj`) : ceux d'ARIT ne
    servent plus qu'a AMORCER la copie, et figeaient le funding a leur date de telechargement.
    freqtrade depose le funding sous le suffixe `-1h-funding_rate` (une ligne par periode
    de 8h), a cote des bougies `-{tf}-futures`. Le 1h est trompeur : le pas reel est 8h.
    """
    propre = BRUT / TRADING_MODE / f"{slug}-{FUNDING_SUFFIXE}.feather"
    return propre if propre.exists() else ARIT_DATA / f"{slug}-{FUNDING_SUFFIXE}.feather"


def chemin_macro(nom: str, globale: bool = False) -> pathlib.Path:
    """Un fichier macro (F&G, serie FRED) : la copie de BETA si elle existe, sinon ARIT."""
    propre = (MACRO_GLOBAL if globale else MACRO) / nom
    if propre.exists():
        return propre
    return (ARIT_MACRO_GLOBAL if globale else ARIT_MACRO) / nom


def chemin_vision(jeu: str, base: str, mois: str) -> pathlib.Path:
    """Un mois d'un jeu data.binance.vision : `data/vision/<jeu>/<BASE>/<AAAA-MM>.parquet`."""
    return VISION / jeu / base / f"{mois}.parquet"


def chemin_feather_brut(slug: str, timeframe: str) -> pathlib.Path:
    # `--datadir` designe DEJA le dossier de l'exchange : freqtrade y depose directement
    # `futures/`, sans re-creer un niveau `binance/`. Verifie sur le telechargement du 18/08.
    return BRUT / TRADING_MODE / f"{slug}-{timeframe}-{TRADING_MODE}.feather"


# Sous-dossiers que freqtrade cree lui-meme au demarrage. On les cree AVANT de lancer quoi
# que ce soit : deux processus simultanes les creent sinon en meme temps, et le perdant sort
# sur FileExistsError (WinError 183). Constate le 18/08 sur LINK et XRP en parallele.
USERDIR_SOUS_DOSSIERS = ("logs", "data", "strategies", "notebooks", "plot",
                         "hyperopts", "hyperopt_results", "backtest_results")


def preparer_dossiers() -> None:
    for dossier in (DATA, LAKE, BRUT, USERDIR, MACRO_GLOBAL):
        dossier.mkdir(parents=True, exist_ok=True)
    for nom in USERDIR_SOUS_DOSSIERS:
        (USERDIR / nom).mkdir(parents=True, exist_ok=True)
