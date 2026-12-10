"""Batterie v2 (Jonas, 09/12/2026) : ce qu'elle doit tuer, et ce qu'elle ne doit jamais ouvrir.

Trois familles de tests :
1. les briques (puissance, placebo, portes) contre des valeurs faites a la main ou une
   propriete connue (calibration du placebo sous H0) ;
2. l'orchestration : ordre de priorite des verdicts, arret au premier echec, et surtout le
   hors echantillon JAMAIS ouvert tant que les phases 0 a 2 ne sont pas toutes franchies ;
3. le moteur : cible remplie seulement si traversee, preenregistrement v2, ouverture unique du
   hors echantillon, voisins du plateau, run complet sur series fabriquees.

Toutes les series sont fabriquees par le test : jamais la source vivante.
"""

from __future__ import annotations

import functools
import hashlib
import json
import types

import numpy as np
import pandas as pd
import pytest

from beta.lake import lecture
from beta.moteur import espace_r, pipeline
from beta.moteur.contrats import (
    INDECIDABLE,
    INFIRMEE,
    INVALIDE,
    ISSUES_V2,
    NEUTRE,
    TRAVERSE,
    VALIDEE,
    Candidate,
    ContratError,
    Run,
    Verdict,
)
from beta.protocole import experiences, holdout
from beta.stats import batterie_v2, pbo, placebo, puissance

# =========================================================================================
# Materiel
# =========================================================================================


def _serie(n: int, freq: str = "1D", graine: int = 0, derive: float = 0.0, vol: float = 0.01,
           debut: str = "2021-01-01", funding: float | None = 0.0) -> pd.DataFrame:
    rng = np.random.default_rng(graine)
    dates = pd.date_range(debut, periods=n, freq=freq, tz="UTC")
    close = 100.0 * np.exp(np.cumsum(rng.normal(derive, vol, n)))
    ouverture = np.r_[close[0], close[:-1]]
    df = pd.DataFrame({"date": dates, "open": ouverture,
                       "high": np.maximum(ouverture, close) * 1.001,
                       "low": np.minimum(ouverture, close) * 0.999,
                       "close": close, "volume": 1.0})
    if funding is not None:
        df["funding_rate"] = funding
    return df


def _ohlc(close: np.ndarray, vols: np.ndarray, debut: str = "2021-01-01") -> pd.DataFrame:
    """OHLC quotidien d'un chemin de clotures, hauts et bas a +/- `vols` : l'ATR suit `vols`."""
    ouverture = np.r_[close[0], close[:-1]]
    return pd.DataFrame({"date": pd.date_range(debut, periods=len(close), freq="1D", tz="UTC"),
                         "open": ouverture, "high": np.maximum(ouverture, close) * (1 + vols),
                         "low": np.minimum(ouverture, close) * (1 - vols), "close": close,
                         "volume": 1.0})


def _trades(df: pd.DataFrame, paire: str, entrees, duree: int, sens: int = 1,
            risque_pct: float = 0.02, frais_r: float = 0.01, spread_r: float = 0.0,
            funding_r: float = 0.0) -> pd.DataFrame:
    """Des trades COHERENTS avec la serie : R = sens x rendement cloture a cloture / risque."""
    lignes = []
    for i in entrees:
        e = i + duree
        prix = float(df["close"].iloc[i])
        r_brut = sens * (float(df["close"].iloc[e]) / prix - 1.0) / risque_pct
        lignes.append({"paire": paire, "ts_entree": df["date"].iloc[i],
                       "ts_sortie": df["date"].iloc[e], "sens": "long" if sens > 0 else "short",
                       "prix_entree": prix, "risque": prix * risque_pct, "duree_bougies": duree,
                       "r_brut": r_brut, "frais_r": frais_r, "spread_r": spread_r,
                       "funding_r": funding_r, "cout_r": frais_r + spread_r + funding_r,
                       "r": r_brut - frais_r - spread_r - funding_r})
    return pd.DataFrame(lignes)


def _entrees_habiles(df: pd.DataFrame, duree: int, seuil: float = 0.002) -> list[int]:
    """Entrees choisies EN LISANT LE FUTUR (strategie fabriquee « habile »), sans chevauchement."""
    close = df["close"].to_numpy()
    entrees, i = [], 0
    while i + duree < len(close):
        if close[i + duree] > close[i] * (1.0 + seuil):
            entrees.append(i)
            i += duree
        else:
            i += 1
    return entrees


def _entrees_au_hasard(n: int, duree: int, m: int, graine: int) -> list[int]:
    rng = np.random.default_rng(graine)
    candidates = np.sort(rng.choice(np.arange(0, n - duree - 1), size=m, replace=False))
    entrees, libre = [], -1
    for i in candidates:
        if i >= libre:
            entrees.append(int(i))
            libre = i + duree
    return entrees


@pytest.fixture
def rapide(monkeypatch):
    """Moins de tirages : la meme logique, en quelques secondes."""
    monkeypatch.setattr(batterie_v2, "N_REPETITIONS_BOOTSTRAP", 300)
    monkeypatch.setattr(batterie_v2.placebo, "tirer",
                        functools.partial(placebo.tirer, n_tirages=300))


# =========================================================================================
# 1. Briques
# =========================================================================================

def test_n_requis_a_la_main():
    # (2,487 x 1,5 / 0,1)^2 = 1391,66 -> 1392
    assert puissance.n_requis(0.1, 1.5) == 1392
    assert puissance.sigma_borne(2.0) == pytest.approx(1.5)


def test_la_puissance_au_preenregistrement_compte_en_trades_effectifs():
    assert puissance.au_preenregistrement(0.1, 2228)["suffisante"]          # 2228/1,6 = 1392,5
    assert not puissance.au_preenregistrement(0.1, 2226)["suffisante"]      # 1391,25 < 1392
    declare = puissance.au_preenregistrement(0.1, 100, sigma_r_suppose=0.2)
    assert declare["sigma_r"] == 0.2 and declare["n_requis"] == 25


def test_le_placebo_est_calibre_sous_l_hypothese_nulle():
    """Entrees au hasard : la candidate EST un tirage du placebo, p doit etre ~uniforme."""
    rejets = 0
    for graine in range(30):
        df = _serie(600, graine=graine, funding=None)
        t = _trades(df, "BTC", _entrees_au_hasard(len(df), 3, 120, graine), duree=3)
        res = placebo.tirer(t, {"BTC": df}, spread=False, funding=False, n_tirages=200,
                            graine=graine)
        rejets += res["p_value"] <= 0.05
    assert rejets <= 5          # 1,5 attendu sur 30 ; P(>= 6) ~ 0,3 % si calibre


def test_le_placebo_reste_calibre_sur_des_paires_correlees_entrees_ensemble():
    """Six paires correlees a 0,8, entrees aux MEMES dates, au hasard : sous H0. Des tirages
    independants par paire rendaient un placebo trop etroit (15,5 % de rejets a 5 % en
    simulation, relecture critique du 09/12/2026) ; le decalage commun du calendrier garde la
    synchronisation (4,5 %)."""
    rejets = 0
    for graine in range(60):
        rng = np.random.default_rng(1000 + graine)
        commun = rng.normal(0.0, 0.01, 600)
        entrees = _entrees_au_hasard(600, 3, 120, graine)
        series = {}
        for k in range(6):
            r = np.sqrt(0.8) * commun + np.sqrt(0.2) * rng.normal(0.0, 0.01, 600)
            series[f"P{k}"] = _ohlc(100.0 * np.exp(np.cumsum(r)), np.full(600, 0.01))
        t = pd.concat([_trades(df, paire, entrees, duree=3) for paire, df in series.items()],
                      ignore_index=True)
        res = placebo.tirer(t, series, spread=False, funding=False, n_tirages=200,
                            graine=graine)
        rejets += res["p_value"] <= 0.05
    assert rejets <= 7          # 3 attendus sur 60 ; l'ancien tirage en donnait ~9


