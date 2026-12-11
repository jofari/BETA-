"""Le calcul pente/R2 du script d'etude donne la bonne reponse sur des cas connus."""

import numpy as np
import pandas as pd

from apprentissage.trend_regression import changements_de_signe, pente_et_r2


def _serie(valeurs):
    idx = pd.date_range("2024-01-01", periods=len(valeurs), freq="D", tz="UTC")
    return pd.Series(valeurs, index=idx, dtype=float)


def test_croissance_parfaite_de_1_pct():
    # +1 % par jour exactement : la droite du log colle parfaitement.
    prix = _serie(100 * 1.01 ** np.arange(50))
    res = pente_et_r2(prix, 20).dropna()
    assert np.allclose(res["pente_20_pct"], 1.0)
    assert np.allclose(res["r2_20"], 1.0)


def test_zero_look_ahead():
    # Couper la serie a t ne change rien aux valeurs avant t (epreuve de causalite de BETA).
    prix = _serie(100 + np.random.default_rng(0).normal(0, 1, 200).cumsum())
    complet = pente_et_r2(prix, 20)
    coupe = pente_et_r2(prix.iloc[:120], 20)
    pd.testing.assert_frame_equal(complet.iloc[:120], coupe)


def test_changements_de_signe():
    assert changements_de_signe(pd.Series([1.0, 2.0, -1.0, -3.0, 0.5])) == 2
