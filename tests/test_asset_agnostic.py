"""Tests du découplage classe d'actifs : calendrier, parts fractionnées,
précision des prix, benchmark. Les défauts doivent reproduire à l'identique
le comportement historique (actions US / NYSE)."""

import datetime as dt

import pytest

from libb.other.config_setup import verifiy_config, set_config


NYSE_FRIDAY = dt.date(2026, 7, 24)
NYSE_SATURDAY = dt.date(2026, 7, 25)


def use_config(overrides=None):
    config = verifiy_config(overrides)
    set_config(config)
    return config


# --- Défauts : comportement historique inchangé -------------------------------

def test_default_config_is_us_equity_profile():
    config = use_config(None)
    assert config["market_calendar"] == "NYSE"
    assert config["fractional_shares"] is False
    assert config["price_decimals"] == 2
    assert config["benchmark_ticker"] == "^SPX"


def test_default_calendar_matches_nyse():
    use_config(None)
    from libb.execution.utils import is_market_open, is_nyse_open

    assert is_market_open(NYSE_FRIDAY) is True
    assert is_market_open(NYSE_SATURDAY) is False
    # L'ancien nom doit rester importable et donner la même réponse.
    assert is_nyse_open(NYSE_FRIDAY) is True
    assert is_nyse_open(NYSE_SATURDAY) is False


def test_default_shares_are_integer():
    use_config(None)
    from libb.execution.utils import coerce_shares

    assert coerce_shares("16") == 16
    assert isinstance(coerce_shares("16"), int)
    assert coerce_shares(9.7) == 9  # tronqué comme int() historique


# --- Profil 24/7 (crypto) -----------------------------------------------------

def test_24_7_calendar_always_open():
    use_config({"market_calendar": "24/7"})
    from libb.execution.utils import is_market_open

    assert is_market_open(NYSE_SATURDAY) is True
    assert is_market_open(dt.date(2026, 12, 25)) is True


def test_fractional_shares_preserved():
    use_config({"fractional_shares": True})
    from libb.execution.utils import coerce_shares

    assert coerce_shares("0.0421") == pytest.approx(0.0421)
    assert coerce_shares(9.7) == pytest.approx(9.7)


def test_price_decimals_configurable():
    config = use_config({"price_decimals": 8})
    assert config["price_decimals"] == 8


# --- Autres calendriers pandas_market_calendars -------------------------------

def test_cme_calendar_resolves():
    use_config({"market_calendar": "CME_Equity"})
    from libb.execution.utils import is_market_open

    # Samedi fermé aussi sur le CME
    assert is_market_open(NYSE_SATURDAY) is False


def test_invalid_calendar_rejected_at_config_time():
    with pytest.raises(Exception):
        use_config({"market_calendar": "NOT_A_MARKET"})
