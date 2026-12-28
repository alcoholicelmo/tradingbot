"""Bar-by-bar paper backtest. Simulated fills only. No broker connection."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from tradingbot.config import StrategyConfig
from tradingbot.costs import cost_filter_allows, entry_fill_price, exit_fill_price
from tradingbot.kill_switch import KillSwitch, max_drawdown
from tradingbot.regime import build_signal_frame


@dataclass
class Trade:
    direction: int
    signal_index: int
    entry_index: int
    exit_index: int
    entry_time: str
    exit_time: str
    entry_price: float
    exit_price: float
    stop_price: float
    target_price: float
    stop_distance: float
    pnl: float
    exit_reason: str
    skipped_cost_filter: bool = False


@dataclass
class BacktestResult:
    trades: list[Trade]
    equity_curve: list[float]
    ending_equity: float
    total_pnl: float
    max_drawdown: float
    n_signals: int
    n_skipped_cost: int
    n_skipped_busy: int
    halted: bool
    halt_reason: str
    config: dict[str, Any] = field(default_factory=dict)

    def summary(self) -> dict[str, Any]:
        wins = sum(1 for t in self.trades if t.pnl > 0)
        losses = sum(1 for t in self.trades if t.pnl <= 0)
        return {
            "trades": len(self.trades),
            "wins": wins,
            "losses": losses,
            "ending_equity": round(self.ending_equity, 2),
            "total_pnl": round(self.total_pnl, 2),
            "max_drawdown": round(self.max_drawdown, 2),
            "n_signals": self.n_signals,
            "n_skipped_cost": self.n_skipped_cost,
            "halted": self.halted,
            "halt_reason": self.halt_reason,
        }


def run_backtest(
    bars: pd.DataFrame,
    config: StrategyConfig,
    *,
    signal_override: np.ndarray | None = None,
    kill_switch: KillSwitch | None = None,
    trade_start_year: int | None = None,
    trade_end_year: int | None = None,
) -> BacktestResult:
    """Run the strategy on already-loaded regular-session bars.

    Entries are decided on the signal bar close and filled at the next bar open.
    If a kill switch is supplied, a halt flattens any open trade and blocks
    further entries until the switch is restarted.
    """
    frame = build_signal_frame(bars, config)
    signals = frame["signal"].to_numpy(dtype=int)
    if signal_override is not None:
        if len(signal_override) != len(frame):
            raise ValueError("signal_override length must match bars")
        signals = np.asarray(signal_override, dtype=int)

    opens = frame["open"].to_numpy(dtype=float)
    highs = frame["high"].to_numpy(dtype=float)
    lows = frame["low"].to_numpy(dtype=float)
    closes = frame["close"].to_numpy(dtype=float)
    atr_values = frame["atr"].to_numpy(dtype=float)
    session_dates = frame["session_date"].to_numpy()
    times = frame["timestamp_utc"].astype(str).to_numpy()
    years = np.array([d.year for d in session_dates])

    equity = float(config.starting_equity)
    equity_curve = [equity]
    trades: list[Trade] = []
    n_signals = 0
    n_skipped_cost = 0
    n_skipped_busy = 0
    position: dict[str, Any] | None = None
    halted = False
    halt_reason = ""

    i = 0
    n = len(frame)
    while i < n:
        if kill_switch is not None and kill_switch.halted:
            halted = True
            halt_reason = kill_switch.state.halt_reason
            if position is not None:
                trade, equity = _close_position(
                    position, i, closes[i], "kill_switch", config, equity, times[i]
                )
                trades.append(trade)
                position = None
                equity_curve.append(equity)
            break

        # Manage an open position on this bar before considering a new signal.
        if position is not None:
            last_bar = i == n - 1 or session_dates[i] != session_dates[min(i + 1, n - 1)]
            exit_price, reason = _intrabar_exit(
                position, highs[i], lows[i], closes[i], session_dates[i], last_bar
            )
            if exit_price is not None:
                trade, equity = _close_position(
                    position, i, exit_price, reason, config, equity, times[i]
                )
                trades.append(trade)
                position = None
                equity_curve.append(equity)
                if kill_switch is not None and kill_switch.update(equity):
                    halted = True
                    halt_reason = kill_switch.state.halt_reason
                    break

        can_trade_year = True
        if trade_start_year is not None and years[i] < trade_start_year:
            can_trade_year = False
        if trade_end_year is not None and years[i] > trade_end_year:
            can_trade_year = False

        if (
            position is None
            and can_trade_year
            and signals[i] != 0
            and i + 1 < n
            and session_dates[i + 1] == session_dates[i]
            and np.isfinite(atr_values[i])
        ):
            n_signals += 1
            direction = int(signals[i])
            stop_distance = float(atr_values[i] * config.atr_stop_mult)
            if not cost_filter_allows(stop_distance, config):
                n_skipped_cost += 1
            else:
                raw_entry = float(opens[i + 1])
                fill = entry_fill_price(raw_entry, direction, config)
                stop_price = fill - (direction * stop_distance)
                target_price = fill + (direction * stop_distance * config.target_r_multiple)
                position = {
                    "direction": direction,
                    "signal_index": i,
                    "entry_index": i + 1,
                    "entry_time": times[i + 1],
                    "entry_price": fill,
                    "stop_price": stop_price,
                    "target_price": target_price,
                    "stop_distance": stop_distance,
                    "session": session_dates[i + 1],
                }
                # Jump to the entry bar so the next loop iteration manages it.
                i += 1
                continue
        elif position is not None and signals[i] != 0:
            n_skipped_busy += 1

        if position is not None:
            # Mark to market at the close for the equity curve / kill switch.
            marked = _mark_equity(equity, position, closes[i], config)
            equity_curve.append(marked)
            if kill_switch is not None and kill_switch.update(marked):
                trade, equity = _close_position(
                    position, i, closes[i], "kill_switch", config, equity, times[i]
                )
                trades.append(trade)
                position = None
                equity_curve.append(equity)
                halted = True
                halt_reason = kill_switch.state.halt_reason
                break
        else:
            equity_curve.append(equity)

        i += 1

    if position is not None:
        trade, equity = _close_position(
            position, n - 1, closes[-1], "end_of_data", config, equity, times[-1]
        )
        trades.append(trade)
        equity_curve.append(equity)

    dd = max_drawdown(equity_curve)
    return BacktestResult(
        trades=trades,
        equity_curve=equity_curve,
        ending_equity=equity,
        total_pnl=equity - config.starting_equity,
        max_drawdown=dd,
        n_signals=n_signals,
        n_skipped_cost=n_skipped_cost,
        n_skipped_busy=n_skipped_busy,
        halted=halted,
        halt_reason=halt_reason,
        config=config.to_dict(),
    )


def market_arrays(bars: pd.DataFrame) -> dict[str, Any]:
    """Extract numpy views once so repeated trade simulations stay cheap."""
    return {
        "opens": bars["open"].to_numpy(dtype=float),
        "highs": bars["high"].to_numpy(dtype=float),
        "lows": bars["low"].to_numpy(dtype=float),
        "closes": bars["close"].to_numpy(dtype=float),
        "sessions": bars["session_date"].to_numpy(),
        "times": bars["timestamp_utc"].astype(str).to_numpy(),
        "n": len(bars),
    }


def simulate_forced_trade(
    bars: pd.DataFrame,
    signal_index: int,
    direction: int,
    stop_distance: float,
    config: StrategyConfig,
    market: dict[str, Any] | None = None,
) -> Trade | None:
    """Enter at the next open in `direction` with a fixed stop distance.

    Used by the coin-flip test so every run keeps the same times, stops,
    targets, and costs. Returns None if the next bar is not in the same session.
    """
    market = market_arrays(bars) if market is None else market
    n = market["n"]
    if signal_index + 1 >= n:
        return None
    sessions = market["sessions"]
    if sessions[signal_index + 1] != sessions[signal_index]:
        return None

    opens = market["opens"]
    highs = market["highs"]
    lows = market["lows"]
    closes = market["closes"]
    times = market["times"]

    fill = entry_fill_price(float(opens[signal_index + 1]), direction, config)
    position = {
        "direction": direction,
        "signal_index": signal_index,
        "entry_index": signal_index + 1,
        "entry_time": times[signal_index + 1],
        "entry_price": fill,
        "stop_price": fill - (direction * stop_distance),
        "target_price": fill + (direction * stop_distance * config.target_r_multiple),
        "stop_distance": stop_distance,
        "session": sessions[signal_index + 1],
    }
    equity = 0.0
    for i in range(signal_index + 1, n):
        last_bar = i == n - 1 or sessions[i] != sessions[min(i + 1, n - 1)]
        exit_price, reason = _intrabar_exit(
            position, highs[i], lows[i], closes[i], sessions[i], last_bar
        )
        if exit_price is not None:
            trade, _ = _close_position(position, i, exit_price, reason, config, equity, times[i])
            return trade
    trade, _ = _close_position(
        position, n - 1, closes[-1], "end_of_data", config, equity, times[-1]
    )
    return trade


def _intrabar_exit(
    position: dict[str, Any],
    high: float,
    low: float,
    close: float,
    session: Any,
    last_bar_of_session: bool,
) -> tuple[float | None, str]:
    direction = position["direction"]
    stop = position["stop_price"]
    target = position["target_price"]
    hit_stop = low <= stop if direction == 1 else high >= stop
    hit_target = high >= target if direction == 1 else low <= target
    # Conservative: if both print on the same bar, assume the stop filled first.
    if hit_stop and hit_target:
        return stop, "stop_and_target_same_bar"
    if hit_stop:
        return stop, "stop"
    if hit_target:
        return target, "target"
    if last_bar_of_session or session != position["session"]:
        return close, "session_flatten"
    return None, ""


def _close_position(
    position: dict[str, Any],
    index: int,
    raw_exit: float,
    reason: str,
    config: StrategyConfig,
    equity: float,
    exit_time: str = "",
) -> tuple[Trade, float]:
    direction = position["direction"]
    # Session flatten and end-of-data exit at the close; stop/target already
    # carry the trigger price. All exits pay spread and slippage.
    fill = exit_fill_price(float(raw_exit), direction, config)
    points = (fill - position["entry_price"]) * direction
    pnl = (points * config.contracts * config.point_value) - (
        config.commission_points_round_trip * config.contracts * config.point_value
    )
    # Spread and slippage are already inside the fill prices. Commission is
    # applied here so a non-zero commission still hits the account.
    new_equity = equity + pnl
    trade = Trade(
        direction=direction,
        signal_index=position["signal_index"],
        entry_index=position["entry_index"],
        exit_index=index,
        entry_time=position["entry_time"],
        exit_time=exit_time,
        entry_price=position["entry_price"],
        exit_price=fill,
        stop_price=position["stop_price"],
        target_price=position["target_price"],
        stop_distance=position["stop_distance"],
        pnl=pnl,
        exit_reason=reason,
    )
    return trade, new_equity


def _mark_equity(
    equity: float, position: dict[str, Any], close: float, config: StrategyConfig
) -> float:
    direction = position["direction"]
    fill = exit_fill_price(float(close), direction, config)
    points = (fill - position["entry_price"]) * direction
    return equity + (points * config.contracts * config.point_value)
