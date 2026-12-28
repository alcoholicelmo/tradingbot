"""Vectorized indicators for the 5-minute strategy."""

from __future__ import annotations

import numpy as np
import pandas as pd


def sma(values: np.ndarray, length: int) -> np.ndarray:
    series = pd.Series(values, dtype=float)
    return series.rolling(length, min_periods=length).mean().to_numpy()


def atr(high: np.ndarray, low: np.ndarray, close: np.ndarray, period: int) -> np.ndarray:
    prev_close = np.roll(close, 1)
    prev_close[0] = close[0]
    tr = np.maximum(high - low, np.maximum(np.abs(high - prev_close), np.abs(low - prev_close)))
    return pd.Series(tr).rolling(period, min_periods=period).mean().to_numpy()


def prior_extreme(values: np.ndarray, lookback: int, kind: str) -> np.ndarray:
    """Max high or min low of the previous `lookback` bars, excluding the current bar."""
    series = pd.Series(values, dtype=float).shift(1)
    if kind == "high":
        return series.rolling(lookback, min_periods=lookback).max().to_numpy()
    if kind == "low":
        return series.rolling(lookback, min_periods=lookback).min().to_numpy()
    raise ValueError(kind)


def session_open_and_move(bars: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    session_open = bars.groupby("session_date", sort=False)["open"].transform("first").to_numpy()
    move = np.abs(bars["close"].to_numpy() - session_open)
    return session_open, move


def time_of_day_normal_range(bars: pd.DataFrame, lookback_days: int) -> np.ndarray:
    """Average absolute move from the session open at this clock minute over prior sessions.

    The current session is excluded. A bar is NaN until `lookback_days` prior
    sessions exist for that minute.
    """
    _, move = session_open_and_move(bars)
    work = pd.DataFrame(
        {
            "session_date": bars["session_date"].to_numpy(),
            "tod_minute": bars["tod_minute"].to_numpy(),
            "move": move,
            "row": np.arange(len(bars)),
        }
    )
    sessions = list(pd.unique(work["session_date"]))
    session_index = {day: i for i, day in enumerate(sessions)}
    work["session_i"] = work["session_date"].map(session_index)

    normal = np.full(len(bars), np.nan)
    for _, group in work.groupby("tod_minute", sort=False):
        group = group.sort_values("session_i")
        moves = group["move"].to_numpy()
        rows = group["row"].to_numpy()
        if len(moves) <= lookback_days:
            continue
        rolled = (
            pd.Series(moves)
            .shift(1)
            .rolling(lookback_days, min_periods=lookback_days)
            .mean()
            .to_numpy()
        )
        normal[rows] = rolled
    return normal
