# Backtest snapshot

This file records one historical simulation run. It is **not** live trading advice, and it does **not** say the strategy is profitable or ready for live trading.

Run command: `python -m tradingbot checks --json`

Data: Dukascopy `USATECH.IDX/USD` bid 5-minute bars, cash session, 2018-01-02 through 2026-12-28. Not official Nasdaq tape or CME `NQ` futures. Years before 2018 are missing. The last session may be incomplete.

Assumptions: 1 unit, $1 per index point, starting equity 100,000, spread 1.0, slippage 0.25 per side, commission 0, SMA 9/21, stop 1.5×ATR(14), target 2R, next-bar-open fills, flatten at the cash close. If stop and target both print on the same bar, the stop is assumed first.

## Default-parameter backtest, full sample 2018–2026

| Metric | Result |
| --- | --- |
| Trades | 4,303 |
| Wins / losses | 1,643 / 2,660 |
| Signals | 5,459 |
| Skipped by cost filter | 1,156 |
| Ending equity | 104,692.19 |
| Total PnL | +4,692.19 |
| Max drawdown | 2,645.96 |

## Default-parameter backtest, in-sample 2018–2022

| Metric | Result |
| --- | --- |
| Trades | 2,201 |
| Ending equity | 103,468.24 |
| Total PnL | +3,468.24 |
| Max drawdown | 2,645.96 |
| Kill-switch threshold (1.5×) | 3,968.93 |

## Coin-flip test, 1,000 runs, same times / stops / targets / costs

| Metric | Result |
| --- | --- |
| Bot PnL | +4,692.19 |
| Coin-flip runs as good or better | 71 / 1,000 |
| Median coin-flip PnL | −1,725.46 |
| Best / worst coin-flip PnL | +12,114.30 / −14,683.46 |

## Sensitivity test, 100 runs, settings moved by up to 20%, in-sample 2018–2022

| Metric | Result |
| --- | --- |
| Base ending equity | 103,468.24 |
| Worst ending equity | 96,470.41 |
| Worst total PnL | −3,529.59 |
| Worst max drawdown | 5,315.71 |

The worst jittered run lost money on the same in-sample years.

## Out-of-sample test

Fit grid on 2018–2022 only. Winner: fast SMA 8, slow SMA 34, stop 1.8×ATR, target 2.5R. Then one frozen run on 2023–2026.

| Window | Trades | Ending equity | Total PnL | Max drawdown |
| --- | --- | --- | --- | --- |
| In-sample 2018–2022, fitted | 1,813 | 105,843.46 | +5,843.46 | 2,148.28 |
| Out-of-sample 2023–2026, frozen | 1,612 | 103,529.68 | +3,529.68 | 3,445.68 |

A positive historical PnL on this feed is still only a backtest. The sensitivity worst case lost money, the coin-flip test still had 71 runs match or beat the bot, and out-of-sample drawdown was larger than in-sample drawdown. Keep this on paper.
