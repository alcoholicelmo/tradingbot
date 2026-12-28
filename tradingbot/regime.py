"""Regime filter: direction from the averages, entry from breakout plus time-of-day range."""

from __future__ import annotations

import numpy as np
import pandas as pd

from tradingbot.config import StrategyConfig
from tradingbot.indicators import atr, prior_extreme, session_open_and_move, sma, time_of_day_normal_range


def average_direction(fast: np.ndarray, slow: np.ndarray) -> np.ndarray:
    """+1 when the fast average is above the slow average, -1 when below, else 0.

    A cross of the averages is not itself an entry. This array only supplies
    the allowed direction.
    """
    direction = np.zeros(len(fast), dtype=int)
    ready = np.isfinite(fast) & np.isfinite(slow)
    direction[ready & (fast > slow)] = 1
    direction[ready & (fast < slow)] = -1
    return direction


def build_signal_frame(bars: pd.DataFrame, config: StrategyConfig) -> pd.DataFrame:
    close = bars["close"].to_numpy(dtype=float)
    high = bars["high"].to_numpy(dtype=float)
    low = bars["low"].to_numpy(dtype=float)

    fast = sma(close, config.fast_ma)
    slow = sma(close, config.slow_ma)
    direction = average_direction(fast, slow)
    prior_high = prior_extreme(high, config.breakout_lookback, "high")
    prior_low = prior_extreme(low, config.breakout_lookback, "low")
    session_open, move = session_open_and_move(bars)
    normal = time_of_day_normal_range(bars, config.tod_lookback_days)
    atr_values = atr(high, low, close, config.atr_period)

    broke_up = np.isfinite(prior_high) & (close > prior_high)
    broke_down = np.isfinite(prior_low) & (close < prior_low)
    outside_normal = np.isfinite(normal) & (move > normal)

    long_signal = (direction == 1) & broke_up & outside_normal
    short_signal = (direction == -1) & broke_down & outside_normal
    signal = np.zeros(len(bars), dtype=int)
    signal[long_signal] = 1
    signal[short_signal] = -1

    # Last bar of each session cannot open a new trade: the fill is the next open.
    last_of_session = bars["session_date"].ne(bars["session_date"].shift(-1)).to_numpy()
    signal[last_of_session] = 0

    out = bars.copy()
    out["sma_fast"] = fast
    out["sma_slow"] = slow
    out["direction"] = direction
    out["prior_high"] = prior_high
    out["prior_low"] = prior_low
    out["session_open"] = session_open
    out["move_from_open"] = move
    out["tod_normal_range"] = normal
    out["atr"] = atr_values
    out["broke_up"] = broke_up
    out["broke_down"] = broke_down
    out["outside_normal"] = outside_normal
    out["signal"] = signal
    return out


def regime_allows_entry(
    *,
    direction: int,
    close: float,
    prior_high: float,
    prior_low: float,
    move_from_open: float,
    tod_normal_range: float,
) -> int:
    """Return +1, -1, or 0 for a single bar. Used by tests and the paper loop."""
    if not np.isfinite(tod_normal_range) or move_from_open <= tod_normal_range:
        return 0
    if direction == 1 and np.isfinite(prior_high) and close > prior_high:
        return 1
    if direction == -1 and np.isfinite(prior_low) and close < prior_low:
        return -1
    return 0
