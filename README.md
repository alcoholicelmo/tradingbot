# Nasdaq 5-minute paper-trading bot

This repository is a **paper-trading and backtest** project. It simulates fills on historical 5-minute bars. It does **not** place live orders, connect to a broker, or use real money.

**This is not live trading advice.** A backtest can look better or worse than any future result. Nothing here says the strategy is profitable or ready for live trading.

## Strategy idea

Nasdaq-100 proxy, 5-minute chart, moving averages. The averages set direction only. The bot does **not** enter because the averages crossed.

Default settings (all configurable in `tradingbot/config.py`):

| Setting | Default | Role |
| --- | --- | --- |
| Fast / slow SMA | 9 / 21 | Direction: long only if fast > slow, short only if fast < slow |
| ATR period | 14 | Stop distance = ATR × 1.5 |
| Target | 2.0 × stop distance | Fixed R multiple |
| Breakout lookback | 8 candles | Close must clear the prior 8-bar high or low |
| Time-of-day lookback | 14 sessions | Normal range = average \|close − session open\| at that minute |
| Spread | 1.0 index point | Round-trip cost input |
| Slippage | 0.25 point per side | Applied on entry and exit |
| Commission | 0.0 point round trip | Raise this if your paper costs are higher |
| Cost filter | 10% of stop distance | Skip if spread + commission + slippage is larger |
| Size | 1 unit, 1 currency unit per point | Starting equity 100,000 |
| Session | 09:30–16:00 America/New_York | Flatten on the last cash-session bar |
| Fill | Next bar open after the signal close | Stop and target checked on later bars; if both print, stop is assumed first |

## The six checks

1. **Cost filter.** Add spread, commission, and slippage. If that total is more than 10% of the stop distance, skip the trade.
2. **Regime filter.** Do not trade the moving-average cross. Enter only when a candle closes past the last 8 candles in the direction of the averages, **and** price is outside its normal range for that time of day (the average move from the open at that minute over the last 14 days). Otherwise do nothing.
3. **Coin-flip test.** Keep the bot’s entry times, stop distances, targets, and costs. Replace direction with a coin flip, 1,000 times. Report how many coin-flip runs did as well as or better than the bot.
4. **Sensitivity test.** Move each strategy setting up or down by up to 20% at random, 100 times. Report the worst ending equity.
5. **Out-of-sample test.** Fit a small grid on 2018–2022, freeze the winner, then run once on 2023–2026. Show both results.
6. **Kill switch.** If the paper account falls 1.5 times its worst tested drawdown, close everything and stop trading until you explicitly restart.

The worst tested drawdown used by the kill switch is the in-sample default-parameter backtest drawdown (2018–2022).

## Data

The bundled file is `data/usatech-ndx-5m-rth-2018-2026.csv.gz`.

- **Source:** Dukascopy `USATECH.IDX/USD` (US 100 Tech Index), bid 5-minute bars, public download, no API key.
- **What it is:** A Nasdaq-100 proxy on a CFD/index feed.
- **What it is not:** Official Nasdaq NDX exchange tape, QQQ, or CME `NQ` futures.
- **Years present:** 2018 through 2026-12-28.
- **Years missing:** Everything before 2018. The 2026-12-28 cash session may be incomplete.
- Yahoo Finance 5-minute history only covers about the last 60 days, so it was not used for the year-split tests.

See `data/PROVENANCE.md`. Refresh with:

```bash
python -m tradingbot download
```

That command needs Node `npx`.

## Setup

```bash
python3 -m pip install -r requirements.txt
```

## Run

Backtest with the defaults:

```bash
python -m tradingbot backtest
```

Run all six checks (coin-flip 1,000, sensitivity 100, out-of-sample fit):

```bash
python -m tradingbot checks
```

Machine-readable output:

```bash
python -m tradingbot checks --json
```

Paper replay of the same historical bars, with the kill switch persisted in `.paper_state.json`:

```bash
python -m tradingbot paper
python -m tradingbot paper --restart-kill-switch
```

A halted kill switch stays halted after a restart of the program. Only `--restart-kill-switch` clears it.

## Tests

```bash
python3 -m pytest
```

The tests cover the cost filter, regime filter, coin-flip accounting, sensitivity bounds, out-of-sample year split, and kill switch halt/restart.

One recorded run of the bundled data is in `BACKTEST_SNAPSHOT.md`. Re-run `python -m tradingbot checks` rather than treating that snapshot as a standing result.

## Honest use

- Results are a historical simulation with assumed costs.
- Coin-flip, sensitivity, and out-of-sample numbers are there to show fragility, not to certify an edge.
- Keep this on paper until you have your own longer review. Do not treat a passing check, or a rising equity curve, as permission to trade live.
