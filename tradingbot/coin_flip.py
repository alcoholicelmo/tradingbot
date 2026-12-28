"""Coin-flip test: same times, stops, targets, and costs; random direction."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from tradingbot.config import StrategyConfig
from tradingbot.engine import BacktestResult, market_arrays, simulate_forced_trade


@dataclass
class CoinFlipResult:
    runs: int
    bot_ending_equity: float
    bot_total_pnl: float
    runs_as_good_or_better: int
    fraction_as_good_or_better: float
    median_coin_flip_pnl: float
    best_coin_flip_pnl: float
    worst_coin_flip_pnl: float
    n_entries: int

    def summary(self) -> dict:
        return {
            "runs": self.runs,
            "n_entries": self.n_entries,
            "bot_ending_equity": round(self.bot_ending_equity, 2),
            "bot_total_pnl": round(self.bot_total_pnl, 2),
            "runs_as_good_or_better": self.runs_as_good_or_better,
            "fraction_as_good_or_better": round(self.fraction_as_good_or_better, 4),
            "median_coin_flip_pnl": round(self.median_coin_flip_pnl, 2),
            "best_coin_flip_pnl": round(self.best_coin_flip_pnl, 2),
            "worst_coin_flip_pnl": round(self.worst_coin_flip_pnl, 2),
        }


def run_coin_flip_test(
    bars: pd.DataFrame,
    config: StrategyConfig,
    bot_result: BacktestResult,
    *,
    runs: int | None = None,
    seed: int | None = None,
) -> CoinFlipResult:
    """Replace each bot entry with a coin-flip direction.

    For every bot trade, the long and short outcomes are precomputed from the
    same signal bar, with the same stop distance, target multiple, and costs.
    Each run draws an independent direction for every entry and sums the PnL.
    """
    n_runs = config.coin_flip_runs if runs is None else runs
    rng = np.random.default_rng(config.random_seed if seed is None else seed)

    long_pnls: list[float] = []
    short_pnls: list[float] = []
    market = market_arrays(bars)
    for trade in bot_result.trades:
        long_trade = simulate_forced_trade(
            bars, trade.signal_index, 1, trade.stop_distance, config, market=market
        )
        short_trade = simulate_forced_trade(
            bars, trade.signal_index, -1, trade.stop_distance, config, market=market
        )
        if long_trade is None or short_trade is None:
            continue
        long_pnls.append(long_trade.pnl)
        short_pnls.append(short_trade.pnl)

    long_arr = np.asarray(long_pnls, dtype=float)
    short_arr = np.asarray(short_pnls, dtype=float)
    n_entries = len(long_arr)
    coin_pnls = np.zeros(n_runs, dtype=float)
    if n_entries:
        flips = rng.integers(0, 2, size=(n_runs, n_entries))
        chosen = np.where(flips == 1, long_arr, short_arr)
        coin_pnls = chosen.sum(axis=1)

    bot_pnl = float(bot_result.total_pnl)
    as_good = int(np.sum(coin_pnls >= bot_pnl))
    return CoinFlipResult(
        runs=n_runs,
        bot_ending_equity=float(bot_result.ending_equity),
        bot_total_pnl=bot_pnl,
        runs_as_good_or_better=as_good,
        fraction_as_good_or_better=(as_good / n_runs) if n_runs else 0.0,
        median_coin_flip_pnl=float(np.median(coin_pnls)) if n_runs else 0.0,
        best_coin_flip_pnl=float(np.max(coin_pnls)) if n_runs else 0.0,
        worst_coin_flip_pnl=float(np.min(coin_pnls)) if n_runs else 0.0,
        n_entries=n_entries,
    )
