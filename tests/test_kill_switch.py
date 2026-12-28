from pathlib import Path

from tradingbot.kill_switch import KillSwitch, max_drawdown


def test_max_drawdown_is_peak_to_trough():
    assert max_drawdown([100.0, 120.0, 90.0, 110.0]) == 30.0


def test_kill_switch_halts_at_one_point_five_times_worst_tested_drawdown():
    kill = KillSwitch(worst_tested_drawdown=100.0, starting_equity=1000.0, kill_switch_mult=1.5)
    assert kill.threshold == 150.0
    assert kill.update(1000.0) is False
    assert kill.update(1100.0) is False  # new peak
    assert kill.update(960.0) is False  # drawdown 140 < 150
    assert kill.update(949.0) is True  # drawdown 151 >= 150
    assert kill.halted is True
    # Stays halted even if equity recovers.
    assert kill.update(1200.0) is True
    assert kill.halted is True


def test_kill_switch_requires_explicit_restart(tmp_path: Path):
    path = tmp_path / "state.json"
    kill = KillSwitch(worst_tested_drawdown=80.0, starting_equity=500.0)
    kill.update(500.0)
    kill.update(370.0)  # drawdown 130 >= 120
    assert kill.halted
    kill.save(path)

    loaded = KillSwitch.load(path, worst_tested_drawdown=80.0, starting_equity=500.0)
    assert loaded.halted is True
    loaded.restart(equity=370.0)
    assert loaded.halted is False
    loaded.save(path)
    again = KillSwitch.load(path, worst_tested_drawdown=80.0, starting_equity=500.0)
    assert again.halted is False
