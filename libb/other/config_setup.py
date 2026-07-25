_CONFIG_TYPES = {
    "risk_free_rate": (float, int),
    "trading_days_per_year": int,
    "starting_cash": (float, int),
    "slippage_pct_per_trade": (float, int),
    "locked": bool,
    "market_calendar": str,
    "fractional_shares": bool,
    "price_decimals": int,
    "benchmark_ticker": str,
}

_DEFAULT_CONFIG = {
    "risk_free_rate": 0.045,
    "trading_days_per_year": 252,
    "starting_cash": 10_000,
    "slippage_pct_per_trade": 0.0,
    "locked": True,
    # Asset-class profile. Defaults reproduce the historical US-equity behavior.
    # market_calendar: any pandas_market_calendars name (e.g. "NYSE", "CME_Equity"),
    # or "24/7" for markets that never close (crypto).
    "market_calendar": "NYSE",
    "fractional_shares": False,
    "price_decimals": 2,
    "benchmark_ticker": "^SPX",
}

ALWAYS_OPEN_CALENDAR = "24/7"


def _validate_market_calendar(name: str) -> None:
    if name == ALWAYS_OPEN_CALENDAR:
        return
    import pandas_market_calendars as mcal

    if name not in mcal.get_calendar_names():
        raise ValueError(
            f"Unknown market_calendar {name!r}. Use one of "
            f"pandas_market_calendars' names or {ALWAYS_OPEN_CALENDAR!r}."
        )


def _is_valid_type(key: str, value) -> bool:
    return isinstance(value, _CONFIG_TYPES[key])

def verifiy_config(config: dict | None) -> dict:
    if config is None:
        return _DEFAULT_CONFIG.copy()

    verified = {}
    for key, default_value in _DEFAULT_CONFIG.items():
        custom_value = config.get(key)
        if custom_value is not None and _is_valid_type(key, custom_value):
            verified[key] = custom_value
        else:
            verified[key] = default_value

    _validate_market_calendar(verified["market_calendar"])
    return verified

_active_config = {}

def get_config():
    return _active_config

def set_config(config):
    global _active_config
    _active_config = config
