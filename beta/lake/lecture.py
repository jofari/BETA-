"""L'API de lecture du lake. Le point d'entree unique de tout ce qui lira des donnees.

    from beta import data
    df = data.load("BTC", "4h")
    df = data.load("BTC", "15m", debut="2023-01-01", fin="2024-01-01")

Deux choses qu'elle garantit et qu'un `read_parquet` a la main ne garantit pas :

- **le timeframe demande peut ne pas etre stocke.** Tout multiple de 5 min se derive du 5m
  par resampling — exact, pas approche. On ne telecharge pas ce qu'on peut calculer.
- **une serie suspecte se signale.** Si le catalogue a marque des trous au-dela du seuil, la
  lecture emet un avertissement. Silencieuse, l'erreur se propage jusqu'au backtest.
"""

from __future__ import annotations

import logging

import duckdb
import pandas as pd

from beta import config
from beta.lake import univers

log = logging.getLogger("beta.data")

# Regle de resampling OHLCV. Ecrite une fois : c'est le genre d'agregation ou une erreur
# (prendre le `first` du high, par exemple) ne se voit jamais a la lecture du code appelant.
AGREGATION = {"open": "first", "high": "max", "low": "min", "close": "last",
              "volume": "sum"}


class DataError(RuntimeError):
    """Donnee absente du lake, ou timeframe non derivable."""


def _table_source(paire: univers.Paire | univers.Indice | univers.MarcheIntraday,
                  timeframe: str) -> tuple[str, bool]:
    """(timeframe a lire, faut-il resampler). Le 5m est la base de toute derivation.

    Un indice n'a que le 1d et pas de 5m : rien ne se derive, tout autre timeframe est une
    erreur de lecture, dite tout de suite plutot que decouverte sur un fichier absent.
    """
    if univers.est_intraday(paire):
        if timeframe in paire.timeframes:
            return timeframe, False
        raise DataError(f"{paire.base} : seuls {', '.join(paire.timeframes)} existent sur "
                        f"disque, {timeframe} n'est pas derive (series de sources externes)")
    if univers.est_indice(paire):
        if timeframe in univers.TIMEFRAMES_INDICES:
            return timeframe, False
        raise DataError(f"{paire.base} est un indice quotidien : seul le 1d existe, "
                        f"{timeframe} n'est pas derivable (pas de 5m a la source)")
    if timeframe in univers.TIMEFRAMES:
        return timeframe, False
    pas = univers.pas_minutes(timeframe)
    base = univers.pas_minutes("5m")
    if pas % base:
        raise DataError(f"{timeframe} n'est pas un multiple de 5m : non derivable")
    return "5m", True


def _chemin(p, timeframe: str):
    """Le lake pour une paire ou un indice, `data/marches/` pour un marche intraday."""
    if univers.est_intraday(p):
        return config.chemin_marches(p.slug, timeframe)
    return config.chemin_parquet(p.slug, timeframe)


def disponible(paire: str, timeframe: str) -> bool:
    p = univers.resoudre(paire)
    try:
        source, _ = _table_source(p, timeframe)
    except DataError:
        return False            # un timeframe impossible pour cet actif n'est pas disponible
    return _chemin(p, source).exists()


def load(paire: str, timeframe: str, debut: str | None = None,
         fin: str | None = None, colonnes: tuple[str, ...] | None = None) -> pd.DataFrame:
    """OHLCV d'une paire, en UTC, index temporel croissant.

    `debut`/`fin` sont inclusifs et acceptent tout ce que pandas sait lire ('2023-01-01').
    Le filtrage est pousse dans DuckDB : on ne charge jamais le fichier entier pour en
    garder un mois.
    """
    p = univers.resoudre(paire)
    source, resampler = _table_source(p, timeframe)
    chemin = _chemin(p, source)
    if not chemin.exists():
        raise DataError(f"{p.base} {source} absent du lake ({chemin.name}). "
                        "Lancer scripts/build_lake.py.")

    champs = "*" if colonnes is None else ", ".join(("date", *colonnes))
    clauses, params = [], []
    if debut:
        clauses.append("date >= ?")
        params.append(pd.Timestamp(debut, tz="UTC"))
    if fin:
        clauses.append("date <= ?")
        params.append(pd.Timestamp(fin, tz="UTC"))
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    requete = f"SELECT {champs} FROM read_parquet(?){where} ORDER BY date"
    try:
        with duckdb.connect() as conn:
            conn.execute("SET TimeZone='UTC'")
            df = conn.execute(requete, [str(chemin), *params]).df()
    except duckdb.Error as exc:
        raise DataError(f"lecture impossible ({chemin.name}) : {exc}") from exc

    df["date"] = pd.to_datetime(df["date"], utc=True)
    _avertir_si_suspect(p, source)
    return resample(df, timeframe) if resampler else df.reset_index(drop=True)


