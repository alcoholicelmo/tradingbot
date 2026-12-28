"""Sensitivity test: jitter every strategy setting by up to 20% and keep the worst run."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from tradingbot.config import INTEGER_FIELDS, SENSITIVITY_FIELDS, StrategyConfig
from tradingbot.engine import BacktestResult, run_backtest


@dataclass
class SensitivityResult:
    runs: int
    base_ending_equity: float
    worst_ending_equity: float
    worst_total_pnl: float
    worst_max_drawdown: float
    worst_trades: int
    worst_config: dict[str, Any]
    best_ending_equity: float

    def summary(self) -> dict[str, Any]:
        return {
            "runs": self.runs,
            "base_ending_equity": round(self.base_ending_equity, 2),
            "worst_ending_equity": round(self.worst_ending_equity, 2),
            "worst_total_pnl": round(self.worst_total_pnl, 2),
            "worst_max_drawdown": round(self.worst_max_drawdown, 2),
            "worst_trades": self.worst_trades,
            "best_ending_equity": round(self.best_ending_equity, 2),
            "worst_config": self.worst_config,
        }


def perturb_config(config: StrategyConfig, rng: np.random.Generator, frac: float) -> StrategyConfig:
    updates: dict[str, Any] = {}
    for field in SENSITIVITY_FIELDS:
        value = getattr(config, field)
        factor = 1.0 + float(rng.uniform(-frac, frac))
        new_value = value * factor
        if field in INTEGER_FIELDS:
            new_value = int(max(2, round(new_value)))
        else:
            new_value = float(max(1e-6, new_value))
        updates[field] = new_value

    fast = int(updates["fast_ma"])
    slow = int(updates["slow_ma"])
    if fast >= slow:
        slow = fast + 1
        updates["slow_ma"] = slow
    return config.with_updates(**updates)


def run_sensitivity_test(
    bars: pd.DataFrame,
    config: StrategyConfig,
    base_result: BacktestResult | None = None,
    *,
    runs: int | None = None,
    seed: int | None = None,
) -> SensitivityResult:
    n_runs = config.sensitivity_runs if runs is None else runs
    rng = np.random.default_rng(config.random_seed if seed is None else seed)
    if base_result is None:
        base_result = run_backtest(bars, config)

    worst: BacktestResult | None = None
    worst_cfg = config
    best_equity = float("-inf")
    for _ in range(n_runs):
        trial_cfg = perturb_config(config, rng, config.sensitivity_frac)
        trial = run_backtest(bars, trial_cfg)
        if trial.ending_equity > best_equity:
            best_equity = trial.ending_equity
        if worst is None or trial.ending_equity < worst.ending_equity:
            worst = trial
            worst_cfg = trial_cfg

    assert worst is not None
    return SensitivityResult(
        runs=n_runs,
        base_ending_equity=base_result.ending_equity,
        worst_ending_equity=worst.ending_equity,
        worst_total_pnl=worst.total_pnl,
        worst_max_drawdown=worst.max_drawdown,
        worst_trades=len(worst.trades),
        worst_config={field: getattr(worst_cfg, field) for field in SENSITIVITY_FIELDS},
        best_ending_equity=best_equity,
    )
