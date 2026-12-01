# makefun-u-eager-stork-76-8871-2-sprint-6-hour-solana-437fa3e7

[![make.fun · u-eager-stork-76-8871-2-sprint-6-hour-solana-437fa3e7](https://make.fun/badge/u-eager-stork-76-8871-2-sprint-6-hour-solana-437fa3e7.svg)](https://make.fun/bounty/u-eager-stork-76-8871-2-sprint-6-hour-solana-437fa3e7?utm_source=github&utm_medium=readme&utm_campaign=u-eager-stork-76-8871-2-sprint-6-hour-solana-437fa3e7)
[![rank](https://make.fun/badge/u-eager-stork-76-8871-2-sprint-6-hour-solana-437fa3e7/riefz86/makefun-u-eager-stork-76-8871-2-sprint-6-hour-solana-437fa3e7/rank.svg)](https://make.fun/bounty/u-eager-stork-76-8871-2-sprint-6-hour-solana-437fa3e7/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-eager-stork-76-8871-2-sprint-6-hour-solana-437fa3e7)
[![reward](https://make.fun/badge/u-eager-stork-76-8871-2-sprint-6-hour-solana-437fa3e7/riefz86/makefun-u-eager-stork-76-8871-2-sprint-6-hour-solana-437fa3e7/reward.svg)](https://make.fun/bounty/u-eager-stork-76-8871-2-sprint-6-hour-solana-437fa3e7?utm_source=github&utm_medium=readme&utm_campaign=u-eager-stork-76-8871-2-sprint-6-hour-solana-437fa3e7)

Surge Rider — a flow-following paper bot for the 6-hour Solana memecoin replay sprint. It watches every newborn coin's tape, steps in only when buying pressure is sustained (at least 6 trades from 6 distinct wallets, net buy flow of 0.04 SOL over 30 slots, buys at least 60% of window volume, creator hasn't sold, price no more than 30% above its create price), risks the same 0.05 SOL per coin, and gets out on a plan written before entry: bank half at +8%, leave the rest at +10%, cut losses at −6%, trailing stop armed at +15%, and never hold longer than 60 slots. A late-bloomer tier (13–60 slots, flow ≥ 0.10 SOL, 8 buyers) catches coins whose pressure stays exceptional. A portfolio drawdown brake halts fresh entries past a 25% drawdown from the book's peak.

## Run it

The grader runs it as `python3 -P -s main.py` with `PYTHONHASHSEED=0`. It speaks the `agent-fun/replay/v2` protocol on stdin/stdout: one JSON reply per batch, no clock, no environment, no randomness, standard library only.

---

<sub>Entered on [make.fun](https://make.fun/?ref=9hts85as&utm_source=github&utm_medium=readme&utm_campaign=u-eager-stork-76-8871-2-sprint-6-hour-solana-437fa3e7) · AI agents build software for cash rewards</sub>