def resample(df: pd.DataFrame, timeframe: str) -> pd.DataFrame:
    """5m -> tout multiple de 5 min. `label`/`closed` a gauche : convention freqtrade.

    Une bougie porte l'horodatage de son OUVERTURE. Se tromper ici decale toute la serie
    d'une bougie et fabrique du look-ahead sans que rien ne le signale.
    """
    if df.empty:
        return df
    pas = f"{univers.pas_minutes(timeframe)}min"
    agg = {c: AGREGATION[c] for c in AGREGATION if c in df.columns}
    out = (df.set_index("date")
             .resample(pas, label="left", closed="left")
             .agg(agg)
             .dropna(subset=["open"])
             .reset_index())
    return out


def funding(paire: str) -> pd.DataFrame:
    """Taux de financement 8h de la paire (copie BETA a jour, a defaut feathers d'ARIT).

    Rend un DataFrame (date, funding_rate), trie et tz-aware. `date` est l'horodatage de
    REGLEMENT de la periode — le taux est celui qui a ete paye a cette date, pour la periode
    [date-8h, date]. Pour une entree a un instant t, le taux SANS look-ahead est donc celui
    dont le reglement est STRICTEMENT anterieur a t (cf. merge_asof allow_exact_matches=False
    dans le pipeline).
    """
    p = univers.resoudre(paire)
    if univers.est_indice(p):
        # DataError et pas KeyError : pour le pipeline, « pas de funding » est un etat
        # normal d'un indice (la colonne est simplement absente), pas une paire inconnue.
        raise DataError(f"{p.base} est un indice : pas de taux de financement "
                        "(le funding est propre aux perpetuels)")
    chemin = config.chemin_feather_funding(p.slug)
    if not chemin.exists():
        raise DataError(f"{p.base} funding absent, ni dans BETA ni dans ARIT ({chemin.name})")
    df = pd.read_feather(chemin)
    # Le repli sur ARIT lit le format brut de freqtrade : le taux est dans `open` (bougies
    # 8h, high/low/close a zero). Sans ce renommage, le repli levait KeyError et aucun run
    # sur un perpetuel ne tournait sur une machine sans copie BETA (constate le 10/12/2026).
    if "funding_rate" not in df.columns and "open" in df.columns:
        df = df.rename(columns={"open": "funding_rate"})
    df["date"] = pd.to_datetime(df["date"], utc=True)
    return df[["date", "funding_rate"]].sort_values("date").reset_index(drop=True)


def fear_greed() -> pd.DataFrame:
    """Fear & Greed Index quotidien, lu dans les donnees macro d'ARIT (lecture seule).

    Rend un DataFrame (date, fng), date = minuit UTC du jour. Le F&G du jour n'est public
    qu'a la fin de ce jour (source alternative.me) : pour l'utiliser SANS look-ahead, le
    pipeline le decale d'un jour (voir `_joindre_macro`).
    """
    chemin = config.chemin_macro("fear_greed.json")
    if not chemin.exists():
        raise DataError(f"F&G absent ({chemin.name})")
    import json
    brut = json.loads(chemin.read_text(encoding="utf-8"))
    lignes = [(pd.Timestamp(int(x["timestamp"]), unit="s", tz="UTC"), float(x["value"]))
              for x in brut.get("data", []) if x.get("timestamp")]
    df = pd.DataFrame(lignes, columns=["date", "fng"])
    return df.sort_values("date").reset_index(drop=True)


def macro_globales() -> pd.DataFrame:
    """Series macro GLOBALES quotidiennes (FRED), lues dans la copie de BETA (`data/macro`),
    tenue a jour par `lake.maj` ; ARIT ne sert qu'en secours (`config.chemin_macro`).

    Rend un DataFrame indexe par date (minuit UTC), une colonne par indicateur : vix,
    tips10y (taux reel), breakeven10y (inflation attendue), hy_oas/ig_oas (spreads credit),
    dxy (dollar), spread_2s10s (courbe), fedfunds. Les valeurs manquantes FRED ('.') sont
    NaN. Une serie absente est simplement omise : la jointure reste utilisable.
    """
    noms = {
        "vix.csv": "vix", "tips10y.csv": "tips10y", "breakeven10y.csv": "breakeven10y",
        "hy_oas.csv": "hy_oas", "ig_oas.csv": "ig_oas", "dxy.csv": "dxy",
        "spread_2s10s.csv": "spread_2s10s", "fedfunds.csv": "fedfunds",
        "BAA10Y.csv": "baa10y", "AAA10Y.csv": "aaa10y",
    }
    morceaux = []
    for fichier, nom in noms.items():
        chemin = config.chemin_macro(fichier, globale=True)
        if not chemin.exists():
            continue
        df = pd.read_csv(chemin, parse_dates=["observation_date"])
        if len(df.columns) < 2:
            continue
        colonne = df.columns[1]
        df = df.rename(columns={"observation_date": "date", colonne: nom})[["date", nom]]
        df[nom] = pd.to_numeric(df[nom], errors="coerce")
        morceaux.append(df.set_index("date"))
    if not morceaux:
        return pd.DataFrame()
    out = pd.concat(morceaux, axis=1, sort=True)
    out.index = pd.to_datetime(out.index, utc=True)
    return out.sort_index()


