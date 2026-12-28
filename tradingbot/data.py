"""Load 5-minute bars and keep the US cash session."""

from __future__ import annotations

from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ET = ZoneInfo("America/New_York")
RTH_START_MIN = 9 * 60 + 30
RTH_END_MIN = 16 * 60

DEFAULT_DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "usatech-ndx-5m-rth-2018-2026.csv.gz"


def load_bars(path: str | Path | None = None) -> pd.DataFrame:
    """Load OHLCV bars and attach Eastern-time session fields.

    Expected columns: timestamp_utc or timestamp, open, high, low, close, volume.
    Timestamps may be ISO UTC strings or Dukascopy millisecond epochs.
    """
    csv_path = Path(path) if path is not None else DEFAULT_DATA_PATH
    if not csv_path.exists():
        raise FileNotFoundError(
            f"Bar file not found: {csv_path}. Run `python -m tradingbot download` "
            "or pass --data."
        )

    frame = pd.read_csv(csv_path)
    frame = _normalize_columns(frame)
    frame = frame.sort_values("timestamp_utc").drop_duplicates("timestamp_utc")
    frame = _attach_session_fields(frame)
    frame = frame.loc[frame["is_rth"]].reset_index(drop=True)
    if frame.empty:
        raise ValueError(f"No regular-session bars in {csv_path}")
    return frame


def bars_in_years(bars: pd.DataFrame, start_year: int, end_year: int) -> pd.DataFrame:
    years = bars["session_date"].map(lambda d: d.year)
    mask = (years >= start_year) & (years <= end_year)
    return bars.loc[mask].reset_index(drop=True)


def _normalize_columns(frame: pd.DataFrame) -> pd.DataFrame:
    cols = {c.lower(): c for c in frame.columns}
    rename = {}
    for needed in ("open", "high", "low", "close"):
        if needed not in cols:
            raise ValueError(f"Missing column {needed}")
        rename[cols[needed]] = needed
    if "volume" in cols:
        rename[cols["volume"]] = "volume"
    frame = frame.rename(columns=rename)
    if "volume" not in frame.columns:
        frame["volume"] = 0.0

    if "timestamp_utc" in frame.columns:
        ts = pd.to_datetime(frame["timestamp_utc"], utc=True)
    elif "timestamp" in frame.columns:
        raw = frame["timestamp"]
        if np.issubdtype(raw.dtype, np.number) or str(raw.dtype).startswith("int"):
            ts = pd.to_datetime(raw, unit="ms", utc=True)
        else:
            ts = pd.to_datetime(raw, utc=True)
    elif "datetime" in frame.columns:
        ts = pd.to_datetime(frame["datetime"], utc=True)
    else:
        raise ValueError("Need timestamp_utc, timestamp, or datetime")

    out = frame[["open", "high", "low", "close", "volume"]].copy()
    out["timestamp_utc"] = ts
    for col in ("open", "high", "low", "close", "volume"):
        out[col] = pd.to_numeric(out[col], errors="coerce")
    if out[["open", "high", "low", "close"]].isna().any().any():
        raise ValueError("OHLC contains missing values")
    return out


def _attach_session_fields(frame: pd.DataFrame) -> pd.DataFrame:
    et = frame["timestamp_utc"].dt.tz_convert(ET)
    minutes = et.dt.hour * 60 + et.dt.minute
    out = frame.copy()
    out["timestamp_et"] = et
    out["session_date"] = et.dt.date
    out["tod_minute"] = minutes.astype(int)
    out["weekday"] = et.dt.day_of_week
    out["is_rth"] = (
        (minutes >= RTH_START_MIN)
        & (minutes < RTH_END_MIN)
        & (out["weekday"] < 5)
    )
    return out
