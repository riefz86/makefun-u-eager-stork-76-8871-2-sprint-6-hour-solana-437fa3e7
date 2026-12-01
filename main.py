"""Surge Rider: a flow-following paper bot for the 6-hour Solana memecoin replay.

The idea in one paragraph: most fresh pump.fun coins are noise, but a coin whose
tape keeps showing real buyers outnumbering sellers for a little while, whose
creator has not bailed, and whose price has not already run away, is worth a
small, capped punt. This bot watches every newborn coin's tape, steps in only
when the buying pressure is sustained rather than a single spike, risks the same
small stake on every coin, and gets out on a plan written before entry: a
partial win is banked early, the rest rides with a trailing stop, losses are cut
at a fixed line, and no coin is held long enough to go stale. A portfolio-level
drawdown brake stops fresh entries while the book is underwater, so a bad hour
cannot snowball into a blown account.

How the money works here, in the bot's own accounting. The replay starts with
10 SOL of paper cash. Every order pays a network fee (base plus priority, read
from the hello message) whether it fills or not, and every trade against a
bonding curve pays the curve's own cut (protocol plus creator, 95 + 30 bps in
this competition) on top of the quoted amount on a buy and out of the proceeds
on a sell. A round trip therefore needs roughly a 2.5% move plus two network
fees just to break even, which is why the profit targets below sit well above
that line and why the bot never sends an order smaller than 0.01 SOL: anything
smaller is mostly fee.

The wire. The bot speaks newline-delimited JSON on stdin/stdout, exactly one
reply per batch, echoing the batch's sequence number. Three message kinds
arrive: hello (capital, caps, fees, latency), batch (the slot's events, the
latest marks for changed curves, the fills of orders sent earlier, and the
account), and done (the final account). Orders carry a client id the bot mints
itself, never starting with an underscore, and amounts as decimal strings.
Nothing here reads the clock, the environment, an unseeded random number, or
any file: the same batches always produce the same replies, which is what the
replay's double execution demands.

What counts as a buy signal. A coin becomes a candidate on its CreateEvent and
is judged only between 2 and 12 slots after creation, while its tape is still
young, with a second chance for late bloomers between 13 and 60 slots when
their buying pressure is far stronger. It must show at least 6 trades from at
least 6 distinct wallets other than the creator, a net buy flow of at least
0.04 SOL across the last 30 slots (0.10 SOL and 8 distinct buyers for a late
bloomer), buys making up at least 60% of that window's volume, a real SOL
reserve between 0.3 and 30 SOL, a price move from creation inside -5% to +30%
(+20% for a late bloomer), no single outsider sell larger than a quarter of
the real reserve, and a creator who has not sold a token. The stake is
0.05 SOL, trimmed by the per-order size cap (1% of the real reserve) and
skipped when the cap cannot even fund the 0.01 SOL minimum. At most 5 coins
are held at once and at most 16 orders go out in one reply, so entries are
paced by cash and by room, never by hope.

What counts as an exit. Each position is judged against what it cost,
including the network fees its own fills paid, so a "win" is a win after fees.
Half the position is sold once it is worth 8% over cost; the rest leaves at
10% over cost, or on a trailing stop that arms at 15% and fires on a 5% fall
from the position's best marked value, or on a 6% loss, whichever comes
first. The targets are deliberately tight: on this replay the coins that run
give up their gains within a minute, so the bot banks small wins fast instead
of waiting for a large one that rarely arrives. A position is also closed at
once when its creator sells, when its 30-slot net flow turns below -0.05 SOL,
when it has gone 600 slots without a trade, or when it has been held 60 slots
(about twenty-four seconds of chain time). One extra tranche of 0.03 SOL is
allowed per coin, only after the first buy is up 10% and the flow is still
positive, so winners can be pressed a little without ever doubling down on a
loser.

The drawdown brake. After every batch the bot marks the whole book to the
sell value of its positions and remembers the peak. While the book sits more
than 25% below that peak, no new coin is bought; entries resume once the book
has climbed back to within 10% of the peak. The competition itself only
forbids a 50% drawdown, so this brake is deliberately tighter: it is better to
sit out a bad stretch than to keep feeding it.

Two details that keep the accounting honest. Pending orders are subtracted
from free cash before any new order is sized, because the harness counts them
against cash when they land. And a position whose curve completes is never
bought again, while a position the harness itself closes (its client ids
start with an underscore) is dropped from the bot's bookkeeping at once.
"""

import json
import sys

