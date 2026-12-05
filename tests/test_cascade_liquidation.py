"""Hypothese cascade de liquidation – version 1 : formules, causalite, execution simulee.

Donnees SYNTHETIQUES construites ici (deterministes) : aucune source vivante n'est lue.
"""

import numpy as np
import pandas as pd
import pytest

from beta.cascade_liquidation import donnees, niveaux, probabilites, simulation, volatilite
from beta.cascade_liquidation import parametres as P

T0 = pd.Timestamp("2024-03-01", tz="UTC")


# ------------------------------------------------------------------------------- probabilites
def test_reflexion_contre_marche_brownienne():
    """2(1 - Phi(d / sigma sqrt T)) = P(max d'un brownien sur T >= d). La surveillance
    discrete sous-estime le maximum (biais connu, ~0,58 sigma sqrt(dt)) : 100 sous-pas par
    minute, tolerance 2 points."""
    rng = np.random.default_rng(0)
    sigma, t, d = 0.001, 15, 0.002
    pas = rng.normal(0, sigma / np.sqrt(100), size=(6000, t * 100))
    touche = (np.cumsum(pas, axis=1).max(axis=1) >= d).mean()
    theorie = probabilites.p_reflexion(np.array([d]), np.array([sigma]), t)[0]
    assert abs(touche - theorie) < 0.02


def test_calibration_parfaite_sur_la_diagonale():
    rng = np.random.default_rng(1)
    p = rng.uniform(0, 1, 200_000)
    y = rng.uniform(0, 1, len(p)) < p
    cal = probabilites.calibration(p, y)
    for tr in cal["tranches"]:
        assert abs(tr["p_annoncee"] - tr["frequence_observee"]) < 0.01
    assert cal["brier"] < cal["brier_climatologie"]


def test_logistique_retrouve_ses_coefficients():
    rng = np.random.default_rng(2)
    x = pd.DataFrame({"a": rng.normal(size=50_000), "b": rng.normal(size=50_000)})
    vrai = 0.5 + 1.2 * x["a"] - 0.8 * x["b"]
    y = (rng.uniform(size=len(x)) < 1 / (1 + np.exp(-vrai))).astype(float)
    m = probabilites.ajuster(x, y.to_numpy())
    p = probabilites.predire(m, x)
    assert np.corrcoef(p, 1 / (1 + np.exp(-vrai)))[0, 1] > 0.99


# ------------------------------------------------------------------------------------ HAR
def test_har_retrouve_un_processus_connu():
    rng = np.random.default_rng(3)
    rv = [1e-4] * 30
    for _ in range(3000):
        j, s, m = rv[-1], np.mean(rv[-5:]), np.mean(rv[-22:])
        rv.append(max(1e-6, 2e-5 + 0.4 * j + 0.3 * s + 0.1 * m + rng.normal(0, 5e-6)))
    serie = pd.Series(rv, index=pd.date_range("2015-01-01", periods=len(rv), freq="D", tz="UTC"))
    coef = volatilite.ajuster_har(serie)
    assert np.allclose(coef[1:], [0.4, 0.3, 0.1], atol=0.08)
    prev = volatilite.prevoir(serie, coef)
    assert prev.index[0] == serie.index[0] + pd.Timedelta(days=1)   # prevision du LENDEMAIN


# ------------------------------------------------------------------------- jointures causales
def test_asof_rien_avant_l_heure_connue():
    g = donnees._minutes("2024-03-01", "2024-03-01").iloc[:10]
    d = pd.DataFrame({"connu": [T0 + pd.Timedelta(minutes=5)], "x": [1.0]})
    out = donnees._asof(g, d, "connu", ["x"])
    # la minute ouverte a 00:04 clot a 00:05 : c'est la premiere a voir x
    assert out["x"].isna().sum() == 4 and out["x"].iloc[4] == 1.0


# ------------------------------------------------------------------------------- niveaux
def _pas(oi, vwap, mn, mx):
    dates = pd.date_range(T0, periods=len(oi), freq="5min")
    return pd.DataFrame({"date": dates, "connu": dates + pd.Timedelta(minutes=1), "oi": oi,
                         "vwap": vwap, "mark_min": mn, "mark_max": mx})


