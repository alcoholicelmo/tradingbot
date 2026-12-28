from datetime import date

from tradingbot.config import StrategyConfig
from tradingbot.engine import run_backtest
from tradingbot.kill_switch import KillSwitch
from tests.helpers import quiet_history, weekday_sessions, with_breakout_session


def _trade_bars():
    history = quiet_history(n_sessions=22, bars_per_session=30)
    next_day = weekday_sessions(date(2020, 2, 3), 1)[0]
    return with_breakout_session(history, next_day, direction=1, bars_per_session=30)


def test_engine_skips_trade_when_costs_exceed_stop_fraction():
    bars = _trade_bars()
    cheap = StrategyConfig(spread_points=0.1, slippage_points_per_side=0.0, atr_stop_mult=1.5)
    expensive = StrategyConfig(
        spread_points=50.0,
        slippage_points_per_side=10.0,
        commission_points_round_trip=10.0,
        atr_stop_mult=1.5,
        cost_filter_frac=0.10,
    )
    cheap_result = run_backtest(bars, cheap)
    expensive_result = run_backtest(bars, expensive)
    assert cheap_result.trades
    assert expensive_result.n_skipped_cost >= 1
    assert len(expensive_result.trades) == 0


def test_engine_kill_switch_flattens_and_stops():
    bars = _trade_bars()
    config = StrategyConfig()
    kill = KillSwitch(worst_tested_drawdown=100.0, starting_equity=config.starting_equity)
    kill.state.halted = True
    kill.state.halt_reason = "pre-halted for test"
    result = run_backtest(bars, config, kill_switch=kill)
    assert result.halted is True
    assert result.trades == []
    assert kill.halted is True
    kill.restart(config.starting_equity)
    resumed = run_backtest(bars, config, kill_switch=kill)
    assert kill.halted is False
    assert resumed.trades
