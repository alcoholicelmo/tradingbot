"""Synthetic 5-minute cash-session bars for unit tests."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pandas as pd

ET = ZoneInfo("America/New_York")


def make_session_bars(
    session_day: date,
    opens: list[float],
    highs: list[float] | None = None,
    lows: list[float] | None = None,
    closes: list[float] | None = None,
    start_minute: int = 9 * 60 + 30,
) -> pd.DataFrame:
    n = len(opens)
    closes = closes if closes is not None else list(opens)
    highs = highs if highs is not None else [max(o, c) + 0.5 for o, c in zip(opens, closes)]
    lows = lows if lows is not None else [min(o, c) - 0.5 for o, c in zip(opens, closes)]
    rows = []
    for i in range(n):
        minute = start_minute + (5 * i)
        hour, mins = divmod(minute, 60)
        ts_et = datetime(session_day.year, session_day.month, session_day.day, hour, mins, tzinfo=ET)
        rows.append(
            {
                "timestamp_utc": ts_et.astimezone(ZoneInfo("UTC")),
                "open": opens[i],
                "high": highs[i],
                "low": lows[i],
                "close": closes[i],
                "volume": 1.0,
            }
        )
    return pd.DataFrame(rows)


def weekday_sessions(start: date, count: int) -> list[date]:
    days = []
    day = start
    while len(days) < count:
        if day.weekday() < 5:
            days.append(day)
        day += timedelta(days=1)
    return days


def quiet_history(
    n_sessions: int = 20,
    bars_per_session: int = 30,
    start: date = date(2020, 1, 2),
    base: float = 10000.0,
) -> pd.DataFrame:
    """Mild uptrend with small ranges so averages are defined and moves stay small."""
    frames = []
    price = base
    for day in weekday_sessions(start, n_sessions):
        opens = []
        closes = []
        for i in range(bars_per_session):
            opens.append(price)
            price = price + 0.4
            closes.append(price)
        highs = [max(o, c) + 8.0 for o, c in zip(opens, closes)]
        lows = [min(o, c) - 8.0 for o, c in zip(opens, closes)]
        frames.append(make_session_bars(day, opens, highs=highs, lows=lows, closes=closes))
    bars = pd.concat(frames, ignore_index=True)
    return _finalize(bars)


def with_breakout_session(
    history: pd.DataFrame,
    session_day: date,
    *,
    direction: int = 1,
    bars_per_session: int = 30,
) -> pd.DataFrame:
    """Append a session that trends with the averages and then breaks the prior 8 bars."""
    last_close = float(history["close"].iloc[-1])
    price = last_close
    opens = []
    closes = []
    highs = []
    lows = []
    for i in range(bars_per_session):
        opens.append(price)
        if i < bars_per_session - 3:
            price = price + (0.5 * direction)
        else:
            # Late-session expansion: close past the recent range and far from the open.
            price = price + (25.0 * direction)
        closes.append(price)
        highs.append(max(opens[-1], closes[-1]) + 8.0)
        lows.append(min(opens[-1], closes[-1]) - 8.0)
    extra = make_session_bars(session_day, opens, highs=highs, lows=lows, closes=closes)
    bars = pd.concat([history, extra], ignore_index=True)
    return _finalize(bars)


def _finalize(bars: pd.DataFrame) -> pd.DataFrame:
    from tradingbot.data import _attach_session_fields

    out = bars.copy()
    out["timestamp_utc"] = pd.to_datetime(out["timestamp_utc"], utc=True)
    return _attach_session_fields(out).loc[lambda d: d["is_rth"]].reset_index(drop=True)
