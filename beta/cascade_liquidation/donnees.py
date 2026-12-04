"""Donnees de l'Hypothese cascade de liquidation – version 1, sur une grille d'une minute.

Une ligne = une minute UTC `date` (ouverture de la minute) ; la decision se prend a sa
CLOTURE (date + 1 min). Chaque colonne ne contient que ce qui etait CONNU a cette cloture :
- prix (dernier prix, OBSERVE) : aggTrades agreges a la minute (lake `vision`) ;
- mark (OBSERVE) : markPriceKlines 1 min (lake `vision`) — les liquidations se declenchent
  sur le mark, donc niveaux, contacts et cascades se lisent sur le mark ;
- OI (OBSERVE, 5 min) : metrics ; la valeur datee T est supposee connue a T + 1 min
  (`PUBLICATION_OI_MIN`) ; `oi_pas` = numero du pas connu ;
- profondeur (OBSERVE, 30 s) : bookDepth +-1 % ; dernier instantane date <= cloture ;
- funding (OBSERVE) : dernier taux REGLE strictement avant la cloture ;
- DVOL (OBSERVE, horaire, Deribit) : cloture de la derniere heure TERMINEE.
Rien n'est rempli : une minute sans transaction garde ses prix a NaN, et le simulateur n'y
prend aucune decision.
"""

from __future__ import annotations

import json
import logging
import subprocess
import time
import urllib.request
from io import StringIO

import numpy as np
import pandas as pd

from beta import config
from beta.cascade_liquidation import parametres as P
from beta.lake import lecture

log = logging.getLogger(__name__)

URL_DVOL = ("https://www.deribit.com/api/v2/public/get_volatility_index_data?currency=BTC"
            "&resolution=3600&start_timestamp={debut}&end_timestamp={fin}")
FICHIER_DVOL = "dvol_btc_1h.parquet"
DS1_CONTENEUR = "ds1-db"


def _minutes(debut: str, fin: str) -> pd.DataFrame:
    grille = pd.date_range(pd.Timestamp(debut, tz="UTC"),
                           pd.Timestamp(fin, tz="UTC") + pd.Timedelta(days=1),
                           freq="1min", inclusive="left")
    return _ns(pd.DataFrame({"date": grille}), "date")


def _ns(df: pd.DataFrame, *colonnes: str) -> pd.DataFrame:
    """Meme unite de temps partout (les parquets du lake melangent ms et us)."""
    df = df.copy()
    for c in colonnes:
        df[c] = pd.to_datetime(df[c], utc=True).dt.as_unit("ns")
    return df


def _asof(gauche: pd.DataFrame, droite: pd.DataFrame, connu: str, colonnes: list[str],
          exact: bool = True) -> pd.DataFrame:
    """Joint a chaque minute la derniere ligne de `droite` CONNUE a la cloture de la minute."""
    g = _ns(gauche, "date")
    g["_cloture"] = g["date"] + pd.Timedelta(minutes=1)
    d = _ns(droite[[connu, *colonnes]].dropna(subset=[connu]), connu).sort_values(connu)
    sortie = pd.merge_asof(g.sort_values("_cloture"), d, left_on="_cloture", right_on=connu,
                           direction="backward", allow_exact_matches=exact)
    return sortie.drop(columns=["_cloture", connu]).sort_values("date").reset_index(drop=True)


def dvol_horaire(rafraichir: bool = False) -> pd.DataFrame:
    """DVOL BTC horaire depuis 2021 (Deribit, gratuit). Copie BETA dans data/, relue telle
    quelle ensuite : une source peut reecrire le passe, la copie non."""
    chemin = config.CASCADE / FICHIER_DVOL
    if chemin.exists() and not rafraichir:
        return pd.read_parquet(chemin)
    lignes, fin = [], int(time.time() * 1000)
    debut = int(pd.Timestamp("2021-03-24", tz="UTC").timestamp() * 1000)   # 1er jour DVOL
    while fin > debut:
        with urllib.request.urlopen(URL_DVOL.format(debut=debut, fin=fin), timeout=60) as r:
            res = json.load(r)["result"]
        if not res["data"]:
            break
        lignes += res["data"]
        if not res.get("continuation"):
            break
        fin = int(res["continuation"])
    df = pd.DataFrame(lignes, columns=["ts", "ouverture", "haut", "bas", "cloture"])
    df["date"] = pd.to_datetime(df.pop("ts"), unit="ms", utc=True)
    df = df.drop_duplicates("date").sort_values("date").reset_index(drop=True)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(chemin, index=False)
    log.info("DVOL horaire : %d heures (%s -> %s)", len(df), df["date"].min(), df["date"].max())
    return df


