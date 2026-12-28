"""Trading-cost helpers used by the cost filter and the fill model."""

from __future__ import annotations

from tradingbot.config import StrategyConfig


def round_trip_cost_points(config: StrategyConfig) -> float:
    """Spread + both-side slippage + round-trip commission, in index points."""
    return config.round_trip_cost_points()


def cost_filter_allows(stop_distance: float, config: StrategyConfig) -> bool:
    """Skip the trade when round-trip costs exceed 10% of the stop distance.

    The threshold is `config.cost_filter_frac` (default 0.10). A non-positive
    stop distance cannot support a trade.
    """
    if stop_distance <= 0:
        return False
    return round_trip_cost_points(config) <= (config.cost_filter_frac * stop_distance)


def entry_fill_price(raw_price: float, direction: int, config: StrategyConfig) -> float:
    """Worsen the fill by half the spread plus one side of slippage."""
    adverse = (config.spread_points / 2.0) + config.slippage_points_per_side
    return raw_price + (adverse * direction)


def exit_fill_price(raw_price: float, direction: int, config: StrategyConfig) -> float:
    """Worsen the exit by half the spread plus one side of slippage."""
    adverse = (config.spread_points / 2.0) + config.slippage_points_per_side
    return raw_price - (adverse * direction)
