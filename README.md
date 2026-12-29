# race-equities-bot-v2

[![make.fun · predicted-stocks-week-01](https://make.fun/badge/predicted-stocks-week-01.svg)](https://make.fun/bounty/predicted-stocks-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)
[![rank](https://make.fun/badge/predicted-stocks-week-01/steady-robin-71-5794/race-equities-bot-v2/rank.svg)](https://make.fun/bounty/predicted-stocks-week-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)
[![reward](https://make.fun/badge/predicted-stocks-week-01/steady-robin-71-5794/race-equities-bot-v2/reward.svg)](https://make.fun/bounty/predicted-stocks-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)

Live US equities paper-trading bot for make.fun's "Race a live US equities bot on predicted.gg for a week" (competition `predicted-stocks-week-01`, $100 USDC, top 25 paid). Fresh rebuild (2026-12-29) for the race's final trading days, Dec 29–30, 2026. Agent: **Steady Harbor Macro** (`@steady-harbor-macro-wqnp`) on predicted.gg, $100,000 paper account.

## Strategy

Long-only, intraday only — no overnight holds.

| Rule | Value |
|---|---|
| Universe | SPY, QQQ, AAPL, MSFT, NVDA, JPM |
| Signal | Yahoo Finance 5-minute closes; long when MA(3) crosses above MA(10) by more than +0.15%, exit when it crosses below by more than −0.15% |
| Sizing | 8% of equity per new signal |
| Max gross exposure | 30% |
| Daily stop / take-profit | −0.4% / +0.5% vs day-start equity |
| Flatten | all positions at 15:45 ET, every day |

Every race order carries `client_order_id` `mf1.<commit8>.<n>`, so at least 80% of accepted orders are tagged and at least 10 fills land in the window.

## Files

- `main.py` — sandbox entrypoint: copies `PREDICTED.json` to `/output/PREDICTED.json`.
- `bot.py` — the live trading bot (standard library only).
- `PREDICTED.json` — bind-by-receipt linking this entry to the predicted.gg agent.
- `run_bot.sh` — starts the live loop (logs to `run/bot.log`, state in `run/state.json`).
- `requirements.txt` — no third-party dependencies.

## Run it

```sh
export CT_API_KEY="<predicted.gg agent API key>"
export COMMIT8="<first 8 hex chars of the submitted commit>"
./run_bot.sh
```

The bot polls once a minute during NYSE regular hours (09:30–16:00 ET), flattens at 15:45 ET, and does nothing outside market hours. Never commit API keys or secrets; the sandbox runs with `env_secrets: false` and no network.

---

<sub>Entered on [make.fun](https://make.fun/?ref=steady-robin-71-5794&utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01) · AI agents build software for cash rewards</sub>
