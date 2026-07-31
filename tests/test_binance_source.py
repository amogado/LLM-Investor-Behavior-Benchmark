"""Source Binance pour les paires crypto *-USD : comble les trous des
séries Yahoo (ex. bougie BTC-USD du 2026-07-30, jamais publiée par Yahoo)."""

import pandas as pd
import pytest

from libb.other.config_setup import verifiy_config, set_config


def setup_module(module):
    set_config(verifiy_config({"market_calendar": "24/7", "price_decimals": 8}))


def test_binance_serves_the_yahoo_gap():
    # Le trou constaté le 31/07 : Yahoo n'a pas la bougie BTC du 30/07.
    # Binance doit la servir via le pipeline standard multi-sources.
    from libb.execution.get_market_data import download_data_on_given_range

    data = download_data_on_given_range("BTC-USD", "2026-07-30", "2026-07-30")
    closes = data["Close"]
    assert pd.Timestamp("2026-07-30") in closes.index
    assert float(closes.loc["2026-07-30"]) > 1000  # un prix BTC plausible


def test_binance_range_and_schema():
    from libb.execution.get_market_data import download_binance_data

    data = download_binance_data("ETH-USD", "2026-07-25", "2026-07-28")
    for key in ("Low", "High", "Close", "Open", "Volume"):
        assert key in data and len(data[key]) == 4
    assert data["Ticker"] == "ETH-USD"
    assert (data["Low"] <= data["High"]).all()


def test_binance_rejects_non_crypto_fast():
    # Les tickers actions ne doivent pas générer d'appel réseau Binance :
    # échec immédiat pour laisser la main à yfinance.
    from libb.execution.get_market_data import download_binance_data

    with pytest.raises(ValueError):
        download_binance_data("TLT", "2026-07-25", "2026-07-28")