def nasdaq100() -> pd.Series:
    """Cloture du NASDAQ-100 (FRED NASDAQ100), SESSIONS US seulement, index minuit UTC.

    Volontairement hors de `macro_globales` : ce n'est pas une serie a joindre a toutes les
    candidates, c'est l'entree du vote c6/c7 de la voie C2 (meme serie que le veto d'ARIT).
    Les jours sans cotation ('.' chez FRED) sont retires : la cassure et la correlation se
    calculent sur les sessions, jamais sur un calendrier 7/7 forward-fille.
    """
    chemin = config.chemin_macro("nasdaq100.csv", globale=True)
    if not chemin.exists():
        raise DataError(f"NASDAQ-100 absent ({chemin.name}) : lancer la mise a jour du lake")
    df = pd.read_csv(chemin, na_values=["."])
    if len(df.columns) < 2:
        raise DataError(f"{chemin.name} illisible")
    s = pd.Series(pd.to_numeric(df[df.columns[1]], errors="coerce").to_numpy(),
                  index=pd.to_datetime(df[df.columns[0]], utc=True).dt.normalize())
    return s.dropna().sort_index()


def vision(jeu: str, paire: str, debut: str | None = None, fin: str | None = None,
           colonnes: tuple[str, ...] | None = None) -> pd.DataFrame:
    """Une serie de l'historique public Binance (`lake.vision`) : metrics, bookDepth, aggTrades.

    Memes garanties que `load` : UTC, bornes inclusives poussees dans DuckDB, avertissement
    si la serie est SUSPECTE. Les mois sont lus ensemble (`union_by_name` : si Binance ajoute
    un niveau de profondeur, les mois anciens ont la colonne a NULL, pas une erreur).
    """
    from beta.lake import vision as v
    if jeu not in v.JEUX:
        raise DataError(f"jeu inconnu : {jeu} (connus : {', '.join(v.JEUX)})")
    p = univers.resoudre(paire)
    motif = config.chemin_vision(jeu, p.base, "*")
    if not motif.parent.exists() or not any(motif.parent.glob("*.parquet")):
        raise DataError(f"{jeu} {p.base} absent ({motif.parent}) : lancer scripts/vision.py")
    champs = "*" if colonnes is None else ", ".join(("date", *colonnes))
    clauses, params = [], []
    if debut:
        clauses.append("date >= ?")
        params.append(pd.Timestamp(debut, tz="UTC"))
    if fin:
        clauses.append("date <= ?")
        params.append(pd.Timestamp(fin, tz="UTC"))
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    try:
        with duckdb.connect() as conn:
            conn.execute("SET TimeZone='UTC'")
            df = conn.execute(f"SELECT {champs} FROM read_parquet(?, union_by_name = true)"
                              f"{where} ORDER BY date", [str(motif), *params]).df()
    except duckdb.Error as exc:
        raise DataError(f"lecture impossible ({jeu} {p.base}) : {exc}") from exc
    df["date"] = pd.to_datetime(df["date"], utc=True)
    try:
        suspecte = v.etat().query("jeu == @jeu and base == @p.base and suspect")
    except Exception:                                # noqa: BLE001 - l'etat n'est pas une
        suspecte = pd.DataFrame()                    # dependance dure de la lecture
    for r in suspecte.itertuples():
        log.warning("%s %s est SUSPECTE : couverture %.2f %%, %d jours absents, plus long "
                    "trou %d j", jeu, p.base, r.couverture_pct, r.jours_absents,
                    r.plus_grand_trou_j)
    return df


def _avertir_si_suspect(paire: univers.Paire, timeframe: str) -> None:
    if not config.CATALOGUE.exists():
        return
    try:
        with duckdb.connect(str(config.CATALOGUE), read_only=True) as conn:
            conn.execute("SET TimeZone='UTC'")
            ligne = conn.execute(
                "SELECT couverture_pct, bougies_manquantes, plus_grand_trou_h"
                " FROM datasets WHERE paire = ? AND timeframe = ? AND suspect",
                [paire.symbole, timeframe]).fetchone()
    except duckdb.Error:
        return          # le catalogue n'est pas une dependance dure de la lecture
    if ligne:
        log.warning("%s %s est marquee SUSPECTE au catalogue : couverture %.2f %%, "
                    "%d bougies manquantes, plus grand trou %.1f h",
                    paire.base, timeframe, *ligne)


def catalogue() -> pd.DataFrame:
    """Ce que contient le lake. A lire avant de lancer quoi que ce soit dessus."""
    from beta.lake import catalogue
    return catalogue.etat()