PROTOCOL = "agent-fun/replay/v2"
LAMPORTS_PER_SOL = 1_000_000_000
BPS = 10_000

# --- Entry gates -----------------------------------------------------------
ENTRY_MIN_AGE = 2            # slots after creation before a coin may be bought
ENTRY_MAX_AGE = 12           # slots after creation after which it is too late
LATE_MAX_AGE = 60            # late bloomers get a second, stricter window
ENTRY_MIN_TRADES = 6
ENTRY_MIN_BUYERS = 6         # distinct non-creator buyers on the tape
LATE_MIN_BUYERS = 8
ENTRY_MIN_NET_FLOW = 40_000_000       # 0.04 SOL net buys over the flow window
LATE_MIN_NET_FLOW = 100_000_000      # 0.10 SOL for a late bloomer
ENTRY_MIN_BUY_SHARE_BPS = 6_000       # buys must be >= 60% of window volume
ENTRY_MIN_REAL_SOL = 300_000_000      # 0.3 SOL sitting in the curve
ENTRY_MAX_REAL_SOL = 30_000_000_000   # 30 SOL sitting in the curve
ENTRY_MIN_MOVE_BPS = -500             # price move from creation, -5% ..
ENTRY_MAX_MOVE_BPS = 3_000            # .. +30% (+20% for a late bloomer)
LATE_MAX_MOVE_BPS = 2_000
MAX_SINGLE_SELL_BPS_OF_RESERVE = 2_500  # no outsider sell over 25% of reserve
FLOW_WINDOW_SLOTS = 30
STAKE_LAMPORTS = 50_000_000           # 0.05 SOL per coin
ADDON_LAMPORTS = 30_000_000           # 0.03 SOL pressed onto a winner
MIN_ORDER_LAMPORTS = 10_000_000       # 0.01 SOL: smaller is mostly fee

# --- Exits -----------------------------------------------------------------
TAKE_HALF_BPS = 800          # bank half at +8%
TAKE_REST_BPS = 1_000        # leave the rest at +10%
TRAIL_ARM_BPS = 1_500        # trailing stop arms at +15% ...
TRAIL_DROP_BPS = 500         # ... and fires on a 5% fall from the best
STOP_LOSS_BPS = -600         # cut the loss at -6%
MAX_HOLD_SLOTS = 60          # never hold longer than 60 slots
STALE_SLOTS = 600            # close after 600 slots without a trade
EXIT_NEG_FLOW = -50_000_000  # close when 30-slot net flow turns below -0.05 SOL

# --- Drawdown brake --------------------------------------------------------
BRAKE_ON_BPS = 2_500         # halt entries past a 25% drawdown from the peak
BRAKE_OFF_BPS = 1_000        # resume once back within 10% of the peak

MAX_SLIPPAGE_BPS = 10_000


class Curve:
    __slots__ = ("mint", "created_slot", "creator", "create_vq", "create_vt",
                 "vq", "vt", "real_q", "real_t", "reserves_slot", "trades",
                 "complete", "creator_sold", "big_sell", "last_trade_slot",
                 "decided", "exited")

    def __init__(self, mint, created_slot, creator):
        self.mint = mint
        self.created_slot = created_slot
        self.creator = creator
        self.create_vq = 0
        self.create_vt = 0
        self.vq = 0
        self.vt = 0
        self.real_q = 0
        self.real_t = 0
        self.reserves_slot = created_slot if created_slot is not None else -1
        # trades: list of [slot, signed_sol_lamports, user, is_buy]
        self.trades = []
        self.complete = False
        self.creator_sold = False
        self.big_sell = False
        self.last_trade_slot = -1
        self.decided = False
        self.exited = False


class Position:
    __slots__ = ("mint", "entry_slot", "best_value", "sold_half", "added_on",
                 "extra_cost")

    def __init__(self, mint, slot):
        self.mint = mint
        self.entry_slot = slot
        self.best_value = 0
        self.sold_half = False
        self.added_on = False
        self.extra_cost = 0  # network fees paid on this coin's filled buys


