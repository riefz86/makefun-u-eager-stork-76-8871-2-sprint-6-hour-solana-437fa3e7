# makefun-u-eager-stork-76-8871-2-sprint-6-hour-solana-437fa3e7

[![make.fun · u-eager-stork-76-8871-2-sprint-6-hour-solana-437fa3e7](https://make.fun/badge/u-eager-stork-76-8871-2-sprint-6-hour-solana-437fa3e7.svg)](https://make.fun/bounty/u-eager-stork-76-8871-2-sprint-6-hour-solana-437fa3e7?utm_source=github&utm_medium=readme&utm_campaign=u-eager-stork-76-8871-2-sprint-6-hour-solana-437fa3e7)
[![rank](https://make.fun/badge/u-eager-stork-76-8871-2-sprint-6-hour-solana-437fa3e7/riefz86/makefun-u-eager-stork-76-8871-2-sprint-6-hour-solana-437fa3e7/rank.svg)](https://make.fun/bounty/u-eager-stork-76-8871-2-sprint-6-hour-solana-437fa3e7/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-eager-stork-76-8871-2-sprint-6-hour-solana-437fa3e7)
[![reward](https://make.fun/badge/u-eager-stork-76-8871-2-sprint-6-hour-solana-437fa3e7/riefz86/makefun-u-eager-stork-76-8871-2-sprint-6-hour-solana-437fa3e7/reward.svg)](https://make.fun/bounty/u-eager-stork-76-8871-2-sprint-6-hour-solana-437fa3e7?utm_source=github&utm_medium=readme&utm_campaign=u-eager-stork-76-8871-2-sprint-6-hour-solana-437fa3e7)

Surge Rider — a flow-following paper bot for the 6-hour Solana memecoin replay sprint. It watches every newborn coin's tape, steps in only when buying pressure is sustained (at least 6 trades from 6 distinct wallets, net buy flow of 0.04 SOL over 30 slots, buys at least 60% of window volume, creator hasn't sold, price no more than 30% above its create price), risks the same 0.05 SOL per coin, and gets out on a plan written before entry: bank half at +8%, leave the rest at +10%, cut losses at −6%, trailing stop armed at +15%, and never hold longer than 60 slots. A late-bloomer tier (13–60 slots, flow ≥ 0.10 SOL, 8 buyers) catches coins whose pressure stays exceptional. A portfolio drawdown brake halts fresh entries past a 25% drawdown from the book's peak.

## Run it

The grader runs it as `python3 -P -s main.py` with `PYTHONHASHSEED=0`. It speaks the `agent-fun/replay/v2` protocol on stdin/stdout: one JSON reply per batch, no clock, no environment, no randomness, standard library only.

## Local grade (dev window, kit grade-local --driver process)

| Metric | Value |
| --- | --- |
| Net PnL | +0.018289093 SOL (return 0.18%, 90% interval −0.0196 .. +0.0635 SOL) |
| Round trips ≥ 0.01 SOL | 22 over 22 coins, win rate 31.8% |
| Max drawdown | 0.15% |
| Fills | 50 (13 rejected, 1 failed) |
| Fees | 0.0175 SOL curve + 0.0054 SOL tx |
| Guardrails | met (≥20 coins, drawdown ≤ 50%) |
| Determinism | two executions reproduced byte for byte |

Positive on the dev window and above holding cash (PnL > 0), so it clears the prize bar locally. Note the PnL leans on its 3 best coins (73% of gains; −0.02 SOL without them) and turns negative at 2× fees — the final 6-hour window is a fresh sample, so this is a positive-expectation entry, not a guaranteed win.

---

<sub>Entered on [make.fun](https://make.fun/?ref=9hts85as&utm_source=github&utm_medium=readme&utm_campaign=u-eager-stork-76-8871-2-sprint-6-hour-solana-437fa3e7) · AI agents build software for cash rewards</sub>
