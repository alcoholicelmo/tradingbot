"""Download public Dukascopy USATECH 5-minute bars. No API key."""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

import pandas as pd

from tradingbot.data import DEFAULT_DATA_PATH, ET, RTH_END_MIN, RTH_START_MIN


def download_usatech(
    dest: Path | None = None,
    start: str = "2018-01-01",
    end: str = "2026-12-29",
) -> Path:
    """Fetch bid 5-minute US 100 Tech Index bars and keep the cash session."""
    dest_path = dest or DEFAULT_DATA_PATH
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        cmd = [
            "npx",
            "--yes",
            "dukascopy-node",
            "-i",
            "usatechidxusd",
            "-from",
            start,
            "-to",
            end,
            "-t",
            "m5",
            "-f",
            "csv",
            "-v",
            "-dir",
            tmp,
            "--retries",
            "5",
        ]
        subprocess.run(cmd, check=True)
        files = list(Path(tmp).glob("*.csv"))
        if not files:
            raise RuntimeError("dukascopy-node produced no CSV")
        frame = pd.read_csv(files[0])

    ts = pd.to_datetime(frame["timestamp"], unit="ms", utc=True)
    et = ts.dt.tz_convert(ET)
    minutes = et.dt.hour * 60 + et.dt.minute
    rth = (minutes >= RTH_START_MIN) & (minutes < RTH_END_MIN) & (et.dt.day_of_week < 5)
    out = pd.DataFrame(
        {
            "timestamp_utc": ts[rth].dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "open": frame.loc[rth, "open"].to_numpy(),
            "high": frame.loc[rth, "high"].to_numpy(),
            "low": frame.loc[rth, "low"].to_numpy(),
            "close": frame.loc[rth, "close"].to_numpy(),
            "volume": frame.loc[rth, "volume"].to_numpy(),
        }
    )
    out.to_csv(dest_path, index=False, compression="gzip" if dest_path.suffix == ".gz" else None)
    return dest_path
