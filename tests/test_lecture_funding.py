"""Le repli du funding sur les feathers d'ARIT lit le format brut de freqtrade (10/12/2026)."""

from __future__ import annotations

import pandas as pd

from beta import config
from beta.lake import lecture


def test_le_funding_au_format_freqtrade_est_lu(tmp_path, monkeypatch):
    chemin = tmp_path / "BTC_USDT_USDT-1h-funding_rate.feather"
    pd.DataFrame({"date": pd.to_datetime(["2024-01-01 08:00", "2024-01-01 00:00"], utc=True),
                  "open": [0.0002, 0.0001], "high": 0.0, "low": 0.0, "close": 0.0,
                  "volume": 0.0}).to_feather(chemin)
    monkeypatch.setattr(config, "chemin_feather_funding", lambda slug: chemin)
    df = lecture.funding("BTC")
    assert df.columns.tolist() == ["date", "funding_rate"]
    assert df["funding_rate"].tolist() == [0.0001, 0.0002]          # trie par date