def test_le_placebo_ramene_le_bruit_a_la_volatilite_du_moment_reel():
    """Une candidate qui n'entre qu'en periode agitee a des R plus disperses que des clones
    poses en periode calme : le placebo doit l'etre autant (meme relecture)."""
    n = 1000
    vols = np.where((np.arange(n) >= 400) & (np.arange(n) < 600), 0.03, 0.008)
    close = 100.0 * np.cumprod(1.0 + np.random.default_rng(8).normal(0.0, vols))
    df = _ohlc(close, vols)
    ecarts = [placebo.tirer(_trades(df, "BTC", range(debut, debut + 170, 4), duree=3),
                            {"BTC": df}, spread=False, funding=False,
                            n_tirages=300)["placebo_ecart_type"] for debut in (420, 120)]
    assert ecarts[0] / ecarts[1] > 2.5          # 3,75 attendu (rapport des volatilites)


def test_le_placebo_voit_un_choix_du_moment_reel():
    df = _serie(800, graine=1, funding=None)
    t = _trades(df, "BTC", _entrees_habiles(df, 2), duree=2)
    res = placebo.tirer(t, {"BTC": df}, spread=False, funding=False, n_tirages=300)
    assert res["p_value"] <= 1.0 / 300 + 1e-12
    assert res["observe"] > res["placebo_centile_95"]


def test_le_placebo_recalcule_le_funding_aux_dates_tirees_et_le_signe_par_le_sens():
    n = 400
    df = pd.DataFrame({"date": pd.date_range("2024-01-01", periods=n, freq="1h", tz="UTC"),
                       "open": 100.0, "high": 100.0, "low": 100.0, "close": 100.0,
                       "volume": 1.0, "funding_rate": 0.0008})
    # Prix plats : R brut nul. 8 bougies de 1 h tenues = un reglement de 0,08 %, soit 0,08 R
    # pour un risque de 1 % du prix — paye par le long, encaisse par le short.
    long = _trades(df, "BTC", range(0, 300, 10), duree=8, risque_pct=0.01, frais_r=0.0)
    court = _trades(df, "BTC", range(0, 300, 10), duree=8, sens=-1, risque_pct=0.01,
                    frais_r=0.0)
    res_long = placebo.tirer(long, {"BTC": df}, spread=False, funding=True, n_tirages=50)
    res_court = placebo.tirer(court, {"BTC": df}, spread=False, funding=True, n_tirages=50)
    assert res_long["placebo_moyenne"] == pytest.approx(-0.08)
    assert res_court["placebo_moyenne"] == pytest.approx(0.08)


def test_le_placebo_ecarte_un_trade_plus_long_que_la_serie():
    df = _serie(50, funding=None)
    t = _trades(df, "BTC", [0, 10], duree=5)
    t.loc[1, "duree_bougies"] = 80
    res = placebo.tirer(t, {"BTC": df}, spread=False, funding=False, n_tirages=20)
    assert res["n_clones"] == 1 and sum(res["ecartes"].values()) == 1


def test_le_placebo_sans_serie_ne_rend_pas_un_zero():
    df = _serie(50, funding=None)
    t = _trades(df, "BTC", [0, 10], duree=5)
    assert "raison" in placebo.tirer(t, {}, spread=False, funding=False, n_tirages=10)


def test_couts_x2_a_la_main():
    t = pd.DataFrame({"r": [0.5, 0.1], "frais_r": [0.05, 0.05], "spread_r": [0.01, 0.01]})
    passe, detail = batterie_v2.couts_x2(t)
    assert passe and detail["r_moyen_couts_x2"] == pytest.approx(0.24)
    t2 = pd.DataFrame({"r": [0.05, 0.05], "frais_r": [0.1, 0.1], "spread_r": [0.0, 0.0]})
    assert batterie_v2.couts_x2(t2)[0] is False


def test_le_funding_n_est_pas_double_par_le_stress_des_couts():
    """Un short qui ENCAISSE le funding : le doubler ameliorerait le R, donc F1 l'exclut."""
    t = pd.DataFrame({"r": [0.1], "frais_r": [0.02], "spread_r": [0.0], "funding_r": [-0.5]})
    assert batterie_v2.couts_x2(t)[1]["r_moyen_couts_x2"] == pytest.approx(0.08)


def test_la_dependance_au_funding_est_une_mention_pas_une_porte():
    """Jonas 10/12/2026 : le funding ne coupe ni n'invalide, il est marque."""
    t = pd.DataFrame({"r": [0.1, 0.1], "funding_r": [-0.2, -0.2]})     # -0,2 = revenu
    mentions, detail = batterie_v2.dependance_au_funding(t)
    assert detail["r_moyen_hors_funding"] == pytest.approx(-0.1)
    assert any("DEPEND DU FUNDING" in m for m in mentions)
    assert not any(p.startswith("F3") for p in batterie_v2.PORTES)


def test_une_strategie_deja_perdante_n_est_pas_marquee_dependante_du_funding():
    perdante = pd.DataFrame({"r": [-0.2, -0.3], "funding_r": [0.05, 0.05]})
    mentions, detail = batterie_v2.dependance_au_funding(perdante)
    assert mentions == [] and detail["r_moyen_hors_funding"] < 0


def test_le_funding_stresse_double_le_paye_et_divise_l_encaisse_par_deux():
    # Revenu encaisse 0,2 R : stresse, il n'en reste que 0,1 -> r passe de 0,15 a 0,05.
    revenu = pd.DataFrame({"r": [0.15], "funding_r": [-0.2]})
    assert batterie_v2.dependance_au_funding(revenu)[1]["r_moyen_funding_stresse"] == \
        pytest.approx(0.05)
    # Cout paye 0,1 R : stresse, 0,2 -> r passe de 0,05 a -0,05, et c'est marque.
    cout = pd.DataFrame({"r": [0.05], "funding_r": [0.1]})
    mentions, detail = batterie_v2.dependance_au_funding(cout)
    assert detail["r_moyen_funding_stresse"] == pytest.approx(-0.05)
    assert any("FRAGILE AU FUNDING" in m for m in mentions)
    assert not any("DEPEND" in m for m in mentions)          # hors funding : 0,15 > 0


def test_la_concentration_tue_un_resultat_porte_par_un_mois():
    dates = pd.to_datetime(["2022-01-05", "2022-01-06", "2022-02-05", "2022-03-05"], utc=True)
    t = pd.DataFrame({"ts_entree": dates, "r": [5.0, 5.0, -1.0, -1.0], "paire": "BTC"})
    passe, detail = batterie_v2.concentration(t)
    assert passe is False and detail["meilleur_mois"] == "2022-01"
    assert "sans objet" in detail["paire"]


def test_la_concentration_retire_aussi_la_meilleure_paire():
    dates = pd.to_datetime(["2022-01-05", "2022-02-05", "2022-03-05", "2022-04-05"], utc=True)
    t = pd.DataFrame({"ts_entree": dates, "r": [2.0, 2.0, -0.5, -0.5],
                      "paire": ["SOL", "SOL", "BTC", "ETH"]})
    passe, detail = batterie_v2.concentration(t)
    assert detail["meilleure_paire"] == "SOL" and passe is False