def test_niveaux_ouverture_fermeture_liquidation():
    # pas 0 : OI 100 ; pas 1 : +10 BTC a 50 000 ; pas 2 : OI -50 % ; pas 3 : le mark descend a 48 500
    e = niveaux.reconstruire(_pas([100, 110, 55, 55], [50_000] * 4,
                                  [49_900, 49_900, 49_900, 48_500], [50_100] * 4))
    tot = e["total_longs_usd"].to_numpy()
    assert tot[0] == 0 and tot[1] == pytest.approx(10 * 50_000 * 0.5)
    assert tot[2] == pytest.approx(tot[1] * 0.5)
    # 48 500 franchit les longs 50x (49 200) et 100x (49 700) ; 10x (45 200) et 25x (48 200) restent
    assert tot[3] == pytest.approx(tot[2] * (P.LEVIERS[10] + P.LEVIERS[25]))


def test_prix_de_liquidation_des_tranches():
    e = niveaux.reconstruire(_pas([100, 200], [50_000, 50_000], [49_990] * 2, [50_010] * 2))
    longs, shorts = e["longs_prix"].iloc[1], e["shorts_prix"].iloc[1]
    assert longs.size and shorts.size
    attendus_l = np.array([50_000 * (1 - 1 / l + P.MMR) for l in P.LEVIERS])
    attendus_s = np.array([50_000 * (1 + 1 / l - P.MMR) for l in P.LEVIERS])
    for x in longs:                  # chaque cluster rendu est une tranche de liquidation theorique
        assert np.min(np.abs(np.log(x / attendus_l))) < P.BIN_LOG
    for x in shorts:
        assert np.min(np.abs(np.log(x / attendus_s))) < P.BIN_LOG


