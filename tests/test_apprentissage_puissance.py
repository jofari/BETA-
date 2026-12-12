"""Le calcul de puissance : chute, Sharpe et tirage par blocs sur des cas connus."""

import numpy as np

from apprentissage.puissance_holdout import sharpe_et_chute, tirer_jours


def test_chute_compte_le_capital_de_depart():
    _, chute = sharpe_et_chute(np.array([-0.5, 0.1]))
    assert np.isclose(chute, -0.5)


def test_tirage_par_blocs():
    i = tirer_jours(100, 5000, 30, np.random.default_rng(0))
    assert len(i) == 5000 and i.min() >= 0 and i.max() < 100
    # bloc moyen de 30 : environ 29 jours sur 30 suivent leur voisin
    assert (np.diff(i) % 100 == 1).mean() > 0.94