def test_la_stabilite_exige_une_majorite_stricte():
    def trades(r_par_annee):
        lignes = [{"ts_entree": pd.Timestamp(f"{a}-06-01", tz="UTC"), "r": r, "paire": "BTC"}
                  for a, r in r_par_annee.items()]
        return pd.DataFrame(lignes)
    assert batterie_v2.stabilite(trades({2021: 1.0, 2022: 1.0, 2023: -1.0}))[0] is True
    assert batterie_v2.stabilite(trades({2021: 1.0, 2022: -1.0}))[0] is False


def test_le_plateau_compte_un_voisin_sans_trade_ou_impossible_du_mauvais_cote():
    sept = [{"r_moyen": 0.1}] * 7 + [{"r_moyen": -0.1}] * 3
    assert batterie_v2.plateau(sept)[0] is True                        # 7/10 = 70 %
    six = [{"r_moyen": 0.1}] * 6 + [{"r_moyen": float("nan")}] + [{"r_moyen": -0.1}] * 3
    assert batterie_v2.plateau(six)[0] is False                        # le NaN compte contre
    # Un voisin impossible compte aussi contre (relecture critique du 09/12/2026) : 7/11.
    ecarte = [{"r_moyen": 0.1}] * 7 + [{"r_moyen": -0.1}] * 3 + [{"raison": "hors domaine"}]
    passe, detail = batterie_v2.plateau(ecarte)
    assert passe is False and detail["n_voisins"] == 11 and detail["n_mesures"] == 10
    assert batterie_v2.plateau([])[0] is None


def test_un_voisin_inerte_est_non_informatif_et_sort_du_compte():
    """Jonas 10/12/2026 (V2-13) : un parametre sans effet donne un plateau plat, signe de
    robustesse — ni rate, ni compte."""
    inerte = {"non_informatif": True, "raison": "sans effet meme a cran double"}
    passe, detail = batterie_v2.plateau([{"r_moyen": 0.1}] * 2 + [inerte] * 2)
    assert passe is True and detail["n_comptes"] == 2 and detail["part_positifs"] == 1.0
    assert batterie_v2.plateau([{"r_moyen": 0.1}, {"r_moyen": -0.1}] + [inerte] * 2)[0] is False
    tout_plat = batterie_v2.plateau([inerte] * 4)
    assert tout_plat[0] is True and "plat" in tout_plat[1]


def test_l_alpha_d_une_copie_du_btc_n_est_pas_significatif():
    rng = np.random.default_rng(3)
    jours = pd.date_range("2022-01-01", periods=600, freq="D", tz="UTC")
    btc = pd.Series(rng.normal(0.002, 0.03, len(jours)), index=jours)
    pnl = 2.0 * btc + pd.Series(rng.normal(0.0, 0.01, len(jours)), index=jours)
    passe, detail = batterie_v2.alpha_contre(pnl, btc)
    assert passe is False and detail["ic_bas_alpha"] < 0 < detail["beta"]
    assert detail["reference"] == "BTC"


def test_la_traversee_exigee_par_j4_est_celle_du_moteur():
    assert batterie_v2.REMPLISSAGE_EXIGE == TRAVERSE


def test_le_pnl_marque_au_marche_repartit_le_r_sur_les_jours_tenus():
    df = _serie(60, graine=2, funding=None)
    t = _trades(df, "BTC", [5, 20, 40], duree=6, frais_r=0.03)
    pnl = batterie_v2.pnl_journalier_marque(t, {"BTC": df})
    assert pnl.sum() == pytest.approx(t["r"].sum())
    assert int((pnl != 0).sum()) == 18                     # 3 trades x 6 jours tenus
    # Le premier jour tenu rapporte la premiere cloture depuis le prix d'entree.
    attendu = (df["close"].iloc[6] - df["close"].iloc[5]) / t["risque"].iloc[0]
    assert pnl.iloc[0] == pytest.approx(attendu)
    # Sans serie : tout le R le jour de la sortie.
    sans = batterie_v2.pnl_journalier_marque(t, {})
    assert sans.sum() == pytest.approx(t["r"].sum()) and int((sans != 0).sum()) == 3


def test_un_pur_beta_ne_passe_pas_pour_de_l_alpha_une_fois_marque_au_marche():
    """Long en permanence par trades de dix jours : tout le P&L est du marche. En R clotures,
    le R tombe le jour de la sortie, se regresse sur le seul rendement de ce jour-la, et la
    derive du marche passait pour de l'alpha (relecture critique du 09/12/2026)."""
    n = 1500
    close = 100.0 * np.cumprod(1.0 + np.random.default_rng(11).normal(0.002, 0.01, n))
    df = _ohlc(close, np.full(n, 0.01))
    t = _trades(df, "BTC", range(0, n - 11, 10), duree=10, risque_pct=0.05, frais_r=0.0)
    btc = df.set_index("date")["close"].pct_change().dropna()
    clotures = pbo.rendements_lot({"c": t})["c"]
    assert batterie_v2.alpha_contre(clotures, btc)[0] is True
    passe, detail = batterie_v2.alpha_contre(batterie_v2.pnl_journalier_marque(t, {"BTC": df}),
                                             btc)
    assert passe is False and detail["beta"] > 0


def test_les_portes_requises_dependent_du_lot_et_du_type():
    assert "C7_pbo" not in batterie_v2.requises(9, "multi_paires")
    assert "C7_pbo" in batterie_v2.requises(10, "multi_paires")
    for type_strategie, porte in batterie_v2.REFERENCE_DU_TYPE.items():
        phase_4 = [p for p in batterie_v2.requises(1, type_strategie) if p in batterie_v2.ALPHA]
        assert phase_4 == [porte]
    # Type inconnu : J7 echouera ; aucune reference n'est retiree en sa faveur.
    assert set(batterie_v2.ALPHA) <= set(batterie_v2.requises(1, None))


@pytest.mark.parametrize("type_strategie, sens, paires, attendu", [
    ("long_seul", ["long", "long"], ["BTC", "ETH"], True),
    ("long_seul", ["long", "short"], ["BTC"], False),
    ("mono_actif", ["long", "short"], ["BTC"], True),
    ("mono_actif", ["long", "long"], ["BTC"], False),          # c'est un long seul
    ("mono_actif", ["long", "short"], ["BTC", "ETH"], False),
    ("multi_paires", ["long", "short"], ["BTC", "ETH"], True),
    ("multi_paires", ["short", "short"], ["BTC"], False),
    ("neutre", ["long", "short"], ["BTC", "ETH"], True),
    ("neutre", ["long", "long"], ["BTC", "ETH"], False),
    (None, ["long"], ["BTC"], False),
])
def test_j7_verifie_que_le_type_declare_colle_aux_trades(type_strategie, sens, paires, attendu):
    trades = pd.DataFrame({"sens": sens})
    assert batterie_v2.type_conforme(type_strategie, trades, paires)[0] is attendu


def test_la_neutralite_exige_une_correlation_faible_au_btc():
    rng = np.random.default_rng(4)
    jours = pd.date_range("2022-01-01", periods=500, freq="D", tz="UTC")
    btc = pd.Series(rng.normal(0.0, 0.03, len(jours)), index=jours)
    neutre = pd.Series(rng.normal(0.01, 0.5, len(jours)), index=jours)
    assert batterie_v2.neutralite_btc(neutre, btc)[0] is True
    assert batterie_v2.neutralite_btc(neutre + 20.0 * btc, btc)[0] is False


# =========================================================================================
# 2. Le verdict et l'orchestration
# =========================================================================================

