from tradingbot.config import StrategyConfig
from tradingbot.costs import cost_filter_allows, round_trip_cost_points


def test_round_trip_cost_adds_spread_commission_and_slippage():
    config = StrategyConfig(
        spread_points=1.0,
        slippage_points_per_side=0.25,
        commission_points_round_trip=0.5,
    )
    assert round_trip_cost_points(config) == 2.0


def test_cost_filter_skips_when_costs_exceed_ten_percent_of_stop():
    config = StrategyConfig(
        spread_points=1.0,
        slippage_points_per_side=0.25,
        commission_points_round_trip=0.0,
        cost_filter_frac=0.10,
    )
    # Round-trip cost is 1.5 points. 10% of a 10-point stop is 1.0, so skip.
    assert cost_filter_allows(10.0, config) is False
    # 10% of a 20-point stop is 2.0, so 1.5 is allowed.
    assert cost_filter_allows(20.0, config) is True


def test_cost_filter_rejects_non_positive_stop():
    assert cost_filter_allows(0.0, StrategyConfig()) is False
    assert cost_filter_allows(-1.0, StrategyConfig()) is False
