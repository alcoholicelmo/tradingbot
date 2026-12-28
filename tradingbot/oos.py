"""Out-of-sample test: fit on one set of years, then run once on unseen years."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import product
from typing import Any

import pandas as pd

from tradingbot.config import StrategyConfig
from tradingbot.data import bars_in_years
from tradingbot.engine import BacktestResult, run_backtest


# Small grid. The winner is chosen on in-sample ending equity only.
FIT_GRID = {
    "fast_ma": (8, 9, 12),
    "slow_ma": (21, 26, 34),
    "atr_stop_mult": (1.2, 1.5, 1.8),
    "target_r_multiple": (1.5, 2.0, 2.5),
}


@dataclass
class OutOfSampleResult:
    fitted_config: dict[str, Any]
    in_sample: dict[str, Any]
    out_of_sample: dict[str, Any]
    in_sample_years: tuple[int, int]
    oos_years: tuple[int, int]
    grid_size: int

    def summary(self) -> dict[str, Any]:
        return {
            "in_sample_years": list(self.in_sample_years),
            "oos_years": list(self.oos_years),
            "grid_size": self.grid_size,
            "fitted_config": self.fitted_config,
            "in_sample": self.in_sample,
            "out_of_sample": self.out_of_sample,
        }


def fit_on_in_sample(bars: pd.DataFrame, config: StrategyConfig) -> tuple[StrategyConfig, BacktestResult, int]:
    is_bars = bars_in_years(bars, config.in_sample_start_year, config.in_sample_end_year)
    if is_bars.empty:
        raise ValueError("No in-sample bars for the configured years")

    best_cfg = config
    best_result: BacktestResult | None = None
    grid_size = 0
    for fast, slow, stop_mult, target_r in product(
        FIT_GRID["fast_ma"],
        FIT_GRID["slow_ma"],
        FIT_GRID["atr_stop_mult"],
        FIT_GRID["target_r_multiple"],
    ):
        if fast >= slow:
            continue
        grid_size += 1
        trial_cfg = config.with_updates(
            fast_ma=fast,
            slow_ma=slow,
            atr_stop_mult=stop_mult,
            target_r_multiple=target_r,
        )
        trial = run_backtest(is_bars, trial_cfg)
        if best_result is None or _better(trial, best_result):
            best_result = trial
            best_cfg = trial_cfg

    assert best_result is not None
    return best_cfg, best_result, grid_size


def run_out_of_sample_test(bars: pd.DataFrame, config: StrategyConfig) -> OutOfSampleResult:
    fitted_cfg, is_result, grid_size = fit_on_in_sample(bars, config)

    # Warm up indicators with in-sample history, but only take OOS trades.
    oos_and_warmup = bars_in_years(bars, config.in_sample_start_year, config.oos_end_year)
    oos_result = run_backtest(
        oos_and_warmup,
        fitted_cfg,
        trade_start_year=config.oos_start_year,
        trade_end_year=config.oos_end_year,
    )
    return OutOfSampleResult(
        fitted_config={
            "fast_ma": fitted_cfg.fast_ma,
            "slow_ma": fitted_cfg.slow_ma,
            "atr_stop_mult": fitted_cfg.atr_stop_mult,
            "target_r_multiple": fitted_cfg.target_r_multiple,
        },
        in_sample=is_result.summary(),
        out_of_sample=oos_result.summary(),
        in_sample_years=(config.in_sample_start_year, config.in_sample_end_year),
        oos_years=(config.oos_start_year, config.oos_end_year),
        grid_size=grid_size,
    )


def _better(candidate: BacktestResult, incumbent: BacktestResult) -> bool:
    if candidate.ending_equity != incumbent.ending_equity:
        return candidate.ending_equity > incumbent.ending_equity
    return candidate.max_drawdown < incumbent.max_drawdown