def _toutes(valeur=True, **exceptions) -> dict:
    portes = dict.fromkeys(batterie_v2.requises(1, "multi_paires"), valeur)
    portes.update(exceptions)
    return portes


@pytest.mark.parametrize("portes, attendu", [
    (_toutes(), VALIDEE),
    (_toutes(J4_ordres_limites=False, F1_couts_x2=False), INVALIDE),
    (_toutes(J6_puissance=False), INDECIDABLE),
    (_toutes(F1_couts_x2=False), INFIRMEE),
    (_toutes(J7_type_strategie=False), INVALIDE),
    (_toutes(C1_placebo=False), INFIRMEE),
    (_toutes(C5_plateau=None), INDECIDABLE),
    (_toutes(H1_puissance_hors_echantillon=False, H2_hors_echantillon=None), INDECIDABLE),
    (_toutes(H2_hors_echantillon=False), INFIRMEE),
    (_toutes(A1_alpha_btc=False), NEUTRE),
    (_toutes(A1_alpha_btc=None), INDECIDABLE),
])
def test_ordre_de_priorite_des_verdicts(portes, attendu):
    assert batterie_v2.issue(portes) == attendu


def _scenario(graine: int = 0, type_strategie: str = "long_seul") -> dict:
    """Une candidate fabriquee qui merite VALIDEE : habile, longue, sur deux paires et trois
    ans. Son type (long seul) la juge contre le hold a volatilite egale."""
    series = {p: _serie(1095, graine=graine + k) for k, p in enumerate(("BTC", "ETH"))}
    trades = pd.concat([_trades(df, p, _entrees_habiles(df, 2), duree=2, spread_r=0.005)
                        for p, df in series.items()], ignore_index=True)
    oos = _serie(700, graine=graine + 7, debut="2025-01-01")
    trades_oos = _trades(oos, "BTC", _entrees_habiles(oos, 2), duree=2)
    jours = pd.date_range(pd.Timestamp(trades["ts_sortie"].min()).floor("D"),
                          pd.Timestamp(trades["ts_sortie"].max()).floor("D"), freq="D")
    btc = pd.Series(np.random.default_rng(99).normal(0.0, 0.03, len(jours)), index=jours)
    appels = {"voisins": 0, "hors_echantillon": 0, "reference": 0}

    def voisins():
        appels["voisins"] += 1
        return [{"parametre": "x", "valeur": v, "n": 100, "r_moyen": 0.2} for v in range(4)]

    def hors_echantillon():
        appels["hors_echantillon"] += 1
        return {"trades": trades_oos, "run_id": "oos"}

    def rendements_marche(actif):
        appels["reference"] += 1
        return btc

    options = {
        "series_marche": series, "n_essais": 100,
        "preenregistrement": {"id": "TV2", "edge_vise_r": 0.3, "sigma_r_suppose": 1.0,
                              "n_trades_attendu": 400, "take_profit_r": 2.0,
                              "type_strategie": type_strategie, "graine": 0},
        "execution": {"frais_pct": 0.1, "slippage_pct": 0.02, "spread": True,
                      "funding": True, "spread_modele": espace_r.MODELE_SPREAD,
                      "remplissage_tp": "traverse", "take_profit_r": 2.0,
                      "cout_aller_retour_pct": 0.12, "funding_manquant_pire": True,
                      "perpetuels": ["BTC", "ETH"],
                      "paires_retirees_incluses": False},
        "epreuve": {"ok": True, "refus": []}, "rendements_marche": rendements_marche,
        "voisins": voisins, "hors_echantillon": hors_echantillon,
        "jours_hors_echantillon": 700.0, "graine": 0}
    return {"trades": trades, "options": options, "appels": appels}


def test_une_candidate_habile_franchit_tout_et_ouvre_le_hors_echantillon_une_fois(rapide):
    s = _scenario()
    res = batterie_v2.evaluer(s["trades"], **s["options"])
    assert res["issue"] == VALIDEE, (res["portes"], res["reserves"])
    # Long seul : la reference est le hold, pas une regression (aucun rendement demande).
    assert s["appels"] == {"voisins": 1, "hors_echantillon": 1, "reference": 0}
    assert res["portes"]["A2_buy_and_hold"] is True and "A1_alpha_btc" not in res["portes"]
    assert "C7_pbo" not in res["portes"] and "C7_pbo" in res["detail"]["sans_objet"]
    # Deux paires : le biais de survie non verifie est ECRIT A COTE du verdict (V2-10).
    assert res["detail"][batterie_v2.SURVIE]["statut"] == "non verifie"
    assert any("BIAIS DE SURVIE NON VERIFIE" in m for m in res["mentions"])
    # VALIDEE n'est rendue que si toutes les portes requises ont tourne et passe.
    assert all(v is True for v in res["portes"].values())


@pytest.mark.parametrize("modifier, attendu", [
    (lambda s: s["options"]["execution"].update(remplissage_tp="touche"), INVALIDE),
    (lambda s: s["options"]["execution"].update(funding=False), INVALIDE),
    (lambda s: s["options"]["execution"].update(funding_manquant_pire=False), INVALIDE),
    (lambda s: s["options"]["preenregistrement"].update(type_strategie="multi_paires"),
     INVALIDE),
    (lambda s: s["options"]["preenregistrement"].update(edge_vise_r=0.01), INDECIDABLE),
])
def test_un_echec_en_phase_0_n_ouvre_rien(rapide, modifier, attendu):
    s = _scenario()
    modifier(s)
    res = batterie_v2.evaluer(s["trades"], **s["options"])
    assert res["issue"] == attendu, (res["portes"], res["reserves"])
    assert res["phase_atteinte"] == "justesse"
    assert s["appels"] == {"voisins": 0, "hors_echantillon": 0, "reference": 0}
    assert all(res["portes"][p] is None for p in batterie_v2.HORS_ECHANTILLON)


def test_un_portage_de_funding_est_marque_sans_arreter_la_batterie(rapide):
    """Sans funding, -0,2 R par trade ; le funding ENCAISSE (+0,6 R) rend le net positif.
    Jonas 10/12/2026 : marque, ni coupe ni invalide — la batterie va au-dela de la phase 1."""
    s = _scenario()
    t = s["trades"]
    t["r_brut"] = t["r_brut"] - (float(t["r"].mean()) + 0.2)
    t["funding_r"] = -0.6
    t["r"] = t["r_brut"] - t["frais_r"] - t["spread_r"] - t["funding_r"]
    res = batterie_v2.evaluer(t, **s["options"])
    assert res["portes"]["F1_couts_x2"] is True and res["portes"]["F2_sharpe_annuel"] is True
    assert res["phase_atteinte"] != "filtres"
    assert res["detail"]["funding"]["r_moyen_hors_funding"] == pytest.approx(-0.2)
    assert any("DEPEND DU FUNDING" in m for m in res["mentions"])


def test_un_placebo_perdu_n_ouvre_ni_le_plateau_ni_le_hors_echantillon(rapide, monkeypatch):
    monkeypatch.setattr(batterie_v2.placebo, "tirer",
                        lambda *a, **k: {"p_value": 0.40, "observe": 0.1})
    s = _scenario()
    res = batterie_v2.evaluer(s["trades"], **s["options"])
    assert res["issue"] == INFIRMEE
    assert res["portes"]["C1_placebo"] is False and res["portes"]["C5_plateau"] is None
    assert s["appels"] == {"voisins": 0, "hors_echantillon": 0, "reference": 0}


