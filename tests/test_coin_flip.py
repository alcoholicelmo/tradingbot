from datetime import date

from tradingbot.coin_flip import run_coin_flip_test
from tradingbot.config import StrategyConfig
from tradingbot.engine import run_backtest, simulate_forced_trade
from tests.helpers import quiet_history, weekday_sessions, with_breakout_session


def _bars_with_trades():
    history = quiet_history(n_sessions=22, bars_per_session=30)
    next_day = weekday_sessions(date(2020, 2, 3), 1)[0]
    return with_breakout_session(history, next_day, direction=1, bars_per_session=30)


def test_coin_flip_uses_same_entries_stops_and_costs():
    bars = _bars_with_trades()
    config = StrategyConfig(coin_flip_runs=50, random_seed=7)
    bot = run_backtest(bars, config)
    assert bot.trades, "fixture should produce at least one bot trade"
    trade = bot.trades[0]
    long_trade = simulate_forced_trade(bars, trade.signal_index, 1, trade.stop_distance, config)
    short_trade = simulate_forced_trade(bars, trade.signal_index, -1, trade.stop_distance, config)
    assert long_trade is not None and short_trade is not None
    assert long_trade.signal_index == trade.signal_index
    assert short_trade.signal_index == trade.signal_index
    assert long_trade.stop_distance == trade.stop_distance
    assert short_trade.stop_distance == trade.stop_distance

    result = run_coin_flip_test(bars, config, bot, runs=50, seed=7)
    assert result.runs == 50
    assert result.n_entries == len(bot.trades)
    assert 0 <= result.runs_as_good_or_better <= 50


def test_coin_flip_count_is_reproducible():
    bars = _bars_with_trades()
    config = StrategyConfig(random_seed=11)
    bot = run_backtest(bars, config)
    a = run_coin_flip_test(bars, config, bot, runs=40, seed=11)
    b = run_coin_flip_test(bars, config, bot, runs=40, seed=11)
    assert a.runs_as_good_or_better == b.runs_as_good_or_better
    assert a.median_coin_flip_pnl == b.median_coin_flip_pnl