class Bot:
    def __init__(self, hello):
        self.hello = hello
        self.caps = hello["caps"]
        self.fees = hello["fees"]
        self.tx_fee = int(self.fees["base_fee_lamports"]) + int(
            self.fees["priority_fee_lamports"])
        self.cash = int(hello["capital"]["lamports"])
        self.curves = {}          # mint -> Curve, first-seen order
        self.positions = {}       # mint -> Position (bookkeeping)
        self.fee_cost = {}        # mint -> tx fees paid on filled buys
        self.pending = {}         # client_id -> order dict
        self._next_id = 1
        self.slot = -1
        self.seq = -1
        self.peak = self.cash
        self.brake = False

    # -- helpers ------------------------------------------------------------
    def _cid(self):
        cid = "o%d" % self._next_id
        self._next_id += 1
        return cid

    def _curve(self, mint, slot):
        c = self.curves.get(mint)
        if c is None:
            c = Curve(mint, None, None)
            self.curves[mint] = c
        return c

    def _price_value(self, curve, tokens):
        """Marked sell value of `tokens` at the curve's latest virtual price."""
        if curve.vt <= 0 or curve.vq <= 0:
            return 0
        return tokens * curve.vq // curve.vt

    def _move_bps(self, curve):
        """Price move from creation in bps, or None when unknown."""
        if curve.create_vt <= 0 or curve.create_vq <= 0:
            return None
        if curve.vt <= 0 or curve.vq <= 0:
            return None
        # (vq/vt) / (create_vq/create_vt) - 1, in bps
        num = curve.vq * curve.create_vt
        den = curve.vt * curve.create_vq
        return (num - den) * BPS // den

    def _flow(self, curve, now):
        """(net_flow, buy_vol, total_vol, n_trades, n_buyers) over the window."""
        lo = now - FLOW_WINDOW_SLOTS
        net = 0
        buy_vol = 0
        total_vol = 0
        n = 0
        buyers = set()
        for (slot, signed, user, is_buy) in curve.trades:
            if slot <= lo:
                continue
            n += 1
            amt = signed if signed >= 0 else -signed
            total_vol += amt
            if is_buy:
                buy_vol += amt
                net += amt
                if user != curve.creator:
                    buyers.add(user)
            else:
                net -= amt
        return net, buy_vol, total_vol, n, len(buyers)

    def _free_cash(self):
        free = self.cash
        for o in self.pending.values():
            free -= self.tx_fee
            if o["side"] == "buy":
                free -= int(o["quote_lamports"])
        return free

    def _open_count(self):
        mints = set(self.positions)
        for o in self.pending.values():
            if o["side"] == "buy":
                mints.add(o["mint"])
        return len(mints)

    # -- batch folding ------------------------------------------------------
    def apply_batch(self, batch):
        self.seq = batch["seq"]
        self.slot = batch["slot"]
        slot = self.slot
        for f in batch.get("fills", []):
            cid = f.get("client_id")
            order = self.pending.pop(cid, None)
            # Fills arrive before the account in this batch, so a buy filled
            # here may not have a Position yet: bank its network fee by mint
            # and fold it into the cost basis when the position is judged.
            if (order is not None and f.get("status") == "filled"
                    and order["side"] == "buy"):
                mint = order["mint"]
                self.fee_cost[mint] = self.fee_cost.get(mint, 0) + self.tx_fee
        account = batch.get("account") or {}
        self.cash = int(account.get("cash_lamports", self.cash))
        seen_positions = set()
        for p in account.get("positions", []):
            mint = p["mint"]
            tokens = int(p["token_amount"])
            if tokens <= 0:
                continue
            seen_positions.add(mint)
            if mint not in self.positions:
                self.positions[mint] = Position(mint, slot)
        # Positions the harness closed (or flattened) disappear from the book.
        for mint in list(self.positions):
            if mint not in seen_positions:
                del self.positions[mint]
        for m in batch.get("marks", []):
            curve = self._curve(m["mint"], m["slot"])
            if m["slot"] < curve.reserves_slot:
                continue
            curve.vt = int(m["virtual_token_reserves"])
            curve.vq = int(m["virtual_quote_reserves"])
            curve.real_t = int(m["real_token_reserves"])
            curve.real_q = int(m["real_quote_reserves"])
            curve.reserves_slot = m["slot"]
        for e in batch.get("events", []):
            kind = e.get("event")
            mint = e.get("mint")
            if kind == "CreateEvent":
                curve = self._curve(mint, e["slot"])
                curve.created_slot = e["slot"]
                curve.creator = e.get("creator") or e.get("user")
                curve.vt = int(e["virtual_token_reserves"])
                curve.vq = int(e["virtual_quote_reserves"])
                curve.real_t = int(e["real_token_reserves"])
                curve.real_q = 0
                curve.create_vt = curve.vt
                curve.create_vq = curve.vq
                curve.reserves_slot = e["slot"]
            elif kind == "TradeEvent":
                curve = self._curve(mint, e["slot"])
                if curve.created_slot is None:
                    curve.created_slot = e["slot"]
                curve.vt = int(e["virtual_token_reserves"])
                curve.vq = int(e["virtual_quote_reserves"])
                curve.real_t = int(e["real_token_reserves"])
                curve.real_q = int(e["real_quote_reserves"])
                curve.reserves_slot = e["slot"]
                curve.last_trade_slot = e["slot"]
                sol = int(e["sol_amount"])
                is_buy = bool(e.get("is_buy"))
                user = e.get("user")
                curve.trades.append([e["slot"], sol if is_buy else -sol,
                                     user, is_buy])
                if not is_buy and user == curve.creator:
                    curve.creator_sold = True
                if (not is_buy and user != curve.creator
                        and curve.real_q > 0
                        and sol * BPS // curve.real_q > MAX_SINGLE_SELL_BPS_OF_RESERVE):
                    curve.big_sell = True
            else:  # CompleteEvent (or anything else closing the curve)
                curve = self._curve(mint, e["slot"])
                curve.complete = True
        # Prune old tape: keep only the flow window plus a little slack, and
        # drop curves long past relevance that hold no position.
        cutoff = slot - FLOW_WINDOW_SLOTS
        for mint in list(self.curves):
            curve = self.curves[mint]
            if curve.trades:
                curve.trades = [t for t in curve.trades if t[0] > cutoff]
            if (mint not in self.positions
                    and curve.created_slot is not None
                    and curve.created_slot < slot - 700):
                del self.curves[mint]

    # -- decisions ----------------------------------------------------------
    def decide(self, batch):
        orders = []
        slot = self.slot
        account = batch.get("account") or {}
        held = {}
        for p in account.get("positions", []):
            tokens = int(p["token_amount"])
            if tokens > 0:
                held[p["mint"]] = (tokens, int(p["cost_lamports"]))

        # Mark the whole book to sell value; maintain the drawdown brake.
        book = self.cash
        for mint, (tokens, _cost) in held.items():
            curve = self.curves.get(mint)
            if curve is not None:
                book += self._price_value(curve, tokens)
        if book > self.peak:
            self.peak = book
        if self.peak > 0:
            dd_bps = (self.peak - book) * BPS // self.peak
            if not self.brake and dd_bps > BRAKE_ON_BPS:
                self.brake = True
            elif self.brake and dd_bps < BRAKE_OFF_BPS:
                self.brake = False

        max_orders = self.caps["max_orders_per_batch"]
        free = self._free_cash()

        # --- exits first ---------------------------------------------------
        for mint in sorted(held):
            if len(orders) >= max_orders:
                break
            tokens, cost = held[mint]
            curve = self.curves.get(mint)
            if curve is None:
                continue
            pos = self.positions.get(mint)
            if pos is None:
                pos = Position(mint, slot)
                self.positions[mint] = pos
            value = self._price_value(curve, tokens)
            if value > pos.best_value:
                pos.best_value = value
            total_cost = cost + pos.extra_cost + self.fee_cost.get(mint, 0)
            if total_cost <= 0:
                continue
            gain_bps = (value - total_cost) * BPS // total_cost
            sell_all = False
            reason = None
            if curve.complete:
                sell_all = True
                reason = "complete"
            elif curve.creator_sold:
                sell_all = True
                reason = "creator-sold"
            elif slot - pos.entry_slot > MAX_HOLD_SLOTS:
                sell_all = True
                reason = "max-hold"
            elif (curve.last_trade_slot >= 0
                    and slot - curve.last_trade_slot > STALE_SLOTS):
                sell_all = True
                reason = "stale"
            elif gain_bps <= STOP_LOSS_BPS:
                sell_all = True
                reason = "stop-loss"
            else:
                net, _bv, _tv, _n, _nb = self._flow(curve, slot)
                if net < EXIT_NEG_FLOW:
                    sell_all = True
                    reason = "flow-turned"
                elif gain_bps >= TRAIL_ARM_BPS and pos.best_value > 0:
                    if value * BPS // pos.best_value <= BPS - TRAIL_DROP_BPS:
                        sell_all = True
                        reason = "trailing-stop"
            if sell_all:
                if tokens > 0:
                    orders.append(self._sell(mint, tokens))
                    curve.exited = True
                continue
            if not pos.sold_half and gain_bps >= TAKE_HALF_BPS:
                half = tokens // 2
                if half > 0:
                    orders.append(self._sell(mint, half))
                    pos.sold_half = True
                    continue
            if pos.sold_half and gain_bps >= TAKE_REST_BPS:
                if tokens > 0:
                    orders.append(self._sell(mint, tokens))
                    curve.exited = True
                continue
            # Press a winner once: first buy up 10% and flow still positive.
            if (not pos.added_on and gain_bps >= TAKE_REST_BPS
                    and len(orders) < max_orders):
                net, _bv, _tv, _n, _nb = self._flow(curve, slot)
                if net > 0:
                    cap = curve.real_q * self.caps[
                        "max_order_bps_of_real_reserve"] // BPS
                    amount = min(ADDON_LAMPORTS, cap)
                    if (amount >= MIN_ORDER_LAMPORTS
                            and free >= amount + self.tx_fee
                            and self._open_count() <= self.caps[
                                "max_open_positions"]):
                        orders.append(self._buy(mint, amount))
                        free -= amount + self.tx_fee
                        pos.added_on = True

        # --- entries -------------------------------------------------------
        if not self.brake:
            for mint in sorted(self.curves,
                               key=lambda m: (self.curves[m].created_slot
                                              if self.curves[m].created_slot is not None
                                              else 1 << 62, m)):
                if len(orders) >= max_orders:
                    break
                curve = self.curves[mint]
                if curve.complete or curve.decided or curve.exited:
                    continue
                if curve.created_slot is None:
                    continue
                age = slot - curve.created_slot
                if age < ENTRY_MIN_AGE or age > LATE_MAX_AGE:
                    continue
                if curve.creator_sold or curve.big_sell:
                    continue
                if not (ENTRY_MIN_REAL_SOL <= curve.real_q
                        <= ENTRY_MAX_REAL_SOL):
                    continue
                move = self._move_bps(curve)
                if move is None:
                    continue
                late = age > ENTRY_MAX_AGE
                if late:
                    if move > LATE_MAX_MOVE_BPS or move < ENTRY_MIN_MOVE_BPS:
                        continue
                else:
                    if move > ENTRY_MAX_MOVE_BPS or move < ENTRY_MIN_MOVE_BPS:
                        continue
                net, buy_vol, total_vol, n, n_buyers = self._flow(curve, slot)
                if late:
                    if (n < ENTRY_MIN_TRADES or n_buyers < LATE_MIN_BUYERS
                            or net < LATE_MIN_NET_FLOW):
                        continue
                else:
                    if (n < ENTRY_MIN_TRADES or n_buyers < ENTRY_MIN_BUYERS
                            or net < ENTRY_MIN_NET_FLOW):
                        continue
                if total_vol <= 0:
                    continue
                if buy_vol * BPS // total_vol < ENTRY_MIN_BUY_SHARE_BPS:
                    continue
                curve.decided = True
                if self._open_count() >= self.caps["max_open_positions"]:
                    continue
                cap = curve.real_q * self.caps[
                    "max_order_bps_of_real_reserve"] // BPS
                amount = min(STAKE_LAMPORTS, cap)
                if amount < MIN_ORDER_LAMPORTS:
                    continue
                if free < amount + self.tx_fee:
                    continue
                orders.append(self._buy(mint, amount))
                free -= amount + self.tx_fee
        for o in orders:
            self.pending[o["client_id"]] = o
        return orders

    def _buy(self, mint, amount):
        return {"side": "buy", "client_id": self._cid(), "mint": mint,
                "quote_lamports": str(amount),
                "max_slippage_bps": MAX_SLIPPAGE_BPS}

    def _sell(self, mint, tokens):
        return {"side": "sell", "client_id": self._cid(), "mint": mint,
                "token_amount": str(tokens),
                "max_slippage_bps": MAX_SLIPPAGE_BPS}


def main():
    bot = None
    inp = sys.stdin.buffer
    out = sys.stdout
    for raw in inp:
        line = raw.decode("utf-8").strip()
        if not line:
            continue
        msg = json.loads(line)
        kind = msg.get("type")
        if kind == "hello":
            if msg.get("protocol") != PROTOCOL:
                raise SystemExit("unexpected protocol: %r"
                                 % (msg.get("protocol"),))
            bot = Bot(msg)
        elif kind == "batch":
            if bot is None:
                raise SystemExit("batch before hello")
            bot.apply_batch(msg)
            orders = bot.decide(msg)
            out.write(json.dumps({"type": "reply", "seq": msg["seq"],
                                  "orders": orders},
                                 separators=(",", ":")) + "\n")
            out.flush()
        elif kind == "done":
            return
        else:
            raise SystemExit("unknown message type: %r" % (kind,))
    if bot is None:
        raise SystemExit("input ended before hello")


if __name__ == "__main__":
    main()