def test_un_plateau_etroit_n_ouvre_pas_le_hors_echantillon(rapide):
    s = _scenario()
    s["options"]["voisins"] = lambda: [{"r_moyen": -0.1}] * 3 + [{"r_moyen": 0.1}]
    res = batterie_v2.evaluer(s["trades"], **s["options"])
    assert res["issue"] == INFIRMEE and res["portes"]["C5_plateau"] is False
    assert s["appels"]["hors_echantillon"] == 0


def test_un_hors_echantillon_trop_court_n_est_pas_ouvert(rapide):
    s = _scenario()
    s["options"]["jours_hors_echantillon"] = 10.0
    res = batterie_v2.evaluer(s["trades"], **s["options"])
    assert res["issue"] == INDECIDABLE
    assert res["portes"]["H1_puissance_hors_echantillon"] is False
    assert s["appels"]["hors_echantillon"] == 0


def test_un_hors_echantillon_deja_ouvert_rend_indecidable(rapide):
    s = _scenario()
    s["options"]["hors_echantillon"] = lambda: {"raison": "deja ouvert"}
    res = batterie_v2.evaluer(s["trades"], **s["options"])
    assert res["issue"] == INDECIDABLE and res["portes"]["H2_hors_echantillon"] is None


def test_un_hors_echantillon_perdant_infirme(rapide):
    s = _scenario()
    perdants = s["options"]["hors_echantillon"]()["trades"].copy()
    perdants["r"] = -perdants["r"].abs()
    s["options"]["hors_echantillon"] = lambda: {"trades": perdants}
    res = batterie_v2.evaluer(s["trades"], **s["options"])
    assert res["issue"] == INFIRMEE and res["portes"]["H2_hors_echantillon"] is False


def test_sans_reference_battue_le_verdict_est_neutre(rapide, monkeypatch):
    monkeypatch.setattr(batterie_v2, "buy_and_hold", lambda *a: (False, {"ecart_annuel": -1.0}))
    s = _scenario()
    res = batterie_v2.evaluer(s["trades"], **s["options"])
    assert res["issue"] == NEUTRE


def test_une_strategie_multi_paires_est_jugee_sur_le_btc(rapide, monkeypatch):
    vus = []
    monkeypatch.setattr(batterie_v2, "alpha_contre",
                        lambda pnl, rendements, actif="BTC": (vus.append(actif) or True, {}))
    s = _scenario(type_strategie="multi_paires")
    s["trades"].loc[0, "sens"] = "short"
    res = batterie_v2.evaluer(s["trades"], **s["options"])
    assert res["phase_atteinte"] == "alpha", (res["portes"], res["reserves"])
    assert vus == ["BTC"] and "A2_buy_and_hold" in res["detail"]["sans_objet"]


def test_une_strategie_sur_un_actif_est_jugee_sur_cet_actif(rapide, monkeypatch):
    vus = []
    monkeypatch.setattr(batterie_v2, "alpha_contre",
                        lambda pnl, rendements, actif="BTC": (vus.append(actif) or True, {}))
    s = _scenario(type_strategie="mono_actif")
    s["trades"] = s["trades"][s["trades"]["paire"] == "ETH"].reset_index(drop=True)
    s["trades"].loc[0, "sens"] = "short"
    s["options"]["series_marche"] = {"ETH": s["options"]["series_marche"]["ETH"]}
    s["options"]["execution"]["perpetuels"] = ["ETH"]
    res = batterie_v2.evaluer(s["trades"], **s["options"])
    assert res["portes"]["J7_type_strategie"] is True, res["detail"]["J7_type_strategie"]
    assert vus == ["ETH"] or res["phase_atteinte"] != "alpha"
    # Une seule paire : le biais de survie n'est pas mentionne.
    assert not any("SURVIE" in m for m in res["mentions"])


def test_un_long_seul_declare_qui_prend_un_short_est_invalide(rapide):
    s = _scenario()
    s["trades"].loc[0, "sens"] = "short"
    res = batterie_v2.evaluer(s["trades"], **s["options"])
    assert res["issue"] == INVALIDE and res["portes"]["J7_type_strategie"] is False


def test_un_choix_parmi_dix_sans_lot_mesure_reste_indecidable(rapide):
    """Dix candidates mesurees chacune seule ne sautent pas C7 (relecture critique du
    09/12/2026) : la PBO n'est pas calculable, l'issue reste INDECIDABLE, rien n'est ouvert."""
    s = _scenario()
    res = batterie_v2.evaluer(s["trades"], **s["options"], taille_lot=10)
    assert res["issue"] == INDECIDABLE and res["portes"]["C7_pbo"] is None
    assert "cribler" in res["detail"]["C7_pbo"]["raison"]
    assert s["appels"] == {"voisins": 0, "hors_echantillon": 0, "reference": 0}


def test_validee_exige_toutes_les_portes_au_contrat(tmp_path, monkeypatch):
    monkeypatch.setattr(experiences, "REGISTRE", tmp_path / "exp.jsonl")
    experiences.preenregistrer("TV0", "h", "m", {"confirmee": "x"})
    run = Run(candidate=Candidate(nom="x", hypothese="TV0", signaux=lambda df: df),
              paires=("BTC",), timeframe="4h")
    with pytest.raises(ContratError, match="VALIDEE"):
        Verdict(run=run, issue=VALIDEE, portes={"J1_couts_inclus": True,
                                                "C5_plateau": None})
    assert Verdict(run=run, issue=VALIDEE, portes={"J1_couts_inclus": True}).survit


# =========================================================================================
# 3. Le moteur
# =========================================================================================

def test_la_cible_touchee_sans_etre_traversee_n_est_pas_remplie():
    closes = np.array([100.0, 100.0, 100.0, 100.0])
    hauts = np.array([100.0, 104.0, 100.5, 100.5])      # touche exactement la cible a 104
    df = pd.DataFrame({"date": pd.date_range("2024-01-01", periods=4, freq="1h", tz="UTC"),
                       "open": closes, "high": hauts, "low": closes - 0.5, "close": closes,
                       "volume": 1.0})
    signaux = pd.DataFrame({"sens": [1, 0, 0, 0], "stop_distance": [2.0, 0, 0, 0]})
    touche = espace_r.evaluer(df, signaux, take_profit_r=2.0, horizon_bougies=3)
    traverse = espace_r.evaluer(df, signaux, take_profit_r=2.0, horizon_bougies=3,
                                tp_traverse=True)
    assert touche.loc[0, "raison_sortie"] == espace_r.TP
    assert traverse.loc[0, "raison_sortie"] == espace_r.HORIZON


def test_un_run_v1_garde_son_identifiant_d_avant_la_v2(tmp_path, monkeypatch):
    monkeypatch.setattr(experiences, "REGISTRE", tmp_path / "exp.jsonl")
    experiences.preenregistrer("TV1", "h", "m", {"confirmee": "x"})
    run = Run(candidate=Candidate(nom="x", hypothese="TV1", signaux=lambda df: df),
              paires=("BTC",), timeframe="4h")
    graine = (f"{run.id_experience}|{run.candidate.empreinte}|{run.paires}|"
              f"{run.timeframe}|{run.split}|{run.debut}|{run.fin}|"
              f"{run.stop_atr}|{run.take_profit_r}|{run.horizon_bougies}|"
              f"{run.frais_pct}|{run.slippage_pct}|{run.spread}|{run.funding}|"
              f"{run.spread_modele}")
    assert run.id == hashlib.sha256(graine.encode("utf-8")).hexdigest()[:12]
    assert run.remplissage_tp == "touche" and run.batterie == "v1"


