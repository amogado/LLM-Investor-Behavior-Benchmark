"""Le latent (`unrealized_pnl`) doit refléter le prix du jour, pas celui de la
veille.

`update_market_value_columns` rafraîchit `market_price` / `market_value` avec la
clôture du jour ; le latent doit être calculé sur cette valeur fraîche. Le lire
sur la valeur encore en mémoire (celle du run précédent) décale le latent d'une
journée — et le rend absurde le lendemain d'un trade, puisque la valeur de la
veille porte l'ancien nombre de parts alors que le coût de base porte le
nouveau.
"""

import datetime as dt

import pandas as pd
import pytest

from libb.core.processing import Processing
from libb.other.config_setup import verifiy_config, set_config


RUN_DATE = dt.date(2026, 8, 6)


@pytest.fixture(autouse=True)
def default_config():
    set_config(verifiy_config(None))


def make_processing(portfolio: pd.DataFrame) -> Processing:
    """Instance minimale : `update_market_value_columns` ne touche que
    `self.portfolio` et `self.run_date`."""
    processing = Processing.__new__(Processing)
    processing.portfolio = portfolio
    processing.run_date = RUN_DATE
    return processing


@pytest.fixture
def close_price(monkeypatch):
    def set_close(price: float):
        monkeypatch.setattr(
            "libb.core.processing.download_data_on_given_date",
            lambda ticker, run_date: {"Close": price},
        )

    return set_close


def test_latent_uses_todays_price_not_yesterdays(close_price):
    """QQQ, nombre de parts inchangé : le latent doit suivre la clôture du jour.

    Cas réel du 2026-08-06 sur le profil equities — le ledger portait +84,94,
    soit le latent calculé sur la valeur du 05/08 (2151,90).
    """
    portfolio = pd.DataFrame([{
        "ticker": "QQQ",
        "shares": 3,
        "cost_basis": 2066.97,
        "market_price": 717.30,    # clôture du 05/08
        "market_value": 2151.90,   # valeur du 05/08, encore en mémoire
        "unrealized_pnl": 104.58,
    }])
    close_price(714.65)  # clôture du 06/08

    make_processing(portfolio).update_market_value_columns()

    assert portfolio.at[0, "market_value"] == 2143.95
    assert portfolio.at[0, "unrealized_pnl"] == 76.98


def test_latent_after_a_trade_uses_matching_shares(close_price):
    """BTC-USD, lendemain d'un achat : valeur et coût de base doivent porter le
    même nombre de parts.

    Cas réel du 2026-08-06 sur le profil crypto — l'achat a porté la position de
    0,03 à 0,038 BTC, et le ledger a écrit -499,33 (soit la valeur de la veille,
    sur 0,03 BTC, opposée au coût de base du jour, sur 0,038 BTC) alors que le
    cours était au-dessus du prix de revient.
    """
    portfolio = pd.DataFrame([{
        "ticker": "BTC-USD",
        "shares": 0.038,
        "cost_basis": 2439.29,
        "market_price": 64665.23,  # clôture du 05/08
        "market_value": 1939.96,   # valeur du 05/08, sur 0,03 BTC
        "unrealized_pnl": 1.75,
    }])
    close_price(64323.61)  # clôture du 06/08

    make_processing(portfolio).update_market_value_columns()

    assert portfolio.at[0, "market_value"] == 2444.30
    assert portfolio.at[0, "unrealized_pnl"] == 5.01
    assert portfolio.at[0, "unrealized_pnl"] > 0, (
        "cours au-dessus du prix de revient : le latent ne peut pas être négatif"
    )


def test_latent_on_the_first_day_of_a_position(close_price):
    """Position ouverte le jour même : `market_value` n'a pas encore de valeur
    de la veille, le latent doit valoir la variation du jour, pas zéro."""
    portfolio = pd.DataFrame([{
        "ticker": "SHY",
        "shares": 30,
        "cost_basis": 2461.56,
        "market_price": float("nan"),
        "market_value": float("nan"),
        "unrealized_pnl": float("nan"),
    }])
    close_price(81.80)

    make_processing(portfolio).update_market_value_columns()

    assert portfolio.at[0, "market_value"] == 2454.00
    assert portfolio.at[0, "unrealized_pnl"] == -7.56
