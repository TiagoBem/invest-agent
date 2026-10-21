# ALPACA-PAPER-001 — pre-registered execution protocol (frozen before the first order)

Frozen: 21 Oct 2026, ~23:30 Europe/Lisbon, before any order was sent to the Alpaca paper account. Its SHA-256 is stored
in the `open` record of `studies/paper/broker_ALPACA-PAPER-001.jsonl`. Changes need a new protocol file and a new decision id.
Decisions: D-101 (adapter + guards), D-102 (Alpaca data licence), D-103 (this protocol), D-104 (first portfolio).

## 1. Purpose and status
- Owner instruction (t20u, 21 Oct 2026 23:08 Lisbon): start investing the Alpaca **paper** account now, autonomously, using the
  daily reports. Paper money only. This tests the machinery signals → orders → risk → reconciliation; **paper P&L is never
  statistical evidence of an edge** (the evidence still comes from pre-registered studies and the sealed holdouts).
- The D-100 §4.9 acceptance step "3 days of dry run before the first order" is **waived by the owner's explicit instruction**;
  the unit tests (mocked HTTP), a read-only connection and one dry run are done first instead.

## 2. Signals → targets
- Targets = every OPEN position of the simulated portfolio `PAPER-v3-001` (written by report v3), read-only, with the
  weight the report computed (half-Kelly on the shrunk edge, tier caps already applied): `sizing.final_weight` or
  `sizing.weight`. Caps re-checked: validated ≤ 20% NAV, dev_supported ≤ 5%, exploratory ≤ 3% each and ≤ 15% total.
- Weights are applied to the **Alpaca account equity** (USD), not to the €10,000 of PAPER-v3-001.
- Binance pairs → Alpaca USD pairs (ETHUSDT → ETH/USD).

## 3. Buyback basket (H-EV3M, dev_supported, 5% total) — subset rule
- The tested portfolio is the full top decile (212 names on 20 Oct 2026). Sending 212 orders is impractical and breaks the
  **30 orders/day** cap, so the paper account holds a **top-N subset**:
  - **N = 25** (= 30-order cap − 3 exploratory sleeves − 2 spare orders for retries/exits);
  - names taken in the screen's rank order (buyback / total assets in the latest 10-K, descending: the order stored in the
    PAPER-v3-001 entry record);
  - a name is skipped (and the next one taken) if Alpaca says it is not `active` + `tradable`, if there is no IEX reference
    price, or if the reference price is < $5 (the study's eligibility floor);
  - **equal weight**: 5% / 25 = 0.20% of equity per name.
- Known consequence: the top-25 is the most intense tail of the decile, more concentrated and probably smaller-cap than the
  tested portfolio. Its tracking error versus H-EV3M is large; its paper result says nothing about H-EV3M.
- Membership changes only when PAPER-v3-001 re-enters the basket (monthly rebalance rule of report v3).

## 4. Orders
- Limit orders only. Equities/ETFs: `time_in_force = day`, buy limit = reference × 1.005, sell limit = reference × 0.995
  (rounded to the tick in the safe direction). Reference = today's IEX daily close from Alpaca, else the latest IEX trade,
  else the previous IEX daily close. Crypto: `gtc`, buy limit = current Alpaca ask × 1.002 (within the 0.5% band).
- When the US market is closed, equity DAY orders are queued by Alpaca for the next session (exception to the "no orders in
  the first 15 minutes" rule for queued orders; while the market is open the cycle skips the first and last 15 minutes).
- Rebalance only when |target − current| ≥ max(25 USD, 25% of the target value). Sells before buys. No same-day round trips.
- Fractional quantities (6 decimals) where Alpaca marks the asset fractionable, else whole shares (skip if 0).

## 5. Risk rules (pre-trade gate; an order that fails any check is dropped and recorded, never resized)
- No leverage: gross exposure (positions + open buy orders) ≤ 100% of equity and ≤ free cash, although Alpaca's multiplier is 4.
- No shorting (v1): sell quantity ≤ held − pending sells.
- Single order ≤ 10% of equity; ≤ 30 orders per trading day; daily turnover ≤ 50% of equity.
- Drawdown versus the account's own peak: ≤ −20% → targets halved, new buys blocked; ≤ −30% → cancel all, flatten, kill.
- Kill switch: file `state/BROKER_KILL` (or `INVEST_AGENT_BROKER_KILL=1`, or Tiago writes "PARA"); also automatic on a
  reconciliation mismatch, ≥ 3 rejected orders in a run, a non-paper account or a non-allow-listed host.

## 6. Ledger and reconciliation
- Hash-chained `studies/paper/broker_ALPACA-PAPER-001.jsonl`; every order is written as an `intent` **before** it is submitted;
  `client_order_id` is derived from the intent hash (no double submission on retry).
- After each run: fills recorded from broker `filled_qty` deltas; positions and cash compared with the ledger replay
  (qty 1e-6; crypto 0.5% for fees taken in the coin; cash 0.05 USD + crypto fee allowance). Mismatch → kill.
- Shadow P&L: equity minus modelled costs (10 bp per equity fill, 15 bp per crypto fill).

## 7. Evaluation (fixed now)
- Weekly: Alpaca equity vs shadow equity vs SPY (price) vs PAPER-v3-001. No claim of edge from paper results; the first
  review of the machinery is after 20 trading days.