def _preenregistrer_v2(id_exp: str = "TV2", **champs) -> dict:
    valeurs = {"split_autorise": "holdout", "batterie": "v2", "edge_vise_r": 0.5,
               "sigma_r_suppose": 1.0, "n_trades_attendu": 100, "take_profit_r": 2.0,
               "crans": {"take_profit_r": 0.5}, "type_strategie": "long_seul", "graine": 0}
    valeurs.update(champs)
    return experiences.preenregistrer(id_exp, "h", "m", {"validee": "batterie v2 franchie"},
                                      **valeurs)


def test_une_seule_graine_par_strategie_v2(tmp_path, monkeypatch):
    """Jonas 10/12/2026 (V2-22) : la graine est fixee au preenregistrement ; une autre est
    refusee, sinon on tirerait plusieurs placebos et garderait le meilleur. La v1 ne change
    pas."""
    monkeypatch.setattr(experiences, "REGISTRE", tmp_path / "exp.jsonl")
    experiences.preenregistrer("TV1", "h", "m", {"confirmee": "x"})
    _preenregistrer_v2()

    def run(hypothese: str, graine: int) -> Run:
        return Run(candidate=Candidate(nom="x", hypothese=hypothese, signaux=lambda df: df),
                   paires=("BTC",), timeframe="4h", graine=graine)
    assert run("TV1", 0).id == run("TV1", 1).id
    assert run("TV2", 0).batterie == "v2"
    with pytest.raises(ContratError, match="une seule graine"):
        run("TV2", 1)


def test_un_preenregistrement_v2_impose_la_traversee_et_porte_sa_puissance(tmp_path,
                                                                            monkeypatch):
    monkeypatch.setattr(experiences, "REGISTRE", tmp_path / "exp.jsonl")
    entree = _preenregistrer_v2()
    assert entree["puissance"]["n_requis"] == 25 and entree["puissance"]["suffisante"]
    run = Run(candidate=Candidate(nom="x", hypothese="TV2", signaux=lambda df: df),
              paires=("BTC",), timeframe="4h")
    assert run.remplissage_tp == "traverse" and run.batterie == "v2"
    assert run.resume()["remplissage_tp"] == "traverse"


@pytest.mark.parametrize("champs, motif", [
    ({"split_autorise": "train"}, "holdout"),
    ({"edge_vise_r": None}, "edge_vise_r"),
    ({"take_profit_r": None}, "take_profit_r"),
    ({"crans": {}}, "crans"),
    ({"crans": {"fenetre": -2}}, "crans"),
    ({"n_trades_attendu": 30}, "puissance insuffisante"),
    ({"type_strategie": None}, "type_strategie"),
    ({"type_strategie": "directionnel"}, "type_strategie"),
    ({"graine": None}, "graine"),
    ({"graine": -1}, "graine"),
])
def test_un_preenregistrement_v2_incomplet_ou_sous_puissant_est_refuse_sans_payer(
        tmp_path, monkeypatch, champs, motif):
    monkeypatch.setattr(experiences, "REGISTRE", tmp_path / "exp.jsonl")
    avant = experiences.compteur()
    with pytest.raises(experiences.ProtocoleError, match=motif):
        _preenregistrer_v2(**champs)
    assert experiences.compteur() == avant
    assert not (tmp_path / "exp.jsonl").exists()


def signaux_horaires(df: pd.DataFrame, heure: int = 15) -> pd.DataFrame:
    """Long chaque jour a `heure` UTC, stop a 1 % du prix : causal, deterministe."""
    a_l_heure = pd.to_datetime(df["date"], utc=True).dt.hour == heure
    sens = pd.Series(0, index=df.index, dtype=int)
    sens[a_l_heure] = 1
    stop = pd.Series(np.nan, index=df.index, dtype=float)
    stop[a_l_heure] = 0.01 * df.loc[a_l_heure, "close"]
    return pd.DataFrame({"sens": sens, "stop_distance": stop})


@pytest.fixture
def lake_v2(tmp_path, monkeypatch):
    """Registre, journal et runs temporaires ; un lake fabrique, train et hors echantillon.

    Rend un espace de noms : `dossier`, `jours_hors` (longueur du hors echantillon disponible,
    modifiable : le lake grandit) et `lectures` (chaque lecture de PRIX, colonne `date` seule
    exclue : (paire, timeframe, split, fin)). Comme `lecture.load`, les bornes sont inclusives.
    """
    monkeypatch.setattr(experiences, "REGISTRE", tmp_path / "EXPERIMENTS.jsonl")
    monkeypatch.setattr(experiences, "JOURNAL_RUNS", tmp_path / "RUNS.jsonl")
    monkeypatch.setattr(pipeline, "RESULTATS", tmp_path / "runs")
    monkeypatch.setattr(pipeline, "_joindre_macro", lambda df, paire=None: df)
    monkeypatch.setattr(pipeline, "_joindre_funding",
                        lambda df, paire: df.assign(funding_rate=0.0001))
    train = _serie(200 * 24, freq="1h", graine=4, vol=0.003, debut="2024-01-01", funding=None)
    hors = _serie(200 * 24, freq="1h", graine=5, vol=0.003, debut="2025-01-01", funding=None)
    lake = types.SimpleNamespace(dossier=tmp_path, jours_hors=100, lectures=[])

    def faux_load(paire, timeframe, debut=None, fin=None, colonnes=None):
        dans_le_hors = bool(debut) and pd.Timestamp(debut, tz="UTC") >= holdout.DEBUT
        df = hors.iloc[:lake.jours_hors * 24] if dans_le_hors else train
        if fin:
            df = df[df["date"] <= pd.Timestamp(fin, tz="UTC")]
        if timeframe == "1d":
            df = (df.set_index("date").resample("1D")
                  .agg({"open": "first", "high": "max", "low": "min", "close": "last",
                        "volume": "sum"}).dropna().reset_index())
        if colonnes is None or set(colonnes) - {"date"}:
            lake.lectures.append((paire, timeframe,
                                  holdout.HOLDOUT if dans_le_hors else holdout.TRAIN, fin))
        df = df.copy()
        return df[["date", *colonnes]] if colonnes is not None else df

    monkeypatch.setattr(lecture, "load", faux_load)
    _preenregistrer_v2(crans={"take_profit_r": 0.5, "heure": 2, "inconnu": 1.0})
    return lake


def _run_v2(**options) -> Run:
    candidate = Candidate(nom="horaire", hypothese="TV2", signaux=signaux_horaires,
                          parametres={"heure": 15})
    return Run(candidate=candidate, paires=("BTC",), timeframe="1h", **options)


def _base(run: Run) -> tuple[dict, pd.DataFrame]:
    series = pipeline.series_du_run(run)
    return series, espace_r.enchainer(pipeline.trades_du_run(run, series))


def test_les_voisins_du_plateau_bougent_un_parametre_a_la_fois(lake_v2):
    run = _run_v2()
    voisins = pipeline._voisins_du_plateau(run, *_base(run))
    mesures = [v for v in voisins if not v.get("raison")]
    assert sorted((v["parametre"], v["valeur"]) for v in mesures) == [
        ("heure", 13), ("heure", 17), ("take_profit_r", 1.5), ("take_profit_r", 2.5)]
    assert all(v["n"] > 0 for v in mesures)
    # Deux voisins prevus par cran, toujours dits : le parametre inconnu compte deux fois.
    assert [v["parametre"] for v in voisins if v.get("raison")] == ["inconnu", "inconnu"]


def signaux_a_parametre_mort(df: pd.DataFrame, heure: int = 15,
                             mort: float = 1.0) -> pd.DataFrame:
    """`mort` n'agit sur rien : ses voisins rendent la sequence de base."""
    return signaux_horaires(df, heure)