def test_niveaux_par_minute_causal():
    """f(df[:t]) == f(df)[:t] : aucune minute ne lit un etat publie apres sa cloture."""
    rng = np.random.default_rng(4)
    n = 600
    oi = 1000 + np.cumsum(rng.normal(0, 3, n // 5))
    vw = 50_000 * np.exp(np.cumsum(rng.normal(0, 0.001, n // 5)))
    e = niveaux.reconstruire(_pas(oi, vw, vw * 0.999, vw * 1.001))
    minutes = pd.DataFrame({"date": pd.date_range(T0, periods=n, freq="1min"),
                            "mark_c": np.repeat(vw, 5)})
    tout = niveaux.niveaux_par_minute(minutes, e)
    for t in (100, 333, 599):
        part = niveaux.niveaux_par_minute(minutes.iloc[:t], e[e["connu"] <= minutes["date"].iloc[t - 1]
                                                             + pd.Timedelta(minutes=1)])
        pd.testing.assert_frame_equal(part, tout.iloc[:t])


# ---------------------------------------------------------------------------- simulation
def _marche(n=400, prix=50_000.0):
    df = pd.DataFrame({"date": pd.date_range(T0, periods=n, freq="1min")})
    for c in ("o", "h", "b", "c", "mark_b", "mark_h", "mark_c"):
        df[c] = prix
    df["h"] += 5
    df["b"] -= 5
    df["mark_h"] += 5
    df["mark_b"] -= 5
    df["oi"] = 1000.0
    df["oi_pas"] = np.arange(n) // 5
    df["sigma_1m"] = 0.0005
    df["funding_rate"] = 0.0
    df["niveau_bas"] = prix * 0.995
    df["niveau_haut"] = np.nan
    return df


def _deplacer(df, i, prix):
    for c in ("o", "h", "b", "c", "mark_b", "mark_h", "mark_c"):
        df.loc[i:, c] = prix
    df.loc[i:, ["h", "mark_h"]] += 5
    df.loc[i:, ["b", "mark_b"]] -= 5


def _proba(df, i):
    p = np.zeros(len(df))
    p[i] = 0.9
    return {"bas": {"toucher": p, "casser": np.full(len(df), 0.5)},
            "haut": {"toucher": np.full(len(df), np.nan), "casser": np.full(len(df), np.nan)}}


def test_entree_c_cascade_puis_sortie_a_la_stabilisation():
    df = _marche()
    _deplacer(df, 13, 49_700)                    # contact du niveau 49 750 a la minute 13
    _deplacer(df, 15, 49_500)                    # 0,5 % au-dela du niveau
    df.loc[15:, "oi"] = 990.0                    # OI connu -1 % (pas 3) : cascade confirmee en 15,
                                                 # puis pas 4 publie en 20, OI stable
    t = simulation.simuler(df, simulation.Config("C", 15, 1), _proba(df, 10))
    c = t[t["type"] == "cascade"].iloc[0]
    assert c["sens"] == -1 and c["ts_entree"] == df["date"][16]
    assert c["prix_entree"] == pytest.approx(49_500 * (1 - P.SLIPPAGE_CASCADE))
    assert c["raison_sortie"] == "stabilisation_oi_1" and c["ts_sortie"] == df["date"][21]
    # frais : taker en entree et en sortie, ramenes au risque
    assert c["cout_r"] == pytest.approx(2 * P.TAKER / (P.STOP_SIGMAS * 0.0005 * np.sqrt(30)))


def test_pas_de_cascade_bascule_en_sweep():
    df = _marche()
    _deplacer(df, 203, 49_740)                   # contact, puis retour au-dessus du niveau
    _deplacer(df, 206, 49_900)
    t = simulation.simuler(df, simulation.Config("B", 15, 1), _proba(df, 200))
    assert list(t["type"]) == ["cascade", "sweep"]
    casc, sw = t.iloc[0], t.iloc[1]
    assert casc["raison_sortie"] == "cascade_refusee"
    assert sw["sens"] == +1 and sw["ts_entree"] == df["date"][203 + P.FENETRE_MIN + 1]


def test_limite_a_remplie_seulement_si_traversee():
    df = _marche()                               # le prix ne bouge pas : h = c + 5 > limite
    t = simulation.simuler(df, simulation.Config("A", 15, 1), _proba(df, 10))
    assert t.iloc[0]["prix_entree"] == 50_000 and t.iloc[0]["ts_entree"] == df["date"][11]
    df2 = _marche()
    df2["h"] = df2["c"]                          # le haut touche la limite sans la depasser
    t2 = simulation.simuler(df2, simulation.Config("A", 15, 1), _proba(df2, 10))
    assert t2.empty or (t2["type"] != "cascade").all()


def test_stop_touche_avant_tout():
    df = _marche()
    _deplacer(df, 12, 50_600)                    # le prix monte de 1,2 % : stop du short
    t = simulation.simuler(df, simulation.Config("A", 15, 1), _proba(df, 10))
    c = t.iloc[0]
    assert c["raison_sortie"] == "stop" and c["r"] < -1


def test_pause_apres_cinq_pertes():
    df = _marche(n=3000)
    p = np.zeros(len(df))
    for k in range(7):                           # 7 signaux, chacun perdant (stop)
        i = 10 + 60 * k
        p[i] = 0.9
        _deplacer(df, i + 2, 50_000 + 600 * (k + 1))
        _deplacer(df, i + 3, 50_000 + 600 * (k + 1))
        df.loc[i + 4:, "niveau_bas"] = df.loc[i + 4, "c"] * 0.995
    nan = np.full(len(df), np.nan)
    t = simulation.simuler(df, simulation.Config("A", 15, 1),
                           {"bas": {"toucher": p, "casser": np.full(len(df), 0.5)},
                            "haut": {"toucher": nan, "casser": nan}})
    assert len(t) == P.PAUSE_PERTES               # le 6e et le 7e tombent dans la pause de 24 h


def test_exposition_maximale():
    t = pd.DataFrame({"ts_entree": [T0, T0 + pd.Timedelta(minutes=5)],
                      "ts_sortie": [T0 + pd.Timedelta(minutes=10), T0 + pd.Timedelta(minutes=20)],
                      "notionnel": [100_000.0, 50_000.0]})
    e = simulation.exposition_max(t)
    assert e["positions_simultanees_max"] == 2 and e["exposition_max_x_capital"] == pytest.approx(1.5)


def test_option_2_seuil_sur_toucher_et_casser_par_l_esperance():
    """Jonas 05/12 : P(toucher) >= 70 % ; P(casser) ne decide que par l'esperance."""
    n = 100
    pt = np.full(n, 0.5); pt[10] = 0.75; pt[50] = 0.75; pt[80] = 0.69
    pc = np.full(n, 0.2); pc[50] = 0.6; pc[80] = 0.9
    pr = {"bas": {"toucher": pt, "casser": pc}}
    # sans esperance connue : le seuil sur P(toucher) seul (le produit 0,75 x 0,2 ne compte pas)
    assert [s[0] for s in simulation.signaux(pr, None)] == [10, 50]
    # esperance : 0,2 x 1 - 0,8 x 1 < 0 en 10 ; 0,6 x 1 - 0,4 x 1 > 0 en 50 ; 80 sous le seuil
    esp = {"gain_moyen": 1.0, "perte_moyenne": 1.0, "n": 10}
    assert simulation.signaux(pr, esp) == [(50, "bas", 0.75, 0.6)]
