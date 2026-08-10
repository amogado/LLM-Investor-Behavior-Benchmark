"""Les frais de courtage doivent être déduits AVANT l'écriture de la ligne du
jour dans `portfolio_history`.

LIBB ne modélise pas les commissions : la couche appelante les facture. Tant
qu'elle ne peut le faire qu'après `process_portfolio()`, la ligne du jour d'un
fill porte un `cash` (et donc un `equity`) surévalué du montant exact des frais,
et ne se corrige que le lendemain. Conséquence : `overall_return_pct` gonflé les
jours de fill, et `daily_return_pct` faux deux fois — trop haut le jour J, trop
bas le lendemain.

`Processing` accepte donc un `cost_model` optionnel, appelé une fois les fills
exécutés et la valorisation rafraîchie, juste avant l'écriture de l'historique.
"""

import datetime as dt

import pandas as pd
import pytest

from libb.core.processing import Processing
from libb.other.config_setup import verifiy_config, set_config


RUN_DATE = dt.date(2026, 8, 3)
HEADER = "date,equity,cash,positions_value,daily_return_pct,overall_return_pct\n"
VEILLE = "2026-07-31,9967.19,9967.19,0.0,-0.02,-0.33\n"


@pytest.fixture(autouse=True)
def default_config():
    set_config(verifiy_config(None))


def make_processing(tmp_path, cash, cost_model=None):
    """Instance minimale, étapes amont neutralisées : le test ne porte que sur
    l'ordre « facturation des frais » / « écriture de l'historique »."""
    path = tmp_path / "portfolio_history.csv"
    path.write_text(HEADER + VEILLE)

    processing = Processing.__new__(Processing)
    processing.run_date = RUN_DATE
    processing.cash = cash
    processing.STARTING_CASH = 10000.0
    processing.portfolio = pd.DataFrame([{
        "ticker": "QQQ",
        "shares": 3,
        "buy_price": 700.07,
        "cost_basis": 2100.21,
        "stop_loss": 0.0,
        "market_price": 700.07,
        "market_value": 2100.21,
    }])
    processing.portfolio_history = pd.read_csv(path)
    processing._portfolio_history_path = path
    processing._model_path = tmp_path
    if cost_model is not None:
        processing.cost_model = cost_model

    processing._process_orders = lambda pending: pending
    processing._check_stoplosses = lambda: None
    processing._update_portfolio_market_data = lambda: None
    processing._append_position_history = lambda: None
    return processing, path


def last_row(path) -> pd.Series:
    return pd.read_csv(path).iloc[-1]


def test_fees_are_deducted_before_the_history_row_is_written(tmp_path):
    """Cas réel du 2026-08-03 sur le profil equities.

    Achat de 3 QQQ, commission de 1,00 $ (`commissions.json`). Le ledger porte
    `cash=7899.16` / `equity=9999.37`, soit 1,00 $ de trop : la ligne du 04/08
    retombe à 7898,16 sans qu'aucun mouvement n'ait eu lieu entre-temps.
    """
    processing, path = make_processing(tmp_path, cash=7899.16, cost_model=lambda: 1.00)

    processing.processing({"orders": []})

    row = last_row(path)
    assert row["cash"] == 7898.16
    assert row["equity"] == 9998.37, "equity doit être nette des frais du jour"


def test_returns_are_computed_on_the_net_equity(tmp_path):
    """Les deux rendements découlent de l'equity : ils doivent porter le net.

    Sur la même journée, le ledger affiche +0,32 % / -0,01 % ; nets de frais,
    c'est +0,31 % / -0,02 %.
    """
    processing, path = make_processing(tmp_path, cash=7899.16, cost_model=lambda: 1.00)

    processing.processing({"orders": []})

    row = last_row(path)
    assert row["daily_return_pct"] == 0.31
    assert row["overall_return_pct"] == -0.02


def test_cost_model_is_called_once_per_run(tmp_path):
    """Le ledger de commissions est append-only : facturer deux fois le même
    fill décalerait le cash de façon permanente."""
    calls = []
    processing, _ = make_processing(
        tmp_path, cash=7899.16, cost_model=lambda: calls.append(1) or 1.00
    )

    processing.processing({"orders": []})

    assert len(calls) == 1


def test_no_cost_model_leaves_the_row_untouched(tmp_path):
    """LIBB en amont (upstream) n'a pas de couche de frais : sans `cost_model`,
    le comportement doit être strictement inchangé."""
    processing, path = make_processing(tmp_path, cash=7899.16)

    processing.processing({"orders": []})

    row = last_row(path)
    assert row["cash"] == 7899.16
    assert row["equity"] == 9999.37


def test_zero_fee_day_leaves_the_row_untouched(tmp_path):
    """Journée sans fill : le modèle de coût renvoie 0, rien ne bouge."""
    processing, path = make_processing(tmp_path, cash=7899.16, cost_model=lambda: 0.0)

    processing.processing({"orders": []})

    row = last_row(path)
    assert row["cash"] == 7899.16
    assert row["equity"] == 9999.37