def test_un_voisin_sans_effet_est_rejoue_a_cran_double_puis_dit_non_informatif(lake_v2):
    assert all(raison for _, _, raison in pipeline._valeurs_voisines(15, 1.5))   # non entier
    assert [(v, raison is None) for _, v, raison in pipeline._valeurs_voisines(2.0, 2.0)] == [
        (0.0, False), (4.0, True)]                                               # hors domaine
    _preenregistrer_v2("TV3", crans={"mort": 0.5, "heure": 1.5})
    run = Run(candidate=Candidate(nom="mort", hypothese="TV3",
                                  signaux=signaux_a_parametre_mort),
              paires=("BTC",), timeframe="1h")
    voisins = pipeline._voisins_du_plateau(run, *_base(run))
    assert len(voisins) == 4 and all(v.get("raison") for v in voisins)
    # `mort` = 1.0, cran 0.5 : 0.5 et 1.5 sans effet ; a cran double, 0.0 change le signe
    # (impossible) et 2.0 est rejoue, toujours sans effet. Les deux sont non informatifs.
    inertes = {v["signe"]: v for v in voisins if v.get("non_informatif")}
    assert set(inertes) == {-1, 1}
    assert inertes[1]["valeur"] == 2.0 and inertes[1]["cran_elargi"] == 1.0
    assert "cran double impossible" in inertes[-1]["raison"]
    assert sum("non entier" in v["raison"] for v in voisins) == 2
    # Les inertes sortent du compte ; restent deux voisins impossibles : 0 / 2.
    passe, detail = batterie_v2.plateau(voisins)
    assert passe is False and detail["n_comptes"] == 2


def test_le_hors_echantillon_ne_s_ouvre_qu_une_fois_par_candidate(lake_v2):
    run = _run_v2()
    premier = pipeline._ouvrir_hors_echantillon(run)
    assert "raison" not in premier and premier["debut"] == "2025-01-01"
    lignes = experiences.runs_journalises()
    assert [x.get("split") for x in lignes] == [holdout.HOLDOUT]
    assert lignes[0]["run_echantillon"] == run.id
    assert lignes[0]["fin_hors_echantillon"] == "2025-04-10T23:00:00"
    # Le meme run rejoue a l'identique : permis, rien de nouveau n'est vu ni journalise.
    rejeu = pipeline._ouvrir_hors_echantillon(_run_v2())
    assert "raison" not in rejeu and len(rejeu["trades"]) == len(premier["trades"])
    assert len(experiences.runs_journalises()) == 1
    # La meme candidate sous un autre reglage ou une autre fenetre : refuse. Une autre
    # graine n'existe plus (V2-22 : refusee par le contrat).
    for autre in (_run_v2(take_profit_r=3.0), _run_v2(debut="2024-03-01")):
        assert "deja ouvert" in pipeline._ouvrir_hors_echantillon(autre)["raison"]
    assert len(experiences.runs_journalises()) == 1


def test_un_rejeu_relit_la_periode_figee_meme_si_le_lake_a_grandi(lake_v2):
    premier = pipeline._ouvrir_hors_echantillon(_run_v2())
    jours = pipeline._jours_hors_echantillon(_run_v2())
    lake_v2.jours_hors = 150
    rejeu = pipeline._ouvrir_hors_echantillon(_run_v2())
    assert rejeu["fin"] == premier["fin"] == "2025-04-10"
    assert len(rejeu["trades"]) == len(premier["trades"])
    assert pipeline._jours_hors_echantillon(_run_v2()) == jours
    # Une candidate qui ne l'a pas encore ouvert voit, elle, le lake d'aujourd'hui.
    assert pipeline._jours_hors_echantillon(_run_v2(debut="2024-03-01")) > jours


def test_sans_journal_le_hors_echantillon_n_est_pas_lu(lake_v2, monkeypatch):
    def refuse(*args, **kwargs):
        raise experiences.ProtocoleError("ecriture du registre impossible : disque plein")
    monkeypatch.setattr(experiences, "journaliser_ouverture", refuse)
    res = pipeline._ouvrir_hors_echantillon(_run_v2())
    assert "NON lu" in res["raison"]
    assert [x for x in lake_v2.lectures if x[2] == holdout.HOLDOUT] == []


def test_une_mesure_hors_echantillon_qui_casse_rend_une_raison(lake_v2, monkeypatch):
    origine = pipeline.trades_du_run

    def casse(run, series):
        if run.split == holdout.HOLDOUT:
            raise RuntimeError("panne")
        return origine(run, series)
    monkeypatch.setattr(pipeline, "trades_du_run", casse)
    res = pipeline._ouvrir_hors_echantillon(_run_v2())
    assert "mesure hors echantillon impossible" in res["raison"]
    assert [x.get("split") for x in experiences.runs_journalises()] == [holdout.HOLDOUT]


def test_une_batterie_qui_casse_apres_l_ouverture_journalise_quand_meme_le_run(lake_v2,
                                                                               monkeypatch):
    def evaluer_qui_casse(*args, hors_echantillon, **kwargs):
        hors_echantillon()
        raise RuntimeError("panne apres l'ouverture")
    monkeypatch.setattr(batterie_v2, "evaluer", evaluer_qui_casse)
    run = _run_v2()
    with pytest.raises(RuntimeError, match="panne"):
        pipeline.executer(run, n_chemins=0)
    lignes = experiences.runs_journalises()
    assert {x["run_id"]: x["issue"] for x in lignes
            if x.get("split") != holdout.HOLDOUT} == {run.id: INDECIDABLE}
    assert experiences.etat()["TV2"]["statut"] == "mesure"


def test_on_n_amende_plus_un_preenregistrement_v2_apres_l_ouverture(lake_v2):
    pipeline._ouvrir_hors_echantillon(_run_v2())
    with pytest.raises(experiences.ProtocoleError, match="hors echantillon"):
        experiences.amender("TV2", "trop tard", edge_vise_r=0.2)


@pytest.mark.parametrize("options, appel, motif", [
    ({"split": "holdout"}, {}, "train"),
    ({}, {"enregistrer": False}, "enregistre"),
    ({"take_profit_r": 3.0}, {}, "preenregistree"),
])
def test_le_moteur_refuse_un_run_v2_hors_contrat_avant_toute_lecture(lake_v2, options, appel,
                                                                     motif):
    with pytest.raises(ContratError, match=motif):
        pipeline.executer(_run_v2(**options), n_chemins=0, **appel)
    assert lake_v2.lectures == []


def test_la_taille_du_lot_compte_les_candidates_deja_journalisees(lake_v2):
    for k in range(3):
        experiences.enregistrer_run(f"r{k}", "TV2", f"c{k}", f"empreinte{k}", INFIRMEE)
    experiences.enregistrer_run("r9", "TV1", "c9", "ailleurs", INFIRMEE)
    run = _run_v2()
    assert pipeline._taille_du_lot(run, None) == 4                    # trois, plus elle
    assert pipeline._taille_du_lot(run, {str(k): pd.DataFrame() for k in range(7)}) == 7


def test_un_run_v2_infirme_n_ouvre_pas_le_hors_echantillon(lake_v2):
    run = _run_v2(frais_pct=5.0)          # 5 % de frais pour 1 % de risque : F1 echoue
    verdict, artefacts = pipeline.executer(run, n_chemins=0)
    assert verdict.issue == INFIRMEE and verdict.issue in ISSUES_V2
    assert artefacts["detail"]["phase_atteinte"] == "filtres"
    assert not any(x.get("split") == holdout.HOLDOUT for x in experiences.runs_journalises())
    ecrit = json.loads((lake_v2.dossier / "runs" / run.id / "verdict.json").read_text("utf-8"))
    assert ecrit["batterie"] == "v2" and ecrit["remplissage_tp"] == "traverse"
    assert set(ecrit["portes"]) <= set(batterie_v2.PORTES)
    detail = json.loads((lake_v2.dossier / "runs" / run.id / "batterie.json").read_text("utf-8"))
    assert detail["batterie"] == "v2" and "sans objet" in detail[batterie_v2.SURVIE]["statut"]


