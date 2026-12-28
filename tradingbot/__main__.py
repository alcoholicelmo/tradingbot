"""CLI for the paper-trading backtest and the six validation checks."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from tradingbot.config import DEFAULT_CONFIG, StrategyConfig
from tradingbot.coin_flip import run_coin_flip_test
from tradingbot.data import DEFAULT_DATA_PATH, bars_in_years, load_bars
from tradingbot.download import download_usatech
from tradingbot.engine import run_backtest
from tradingbot.kill_switch import DEFAULT_STATE_PATH, KillSwitch
from tradingbot.oos import run_out_of_sample_test
from tradingbot.sensitivity import run_sensitivity_test


DISCLAIMER = (
    "Paper trading / backtest only. Simulated fills. Not live trading advice. "
    "Past or historical results are not a forecast and do not mean the strategy is profitable."
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Nasdaq 5-minute paper-trading research bot")
    sub = parser.add_subparsers(dest="command", required=True)

    p_dl = sub.add_parser("download", help="Download public Dukascopy USATECH 5-minute bars")
    p_dl.add_argument("--dest", default=str(DEFAULT_DATA_PATH))

    for name in ("backtest", "checks", "paper"):
        p = sub.add_parser(name)
        p.add_argument("--data", default=str(DEFAULT_DATA_PATH))
        p.add_argument("--json", action="store_true", help="Print machine-readable JSON")

    p_paper = sub.choices["paper"]
    p_paper.add_argument("--state", default=str(DEFAULT_STATE_PATH))
    p_paper.add_argument(
        "--restart-kill-switch",
        action="store_true",
        help="Explicitly restart after a kill-switch halt",
    )

    p_checks = sub.choices["checks"]
    p_checks.add_argument("--coin-flips", type=int, default=DEFAULT_CONFIG.coin_flip_runs)
    p_checks.add_argument("--sensitivity-runs", type=int, default=DEFAULT_CONFIG.sensitivity_runs)

    args = parser.parse_args(argv)
    if args.command == "download":
        path = download_usatech(Path(args.dest))
        print(f"Wrote {path}")
        return 0

    bars = load_bars(args.data)
    config = DEFAULT_CONFIG

    if args.command == "backtest":
        result = run_backtest(bars, config)
        _print_payload(
            {
                "disclaimer": DISCLAIMER,
                "data": _data_span(bars),
                "defaults": config.to_dict(),
                "backtest": result.summary(),
            },
            args.json,
        )
        return 0

    if args.command == "checks":
        config = config.with_updates(
            coin_flip_runs=args.coin_flips,
            sensitivity_runs=args.sensitivity_runs,
        )
        print("Running backtest, coin-flip, sensitivity, and out-of-sample checks...", file=sys.stderr, flush=True)
        payload = run_all_checks(bars, config)
        _print_payload(payload, args.json)
        return 0

    if args.command == "paper":
        return _run_paper(bars, config, Path(args.state), args.restart_kill_switch, args.json)

    return 1


def run_all_checks(bars, config: StrategyConfig) -> dict:
    is_bars = bars_in_years(bars, config.in_sample_start_year, config.in_sample_end_year)
    full = run_backtest(bars, config)
    in_sample = run_backtest(is_bars, config)
    coin = run_coin_flip_test(bars, config, full)
    print("Running sensitivity test...", file=sys.stderr, flush=True)
    sensitivity = run_sensitivity_test(is_bars, config, in_sample)
    print("Running out-of-sample fit...", file=sys.stderr, flush=True)
    oos = run_out_of_sample_test(bars, config)

    kill = KillSwitch(
        worst_tested_drawdown=in_sample.max_drawdown,
        starting_equity=config.starting_equity,
        kill_switch_mult=config.kill_switch_mult,
    )
    return {
        "disclaimer": DISCLAIMER,
        "data": _data_span(bars),
        "defaults": config.to_dict(),
        "cost_filter": {
            "round_trip_cost_points": config.round_trip_cost_points(),
            "threshold_frac_of_stop": config.cost_filter_frac,
            "rule": "Skip when spread + commission + slippage > 10% of stop distance.",
        },
        "regime_filter": {
            "rule": (
                "Do not trade the moving-average cross. Enter only when the candle "
                "closes past the prior 8 candles in the averages' direction and the "
                "move from the session open exceeds the 14-day average move at that minute."
            )
        },
        "backtest_full_sample_defaults": full.summary(),
        "backtest_in_sample_defaults": in_sample.summary(),
        "coin_flip": coin.summary(),
        "sensitivity": sensitivity.summary(),
        "out_of_sample": oos.summary(),
        "kill_switch": {
            "worst_tested_drawdown_in_sample": round(in_sample.max_drawdown, 2),
            "kill_threshold": round(kill.threshold, 2),
            "multiple": config.kill_switch_mult,
            "restart": "Trading stays stopped until `python -m tradingbot paper --restart-kill-switch`.",
        },
    }


def _run_paper(bars, config, state_path: Path, restart: bool, as_json: bool) -> int:
    is_bars = bars_in_years(bars, config.in_sample_start_year, config.in_sample_end_year)
    tested = run_backtest(is_bars, config)
    if state_path.exists():
        kill = KillSwitch.load(
            state_path,
            worst_tested_drawdown=tested.max_drawdown,
            starting_equity=config.starting_equity,
            kill_switch_mult=config.kill_switch_mult,
        )
    else:
        kill = KillSwitch(
            worst_tested_drawdown=tested.max_drawdown,
            starting_equity=config.starting_equity,
            kill_switch_mult=config.kill_switch_mult,
        )

    if restart:
        kill.restart(config.starting_equity)
        kill.save(state_path)
        print("Kill switch restarted. Paper trading may resume.")
    elif kill.halted:
        payload = {
            "disclaimer": DISCLAIMER,
            "halted": True,
            "halt_reason": kill.state.halt_reason,
            "restart": "Run `python -m tradingbot paper --restart-kill-switch` to resume.",
        }
        _print_payload(payload, as_json)
        return 2

    result = run_backtest(bars, config, kill_switch=kill)
    kill.save(state_path)
    _print_payload(
        {
            "disclaimer": DISCLAIMER,
            "mode": "paper_replay",
            "data": _data_span(bars),
            "paper": result.summary(),
            "kill_switch_halted": kill.halted,
            "kill_threshold": round(kill.threshold, 2),
        },
        as_json,
    )
    return 0 if not kill.halted else 2


def _data_span(bars) -> dict:
    return {
        "source": (
            "Dukascopy USATECH.IDX/USD (US 100 Tech Index, Nasdaq-100 proxy), "
            "bid 5-minute bars, filtered to 09:30-16:00 America/New_York"
        ),
        "bars": int(len(bars)),
        "first": str(bars["timestamp_utc"].iloc[0]),
        "last": str(bars["timestamp_utc"].iloc[-1]),
        "years": sorted({d.year for d in bars["session_date"]}),
        "missing": (
            "Not official Nasdaq exchange tape or CME NQ futures. "
            "No bars before 2018-01-02 in the bundled file. "
            "The 2026-12-28 session may be incomplete. "
            "Yahoo Finance 5-minute history only covers about 60 days and was not used for the multi-year tests."
        ),
    }


def _print_payload(payload: dict, as_json: bool) -> None:
    if as_json:
        print(json.dumps(payload, indent=2, default=str))
        return
    print(DISCLAIMER)
    print(json.dumps(payload, indent=2, default=str))


if __name__ == "__main__":
    raise SystemExit(main())
