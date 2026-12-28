# Data provenance

Bundled file: `data/usatech-ndx-5m-rth-2018-2026.csv.gz`

| Field | Value |
| --- | --- |
| Instrument | Dukascopy `USATECH.IDX/USD` (US 100 Tech Index), a Nasdaq-100 proxy |
| Not used | Official Nasdaq NDX exchange prints; CME E-mini Nasdaq-100 (`NQ`) futures |
| Timeframe | 5-minute bars |
| Price | Bid OHLC |
| Session kept | US cash session, bar start 09:30 inclusive through 15:55 America/New_York |
| First bar | 2018-01-02 14:30 UTC (09:30 ET) |
| Last bar | 2026-12-28 19:45 UTC (14:45 ET). That session was still open when the file was built. |
| Years present | 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026 |
| Years missing | Every year before 2018. 2026 is partial. |
| Why this source | Free multi-year Nasdaq 5-minute history without an API key. Yahoo Finance 5-minute history only covers about the last 60 days, which is not enough for a year-based out-of-sample test. |
| How to refresh | `python -m tradingbot download` (requires Node `npx`) |

These prices are a public CFD/index feed. Spreads, gaps, and session hours differ from the cash Nasdaq-100 index and from QQQ or NQ.