def test_un_lot_ne_melange_pas_les_batteries(lake_v2):
    experiences.preenregistrer("TV1", "h", "m", {"confirmee": "x"})
    lot = {"a": Candidate(nom="a", hypothese="TV1", signaux=signaux_horaires),
           "b": Candidate(nom="b", hypothese="TV2", signaux=signaux_horaires)}
    with pytest.raises(experiences.ProtocoleError, match="batteries"):
        pipeline.cribler(lot, ("BTC",), "1h")


def test_le_rapport_dit_sans_objet_pour_une_porte_v2_absente():
    from beta.rapport import experience
    v = types.SimpleNamespace(verdict={"batterie": "v2", "portes": {"J1_couts_inclus": True}},
                              batterie={}, present=True)
    assert experience._etat_porte(v, "C7_pbo") == "sans objet"
    assert experience._etat_porte(v, "J1_couts_inclus") == "ok"


def test_le_rapport_garde_le_denominateur_v1_et_compte_les_portes_ecrites_en_v2():
    from beta.rapport import experience
    v1 = types.SimpleNamespace(verdict={"portes": {"S2_sharpe_degonfle": False}}, batterie={},
                               present=True)
    v2 = types.SimpleNamespace(verdict={"batterie": "v2", "portes": {"J1_couts_inclus": True,
                                                                     "J2_causalite": True}},
                               batterie={}, present=True)
    assert experience._n_portes(v1, experience.PORTES) == len(experience.PORTES)
    assert experience._n_portes(v2, batterie_v2.PORTES) == 2


# =========================================================================================
# 4. Corrections de Jonas du 10/12/2026
# =========================================================================================

def _funding_a_trous(n: int = 48) -> pd.DataFrame:
    """Prix plats en 1 h, funding connu a 0,01 %, sauf un trou ; le pire observe est 0,05 %
    (au plus haut) et -0,02 % (au plus bas)."""
    taux = np.full(n, 0.0001)
    taux[5], taux[6] = 0.0005, -0.0002
    taux[20] = np.nan
    return pd.DataFrame({"date": pd.date_range("2024-01-01", periods=n, freq="1h", tz="UTC"),
                         "open": 100.0, "high": 100.0, "low": 100.0, "close": 100.0,
                         "volume": 1.0, "funding_rate": taux})


@pytest.mark.parametrize("sens, pire", [(1, 0.0005), (-1, -0.0002)])
def test_un_trou_de_funding_paie_le_pire_observe_dans_le_sens_du_trade(sens, pire):
    """V2-9 : la bougie sans funding tenue par le trade paie le pire de la serie (le plus
    haut pour un long, le plus bas pour un short), au prorata d'une bougie de 1 h sur 8."""
    df = _funding_a_trous()
    signaux = pd.DataFrame({"sens": [0] * 48, "stop_distance": [np.nan] * 48})
    signaux.loc[18, ["sens", "stop_distance"]] = [sens, 1.0]
    zero = espace_r.evaluer(df, signaux, horizon_bougies=4, funding=True)
    v2 = espace_r.evaluer(df, signaux, horizon_bougies=4, funding=True,
                          funding_manquant_pire=True)
    ecart_pct = 100.0 * sens * pire / 8.0             # une bougie de 1 h, signe par le sens
    vers_r = 100.0 / 1.0                              # entree / risque
    attendu = ecart_pct / 100.0 * vers_r
    assert float(v2["funding_r"].iloc[0] - zero["funding_r"].iloc[0]) == pytest.approx(attendu)


def test_le_placebo_facture_aussi_les_trous_au_pire_observe():
    df = _funding_a_trous(400)
    df.loc[100:300:7, "funding_rate"] = np.nan
    t = _trades(df, "BTC", range(0, 380, 10), duree=8, risque_pct=0.01, frais_r=0.0)
    zero = placebo.tirer(t, {"BTC": df}, spread=False, funding=True, n_tirages=50)
    pire = placebo.tirer(t, {"BTC": df}, spread=False, funding=True, n_tirages=50,
                         funding_manquant_pire=True)
    assert pire["placebo_moyenne"] < zero["placebo_moyenne"]          # le long paie plus


def test_le_detecteur_voit_un_saut_de_volatilite_et_pas_une_volatilite_constante():
    n = 600
    calme = _ohlc(100.0 * np.cumprod(1.0 + np.random.default_rng(1).normal(0, 0.008, n)),
                  np.full(n, 0.008))
    vols = np.where(np.arange(n) >= 300, 0.03, 0.008)
    saut = _ohlc(100.0 * np.cumprod(1.0 + np.random.default_rng(1).normal(0, vols)), vols)
    assert placebo.saut_de_volatilite({"BTC": calme})["saut"] is False
    assert placebo.saut_de_volatilite({"BTC": saut})["saut"] is True
    assert placebo.saut_de_volatilite({})["saut"] is None


@pytest.mark.parametrize("saut, seuil", [(False, batterie_v2.SEUIL_P_PLACEBO),
                                         (True, batterie_v2.SEUIL_P_PLACEBO_SAUT),
                                         (None, batterie_v2.SEUIL_P_PLACEBO_SAUT)])
def test_le_seuil_du_placebo_se_resserre_quand_la_volatilite_saute(rapide, monkeypatch, saut,
                                                                   seuil):
    """V2-16 : p = 0,045 passe sans saut, echoue avec un saut (ou un saut inconnu)."""
    monkeypatch.setattr(batterie_v2.placebo, "tirer",
                        lambda *a, **k: {"p_value": 0.045, "observe": 0.1})
    monkeypatch.setattr(batterie_v2.placebo, "saut_de_volatilite",
                        lambda series: {"saut": saut})
    s = _scenario()
    res = batterie_v2.evaluer(s["trades"], **s["options"])
    assert res["detail"]["C1_placebo"]["seuil"] == seuil
    assert res["portes"]["C1_placebo"] is (0.045 <= seuil)


def test_le_sharpe_de_f2_est_celui_du_pnl_marque_au_marche():
    """V2-8 : une seule serie journaliere pour F2 et la phase 4. Un trade qui monte de 10 % puis
    retombe a +1 % rapporte +0,2 R en cloture, mais +2 R puis -1,8 R marque au marche : en R
    clotures sa volatilite est ecrasee et le Sharpe gonfle."""
    close = np.tile([100.0, 110.0, 101.0], 200)
    close = close * np.repeat(1.01 ** np.arange(200), 3)
    df = _ohlc(close, np.full(len(close), 0.001))
    t = _trades(df, "BTC", range(0, len(close) - 3, 3), duree=2, risque_pct=0.05, frais_r=0.0)
    marque = batterie_v2.pnl_journalier_marque(t, {"BTC": df})
    clotures = pbo.rendements_lot({"c": t})["c"]
    sr_f2 = batterie_v2.sharpe_annuel(marque)[1]["sharpe_annuel"]
    assert sr_f2 == pytest.approx(batterie_v2.reference.sharpe_annuel(marque))
    assert batterie_v2.reference.sharpe_annuel(clotures) > 3.0 * sr_f2
