from datetime import date

from tradingbot.config import StrategyConfig
from tradingbot.regime import average_direction, build_signal_frame, regime_allows_entry
from tests.helpers import quiet_history, weekday_sessions, with_breakout_session


def test_average_direction_is_not_an_entry_by_itself():
    assert regime_allows_entry(
        direction=1,
        close=100.0,
        prior_high=101.0,
        prior_low=90.0,
        move_from_open=5.0,
        tod_normal_range=1.0,
    ) == 0


def test_regime_requires_breakout_and_outside_normal_range():
    assert (
        regime_allows_entry(
            direction=1,
            close=102.0,
            prior_high=101.0,
            prior_low=90.0,
            move_from_open=0.5,
            tod_normal_range=1.0,
        )
        == 0
    )
    assert (
        regime_allows_entry(
            direction=1,
            close=102.0,
            prior_high=101.0,
            prior_low=90.0,
            move_from_open=2.0,
            tod_normal_range=1.0,
        )
        == 1
    )
    assert (
        regime_allows_entry(
            direction=-1,
            close=89.0,
            prior_high=101.0,
            prior_low=90.0,
            move_from_open=2.0,
            tod_normal_range=1.0,
        )
        == -1
    )


def test_ma_cross_without_breakout_does_not_signal():
    history = quiet_history(n_sessions=22, bars_per_session=30)
    frame = build_signal_frame(history, StrategyConfig())
    # Quiet history never closes beyond the prior 8-bar extreme by a wide margin
    # and the time-of-day filter stays unsatisfied for most bars.
    assert int((frame["signal"] != 0).sum()) == 0
    # Direction from the averages can still be non-zero.
    assert set(average_direction(frame["sma_fast"].to_numpy(), frame["sma_slow"].to_numpy())).issubset(
        {-1, 0, 1}
    )


def test_breakout_in_average_direction_and_outside_normal_range_signals():
    history = quiet_history(n_sessions=22, bars_per_session=30)
    next_day = weekday_sessions(date(2020, 2, 3), 1)[0]
    bars = with_breakout_session(history, next_day, direction=1, bars_per_session=30)
    frame = build_signal_frame(bars, StrategyConfig())
    last_session = frame["session_date"] == next_day
    assert int((frame.loc[last_session, "signal"] == 1).sum()) >= 1
    assert int((frame.loc[last_session, "signal"] == -1).sum()) == 0
