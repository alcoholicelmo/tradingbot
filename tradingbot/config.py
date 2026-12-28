"""Default strategy settings. All values are configurable."""

from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from typing import Any


@dataclass(frozen=True)
class StrategyConfig:
    # Moving averages on 5-minute closes. Fast must stay below slow after any perturbation.
    fast_ma: int = 9
    slow_ma: int = 21
    atr_period: int = 14

    # Regime filter
    breakout_lookback: int = 8
    tod_lookback_days: int = 14

    # Risk and exits, in index points unless noted
    atr_stop_mult: float = 1.5
    target_r_multiple: float = 2.0

    # Costs, in index points per round trip unless noted
    spread_points: float = 1.0
    slippage_points_per_side: float = 0.25
    commission_points_round_trip: float = 0.0
    cost_filter_frac: float = 0.10

    # Account
    starting_equity: float = 100_000.0
    contracts: float = 1.0
    point_value: float = 1.0

    # Validation
    coin_flip_runs: int = 1000
    sensitivity_runs: int = 100
    sensitivity_frac: float = 0.20
    random_seed: int = 42

    # Out-of-sample split
    in_sample_start_year: int = 2018
    in_sample_end_year: int = 2022
    oos_start_year: int = 2023
    oos_end_year: int = 2026

    # Kill switch: halt when drawdown reaches this multiple of the worst tested drawdown
    kill_switch_mult: float = 1.5

    def round_trip_cost_points(self) -> float:
        return (
            self.spread_points
            + (2.0 * self.slippage_points_per_side)
            + self.commission_points_round_trip
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def with_updates(self, **kwargs: Any) -> "StrategyConfig":
        return replace(self, **kwargs)


DEFAULT_CONFIG = StrategyConfig()

# Settings moved by the sensitivity test. Costs stay fixed so the test measures
# strategy fragility rather than a sudden change in the cost model.
SENSITIVITY_FIELDS = (
    "fast_ma",
    "slow_ma",
    "atr_period",
    "breakout_lookback",
    "tod_lookback_days",
    "atr_stop_mult",
    "target_r_multiple",
    "cost_filter_frac",
)

INTEGER_FIELDS = {
    "fast_ma",
    "slow_ma",
    "atr_period",
    "breakout_lookback",
    "tod_lookback_days",
}
