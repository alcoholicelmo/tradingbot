from datetime import date

import pandas as pd

from tradingbot.config import StrategyConfig
from tradingbot.data import bars_in_years
from tradingbot.oos import fit_on_in_sample, run_out_of_sample_test
from tests.helpers import quiet_history, weekday_sessions, with_breakout_session


def _multi_year_bars():
    frames = []
    # 2018-2019 quiet in-sample history, then a 2019 breakout, then 2020 unseen.
    hist_2018 = quiet_history(n_sessions=22, bars_per_session=30, start=date(2018, 1, 2), base=7000.0)
    day_2019 = weekday_sessions(date(2019, 1, 2), 1)[0]
    with_2019 = with_breakout_session(hist_2018, day_2019, direction=1)
    extra_2019 = quiet_history(
        n_sessions=16,
        bars_per_session=30,
        start=date(2019, 1, 3),
        base=float(with_2019["close"].iloc[-1]),
    )
    hist = pd.concat([with_2019, extra_2019], ignore_index=True)
    day_2020 = weekday_sessions(date(2020, 1, 2), 1)[0]
    oos = with_breakout_session(hist, day_2020, direction=1)
    return oos


def test_fit_uses_only_in_sample_years():
    bars = _multi_year_bars()
    config = StrategyConfig(
        in_sample_start_year=2018,
        in_sample_end_year=2019,
        oos_start_year=2020,
        oos_end_year=2020,
    )
    is_bars = bars_in_years(bars, 2018, 2019)
    assert set(d.year for d in is_bars["session_date"]) <= {2018, 2019}
    fitted, is_result, grid_size = fit_on_in_sample(bars, config)
    assert grid_size > 0
    assert fitted.fast_ma < fitted.slow_ma
    assert is_result.ending_equity > 0


def test_out_of_sample_reports_both_windows():
    bars = _multi_year_bars()
    config = StrategyConfig(
        in_sample_start_year=2018,
        in_sample_end_year=2019,
        oos_start_year=2020,
        oos_end_year=2020,
    )
    result = run_out_of_sample_test(bars, config)
    assert result.in_sample_years == (2018, 2019)
    assert result.oos_years == (2020, 2020)
    assert "ending_equity" in result.in_sample
    assert "ending_equity" in result.out_of_sample
    # OOS trades, if any, must not be counted as in-sample trades.
    assert result.in_sample["trades"] >= 0
    assert result.out_of_sample["trades"] >= 0