def charger_minutes(debut: str, fin: str) -> pd.DataFrame:
    """La grille minute de [debut, fin] (jours inclus), toutes colonnes causales."""
    df = _minutes(debut, fin)
    borne_fin = (pd.Timestamp(fin, tz="UTC") + pd.Timedelta(days=1)).isoformat()

    prix = lecture.vision("aggTrades", "BTC", debut, borne_fin,
                          ("ouverture", "haut", "bas", "cloture", "qte_achat", "qte_vente",
                           "usd_achat", "usd_vente"))
    prix = prix.rename(columns={"ouverture": "o", "haut": "h", "bas": "b", "cloture": "c"})
    prix["vwap"] = (prix["usd_achat"] + prix["usd_vente"]) / (prix["qte_achat"] + prix["qte_vente"])
    df = df.merge(_ns(prix[["date", "o", "h", "b", "c", "vwap"]], "date"), on="date", how="left")

    mark = lecture.vision("markPriceKlines", "BTC", debut, borne_fin,
                          ("haut", "bas", "cloture"))
    mark = mark.rename(columns={"haut": "mark_h", "bas": "mark_b", "cloture": "mark_c"})
    df = df.merge(_ns(mark, "date"), on="date", how="left")

    oi = lecture.vision("metrics", "BTC", (pd.Timestamp(debut, tz="UTC")
                                           - pd.Timedelta(days=2)).isoformat(), borne_fin,
                        ("sum_open_interest", "sum_open_interest_value"))
    oi = oi.rename(columns={"sum_open_interest": "oi", "sum_open_interest_value": "oi_usd"})
    oi = oi.dropna(subset=["oi"]).reset_index(drop=True)
    oi["oi_pas"] = np.arange(len(oi))
    oi["connu"] = oi["date"] + pd.Timedelta(minutes=P.PUBLICATION_OI_MIN)
    df = _asof(df, oi, "connu", ["oi", "oi_usd", "oi_pas"])

    try:
        prof = lecture.vision("bookDepth", "BTC", debut, borne_fin, ("usd_bid_100", "usd_ask_100"))
        prof["connu"] = prof["date"]
        df = _asof(df, prof, "connu", ["usd_bid_100", "usd_ask_100"])
    except lecture.DataError as exc:
        log.warning("bookDepth indisponible : %s", exc)
        df["usd_bid_100"] = np.nan
        df["usd_ask_100"] = np.nan

    fund = lecture.funding("BTC")
    fund["connu"] = fund["date"]
    df = _asof(df, fund, "connu", ["funding_rate"], exact=False)

    dv = dvol_horaire()
    dv["connu"] = dv["date"] + pd.Timedelta(hours=1)          # heure TERMINEE seulement
    df = _asof(df, dv.rename(columns={"cloture": "dvol"}), "connu", ["dvol"])
    return df


def table_oi(debut: str, fin: str) -> pd.DataFrame:
    """Les pas d'OI de 5 min (metrics), avec le VWAP et les extremes du mark de chaque pas.

    Un pas k date T_k couvre les minutes ]T_(k-1), T_k] : minutes d'ouverture
    [T_(k-1), T_k - 1 min]. Sert a la reconstruction des niveaux.
    """
    borne_fin = (pd.Timestamp(fin, tz="UTC") + pd.Timedelta(days=1)).isoformat()
    oi = lecture.vision("metrics", "BTC", debut, borne_fin, ("sum_open_interest",))
    oi = oi.rename(columns={"sum_open_interest": "oi"}).dropna().reset_index(drop=True)
    oi["oi_pas"] = np.arange(len(oi))
    m = charger_prix_mark(debut, fin)
    m["pas_date"] = m["date"].dt.floor("5min") + pd.Timedelta(minutes=5)
    agg = m.groupby("pas_date").agg(vwap=("vwap", "mean"), mark_min=("mark_b", "min"),
                                    mark_max=("mark_h", "max")).reset_index()
    oi = _ns(oi, "date").merge(_ns(agg, "pas_date"), left_on="date", right_on="pas_date",
                               how="left").drop(columns="pas_date")
    oi["connu"] = oi["date"] + pd.Timedelta(minutes=P.PUBLICATION_OI_MIN)
    return oi


def charger_prix_mark(debut: str, fin: str) -> pd.DataFrame:
    borne_fin = (pd.Timestamp(fin, tz="UTC") + pd.Timedelta(days=1)).isoformat()
    prix = lecture.vision("aggTrades", "BTC", debut, borne_fin,
                          ("qte_achat", "qte_vente", "usd_achat", "usd_vente"))
    prix["vwap"] = (prix["usd_achat"] + prix["usd_vente"]) / (prix["qte_achat"] + prix["qte_vente"])
    mark = lecture.vision("markPriceKlines", "BTC", debut, borne_fin, ("haut", "bas"))
    mark = mark.rename(columns={"haut": "mark_h", "bas": "mark_b"})
    return _ns(prix[["date", "vwap"]], "date").merge(_ns(mark, "date"), on="date",
                                                     how="outer").sort_values("date")


def liquidations_ds1(debut: str, fin: str) -> pd.DataFrame:
    """Liquidations BTCUSDT observees par DS1 (Binance, ECHANTILLONNEES : une par seconde au
    plus), lues en lecture seule par `docker exec psql`. cote SELL = un long liquide."""
    sql = ("COPY (SELECT ts_source, cote, prix, qte FROM liquidations WHERE symbole = 'BTCUSDT' "
           f"AND ts_source >= '{pd.Timestamp(debut, tz='UTC').isoformat()}' "
           f"AND ts_source < '{(pd.Timestamp(fin, tz='UTC') + pd.Timedelta(days=1)).isoformat()}' "
           "ORDER BY ts_source) TO STDOUT WITH CSV HEADER")
    commande = ["docker", "exec", DS1_CONTENEUR, "sh", "-c",
                'psql -U "${POSTGRES_USER:-postgres}" -d "${POSTGRES_DB:-ds1}" -X -q -c "'
                + sql + '"']
    texte = subprocess.run(commande, capture_output=True, text=True, timeout=300,
                           check=True).stdout
    df = pd.read_csv(StringIO(texte))
    df["ts_source"] = pd.to_datetime(df["ts_source"], utc=True, format="ISO8601")
    df["usd"] = df["prix"] * df["qte"]
    return df
