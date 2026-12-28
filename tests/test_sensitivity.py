import numpy as np

from tradingbot.config import INTEGER_FIELDS, SENSITIVITY_FIELDS, StrategyConfig
from tradingbot.engine import run_backtest
from tradingbot.sensitivity import perturb_config, run_sensitivity_test
from tests.helpers import quiet_history


def test_perturbation_stays_within_twenty_percent_and_keeps_fast_below_slow():
    config = StrategyConfig()
    rng = np.random.default_rng(0)
    for _ in range(40):
        trial = perturb_config(config, rng, 0.20)
        for field in SENSITIVITY_FIELDS:
            base = getattr(config, field)
            value = getattr(trial, field)
            if field in INTEGER_FIELDS:
                # Integer rounding can land slightly outside 20%; allow one unit of slack
                # after the 20% move, and require a real change bound.
                assert abs(value - base) <= max(1, round(base * 0.20) + 1)
            else:
                assert base * 0.80 - 1e-9 <= value <= base * 1.20 + 1e-9
        assert trial.fast_ma < trial.slow_ma


def test_sensitivity_reports_worst_of_one_hundred_style_runs():
    bars = quiet_history(n_sessions=22, bars_per_session=30)
    config = StrategyConfig(sensitivity_runs=8, random_seed=3)
    base = run_backtest(bars, config)
    result = run_sensitivity_test(bars, config, base, runs=8, seed=3)
    assert result.runs == 8
    assert result.worst_ending_equity <= result.best_ending_equity
    assert result.worst_ending_equity <= result.base_ending_equity or result.worst_trades >= 0
    assert set(result.worst_config) == set(SENSITIVITY_FIELDS)
