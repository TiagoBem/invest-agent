# Demo / paper broker API research (t19u)

Status: **implemented and live on the Alpaca paper account since 21 Oct 2026 23:18 Lisbon (D-101..D-104)**; at the time of this research (22:42–22:55) nothing was implemented, no account created, no terms accepted, no key requested. Sections 3–4 below are the original design; deviations are recorded in `docs/protocols/ALPACA_PAPER_001_BASKET_SUBSET.md`.
Date of research: 21 Oct 2026, 22:42–22:55 Europe/Lisbon. Owner request (t19u): "Dá para usar a conta de testes da XTB via API? … criar uma conta de testes num sítio qualquer e utilizá-la via API integrada com este bot … pesquisa bem".
Decision: D-100 (`DECISION_LOG.md`). Evidence (raw pages, Trading 212 / Alpaca terms PDFs, probe log): `/workspace/research-notes/_evidence_2026-10-21c/` (box only, not published: third-party copyrighted pages).

## 0. Answer in one paragraph

**XTB: no.** XTB switched off its xAPI (hosts `xapi.xtb.com`, `ws.xtb.com`) on **14 Mar 2025**, for real and demo accounts, with no replacement for retail clients; its help centre (updated 14 Mar 2025) says "No, we no longer offer API access". The old protocol lives on at XTB's B2B subsidiary X Open Hub (`ws.xapi.pro`), but that serves X Open Hub's own white-label/demo platform, not XTB retail accounts. Driving xStation through its private websocket with a session cookie (as some GitHub users propose) would bypass access controls and break our rules, so it is excluded. **Best substitute: an Alpaca "Paper Only" account.** It is open to anyone worldwide with just an email (no ID, no deposit), has a clean REST/websocket API with an official Python SDK, runs headless on our Debian box, is free, and covers exactly the assets of report v3 (US stocks/ETFs plus crypto such as ETH). **Second option, for European assets: Saxo OpenAPI SIM.** It is free, needs only a developer-portal sign-up, and covers multiple assets, but the simulation account expires after 20 days and non-FX prices are delayed. Interactive Brokers paper trading is the most realistic, but needs a fully approved (KYC) live account first.

## 1. Comparison table (official sources, read 21 Oct 2026)

Legend: PT = usable by a Portugal resident. "KYC" = identity verification / full brokerage application.

| Broker | Demo API today? | PT? | Needs deposit / KYC for demo API | API & auth | Assets | Demo realism | Rate limits | Terms on algo/AI & data | Headless Debian | Cost |
|---|---|---|---|---|---|---|---|---|---|---|
| **XTB** | **No** (xAPI off since 14 Mar 2025) | n/a | n/a | — | — | — | — | — | — | — |
| **Alpaca (Paper Only)** | **Yes** | Yes ("Anyone globally can create an Alpaca Paper Only Account … sign up with your email") | **No deposit, no ID.** Email + MFA | REST + websocket, key-id/secret headers; official `alpaca-py`; base URL `https://paper-api.alpaca.markets` | US stocks & ETFs (fractional), options, crypto | Fills simulated on real-time quotes; **IEX data only** for paper-only accounts; NO slippage/market impact/queue position, no dividends, no regulatory fees; random partial fills 10% of the time; size not checked against NBBO depth → optimistic | ~200 req/min per key (docs; confirm from headers on first call) | Personal, non-commercial use; algorithmic API trading is the product's purpose; no redistribution of Content without written consent | **Yes** (pure HTTPS, Python) | **Free** |
| **Saxo OpenAPI SIM** | **Yes** | Yes (Saxo Bank A/S, DK) | **No deposit, no KYC** for SIM: developer-portal form; **SIM account lives 20 days**, then re-sign-up | REST + streaming websocket; OAuth2 (24-h dev token for quick tests; SIM app key + refresh tokens, 20-min access tokens) | Stocks/ETFs (EU incl. Euronext Lisbon, US), FX, futures, options, CFDs, bonds | FX real-time; **all non-FX prices delayed in SIM**; USD 100k virtual | 120 req/min per session & service group (HTTP 429) | Retail clients may use OpenAPI for personal use; SIM needs no app approval; live needs approval + developer terms | **Yes** (HTTPS; OAuth refresh can be headless once a refresh token exists) | Free |
| **Interactive Brokers (paper)** | Yes | Yes (IB Ireland serves PT) | **Live account must be approved (full KYC); funding not required** for the paper login; 30-day free trial has **no API support** (IBKR: "Trial accounts are not supported for any of our API offerings") | TWS API (socket to TWS/IB Gateway, Java app) or Client Portal Web API (local gateway + browser login) | Everything (global stocks, ETFs, options, futures, FX, bonds) | Best: real market prices and sizes plus IBKR commissions; unfunded accounts get **delayed L1 + historical only** | TWS API ~50 msg/s | API use normal; market data per exchange licence | Possible but heavy: IB Gateway + IBC + Xvfb (e.g. `gnzsnz/ib-gateway` Docker); IBKR does not support truly GUI-less sessions | Free (paper); real-time data costs money |
| **Capital.com** | Yes | Yes (Capital Com SV/EU entity) | Demo with email; **2FA needed to generate API key** | REST + websocket; API key + custom password → `CST`/`X-SECURITY-TOKEN`, sessions 10 min | **CFDs only** (shares, indices, FX, commodities, crypto) with leverage | Spread + overnight fees modelled like live; demo balance adjustable (`/accounts/topUp`, max 100k) | 10 req/s; positions/orders 1 per 0.1 s and **1,000/h in demo**; session 1/s | Explicitly allows third-party/AI tools at user's risk (publishes its own MCP server, trading off by default) | Yes | Free |
| **IG** | Yes | Yes | **Needs a live IG account first** (demo created from the live login) | REST + Lightstreamer; API key + session | CFDs / spread bets; "shares trading available but without share price information" via API | Live-like | Demo quotas lower than live (live: 60 non-trading/min/app, 100 trading/min/account, 10k historical points/week) | Standard | Yes | Free |
| **Trading 212** | Demo endpoint exists (`demo.trading212.com/api/v0`, beta) | Yes | Account + API key | REST, HTTP Basic (key:secret) | Invest/ISA cash stocks/ETFs only | Demo practice account | Per-endpoint, per-account | **API Terms (published 17 Oct 2025) §4.2(a): "expressly prohibited from using our API for Algorithmic Trading purposes"**, defined as any computer algorithm determining order parameters; licence "for testing purposes", personal use; market data not real-time, no redistribution → **excluded for an autonomous bot** | Yes | Free |
| **OANDA** | Not for PT | **No API**: PT residents are served by OANDA TMS Brokers S.A.; v20 is "available to all divisions except OANDA Global Markets and OANDA TMS BROKERS S.A." | — | — | — | — | — | — | — | — |
| **cTrader Open API** (IC Markets EU, Pepperstone EU demos) | Yes | Yes (EU entities) | Broker demo (email/phone) + **Spotware app registration reviewed manually** | Protobuf/JSON over TCP/websocket, OAuth2 (redirect URI); `OpenApiPy` (Twisted) | FX & CFDs | Broker demo feed | Per-connection message limits | Personal app OK | Yes | Free |
| **MetaTrader 5 demo** | Yes (many brokers) | Yes | Broker demo | `MetaTrader5` Python package is **Windows-only** and drives a running MT5 terminal | FX/CFDs | Broker demo | — | Broker-specific | Only via Wine + Xvfb bridges (`mt5linux`): fragile, unofficial | Free |
| **Binance demo / spot testnet** | Yes | PT residents can use Binance, but **our box egress is US**: probes returned HTTP 451 "restricted location" | Demo trading needs a Binance account (KYC); testnet uses a separate login | REST/WS HMAC/Ed25519 | Crypto | Demo mirrors live book; testnet book is synthetic and thin | Weight-based | Exchange ToS | **Blocked from the box** (would have to run on a PT machine) | Free |
| **Bybit testnet** | Yes | — | Testnet account | REST/WS HMAC | Crypto derivatives | Thin testnet book | — | — | **Blocked from the box** (HTTP 403 CloudFront country block) | Free |
| **Kraken Futures demo** | **No longer**: `demo-futures.kraken.com` now redirects to kraken.com (probe 21 Oct); support article (updated 7 Jul 2026) announces the decommissioning | — | — | — | — | — | — | — | — | — |
| **Tradier** | Sandbox | Depends on its permitted-country list | Needs a Tradier brokerage account (KYC) | REST bearer | US stocks/options | Delayed sandbox data | — | — | Yes | Free sandbox |
| **DEGIRO / Lightyear** | **No public API** (DEGIRO help centre: no API, cannot connect to other apps; Lightyear: no developer offering) | — | — | — | — | — | — | Unofficial wrappers use private endpoints → excluded | — | — |

Network note (measured 21 Oct 2026 ~22:50 Lisbon): the box egresses from a **US IP** (ipinfo: Washington, US). Alpaca, Saxo SIM, Capital.com demo and Trading 212 demo endpoints answered; Binance (451) and Bybit (403) refuse us. Any EU broker may also treat a US-IP API session on a Portugal-resident account as suspicious. This is one more reason to prefer Alpaca, a US broker that targets global API users, for the box.

## 2. Recommendation

1. **Primary: Alpaca Paper Only account** (proof-of-concept broker).
   - It is the only option with all four properties: email-only sign-up, a free and permanent paper account, a first-class Python API that runs headless on the box, and asset coverage matching report v3 (the H-EV3M buyback basket is US single stocks; SPY/QQQ; ETH/USD crypto).
   - Its IEX real-time data is the same venue as our licensed free history (D-095), so the signal data and the fill data come from the same source.
   - Known optimism: no slippage, no market impact, no dividends, unlimited size at the touch. Every reported result therefore also gets a **cost-adjusted shadow P&L** (spread + 5 bp + modelled impact) and the existing benchmark, and the demo is never presented as proof of edge.
2. **Secondary (optional, later): Saxo OpenAPI SIM** for European/multi-asset execution tests (Euronext Lisbon, EU ETFs, FX).
   - Downsides: the 20-day lifetime breaks continuity, and non-FX prices are delayed.
   - Use it for adapter testing and EU order mechanics, not as the main track record.
3. **If Tiago ever wants a path to real money with the same code: Interactive Brokers.**
   - It needs a full live application (KYC, no deposit needed for paper). The paper account is then permanent and the most realistic (real prices/sizes, real commissions).
   - Cost: Java IB Gateway + IBC + Xvfb on the box, and delayed data unless funded with data subscriptions.
   - Do not start here.
4. **Not recommended:**
   - Trading 212: its terms ban algorithmic trading through the API.
   - XTB: no API.
   - OANDA: no API for PT.
   - DEGIRO / Lightyear: no API.
   - MT5: Windows/Wine.
   - Kraken demo: decommissioned.
   - Binance / Bybit: geo-blocked from the box and need exchange accounts.
   - Capital.com / IG: CFD-only, leveraged products where most retail accounts lose money; Capital.com's API is otherwise good and AI-friendly, and could be a third track for leveraged/multi-asset ideas later, by explicit decision.

## 3. What Tiago would have to do (Alpaca; he does it himself, the agent never signs up for him)

1. Open `https://app.alpaca.markets/signup`, register with his e-mail and a strong password, and read and accept the terms himself.
2. Confirm the e-mail and **activate MFA** (required before any API use).
3. **Do NOT apply for a live account** (skip the ID/KYC step; the paper-only account is enough).
4. Optional: in the dashboard, "Open New Paper Account" with a starting balance of **10,000 USD** (the default is 100,000; a smaller book makes sizing comparable with PAPER-v3-001, which uses €10,000).
5. In the Paper account, "API Keys" → **Generate**, and copy the Key ID and Secret (the secret is shown once).
6. Hand the two values over **only through the approved secret path**: written by him into `~/.config/invest-agent/env` on the box (`chmod 600`) as `ALPACA_PAPER_KEY_ID=` and `ALPACA_PAPER_SECRET_KEY=`, or via a platform secret. Never in chat, e-mail, GitHub or the report.
7. Approve in writing: (a) the adapter design below, (b) the numeric limits in §4.3, (c) the start date (proposal: after the pilot week, from 28 Oct 2026, together with report v3 going live).

Saxo SIM (optional): developer.saxobank.com → "Create your OpenAPI Developer Account" (form, 20-day SIM account). Later, register a SIM application to get AppKey/Secret for refresh tokens.

## 4. Integration design (draft; NOT implemented)

Fits the existing code: `agent/prices/` (provider-neutral price interface, IEX daily bars), `agent/paper/ledger.py` (hash-chained JSONL, state replayed from the chain), `agent/paper/sizing.py` (half-Kelly, tier caps, −20% brake / −30% stop), `scripts/daily_report_v3.py` (portfolio **PAPER-v3-001**, €10,000 simulated).

### 4.1 Module layout
```
agent/broker/
  __init__.py
  interface.py      # BrokerAdapter Protocol: clock(), account(), positions(), open_orders(), submit(OrderIntent),
                    #   cancel(id), cancel_all(), fills(since)
  guard.py          # endpoint allow-list, account-type assertion, kill switch, pre-trade risk gate
  alpaca_paper.py   # implementation; ONLY paper host compiled in
  saxo_sim.py       # optional later
  reconcile.py      # broker state vs ledger replay
scripts/broker_run.py  # one daily rebalance run, dry-run by default (--submit to send to the DEMO account)
tests/test_broker_*.py # recorded fake responses; no network in tests
```
`PAPER-v3-001` stays untouched (rule: never alter original records). The demo account gets its **own** hash-chained ledger `studies/paper/broker_PAPER-ALPACA-001.jsonl`, opened with the account's starting balance, rules and benchmark.

### 4.2 Hard guard against live endpoints (defence in depth)
1. **No live host string in the code.** Constants are `PAPER_TRADING = "https://paper-api.alpaca.markets"` and `MARKET_DATA = "https://data.alpaca.markets"` (read-only). A test fails if `api.alpaca.markets` appears without the `paper-` prefix anywhere in `agent/`.
2. **Host allow-list at the HTTP layer:** every request URL is parsed and refused (`LiveEndpointRefused`) unless the host is in `{paper-api.alpaca.markets, data.alpaca.markets}` (Saxo: path must start with `/sim/openapi/`). Redirects are disabled.
3. **Account assertion on start:** `GET /v2/account` must return a paper account (Alpaca paper account numbers start with `PA`). Anything else → kill switch, no orders.
4. **Environment hygiene:** refuse to start if any `APCA_API_BASE_URL`, `ALPACA_LIVE_*` or `*_LIVE_*` variable is set. Credentials are read only from `ALPACA_PAPER_KEY_ID`/`ALPACA_PAPER_SECRET_KEY`.
5. The **`--submit` flag** is needed to send even demo orders; the default is dry-run (intents written, nothing sent).
6. Switching to real money is **not a config change**: it would need a new adapter, a new decision-log entry and Tiago's explicit written approval.

### 4.3 Credentials
- Loaded only via the existing `settings.load` from `~/.config/invest-agent/env` (0600 enforced; the process env wins). Never passed on the command line, never logged, and redacted from exception text (same pattern as the EODHD adapter, D-092).
- `.gitignore` already blocks `*secret*`, `*token*`, `.env*`. The sync gates (gitleaks plus value comparison) get the two variable names added.
- Keys are paper-only. If Tiago ever creates live keys they must never be put on the box.

### 4.4 Order-size limits (pre-trade risk gate, all must pass)
Numbers follow D-093/D-096 and remain Tiago's to change.
- Weight per position from `sizing.size()`: ≤ ½ Kelly on the shrunk edge, then the tier caps: validated ≤ 20% NAV, dev_supported ≤ 5% (H-EV3M today), exploratory ≤ 3% each and ≤ 15% in total. "No position" is the default.
- **Drawdown brake** (on demo equity vs its own peak):
  - at ≤ −20%: no new entries and positions scaled to 50%;
  - at ≤ −30%: flatten everything and lock until Tiago reviews.
- Hard caps:
  - cash account semantics (no margin, no shorting, no options in v1);
  - gross exposure ≤ 100% NAV;
  - single order ≤ 10% NAV;
  - ≤ 30 orders/day;
  - daily turnover ≤ 50% NAV;
  - symbols only from the report v3 universe allow-list.
- Execution:
  - **limit orders only**, priced within ±0.5% of the latest IEX quote (no market orders), time-in-force `day`;
  - no orders in the first and last 15 minutes of the US session;
  - crypto only via the exploratory tier.
- Idempotency: `client_order_id = sha256(ledger intent record)[:32]`, so a retry can never double-submit.

### 4.5 Kill switch
- **Manual triggers:**
  - the file `state/BROKER_KILL` exists, or `INVEST_AGENT_BROKER_KILL=1`;
  - or Tiago writes "PARA" / "STOP", and the agent creates the file.
- **Automatic triggers:**
  - the −30% stop;
  - a reconciliation mismatch;
  - ≥ 3 rejected orders in a run;
  - an unexpected account type or host;
  - clock skew > 5 s versus the broker clock;
  - repeated HTTP 429/5xx.
- **Effect:** `cancel_all()`, no new submits, a `kill` record in the ledger, and a red line at the top of the next daily report. With the stop trigger it also flattens. Re-arming needs Tiago's explicit message, logged in DECISION_LOG.

### 4.6 Ledger (hash-chained, via `agent.common.hashchain`)
Record types:
- `open` (account id hash, start balance, rules, benchmark);
- `intent` (asset, side, qty, limit price, weight, sizing calc, tier, thesis id, report date);
- `submit` (client_order_id, request hash, UTC + Lisbon time);
- `ack` / `reject` (broker id, status, message);
- `fill` (broker fill id, qty, price, fees = 0 reported plus modelled cost);
- `cancel`;
- `mark` (daily broker equity, ledger-replayed equity, benchmark, drawdown);
- `reconcile` (diffs);
- `kill` / `rearm`.

Broker responses are stored as field subsets, not raw dumps. Intents are written **before** submission, so the chain proves what was decided before the outcome.

### 4.7 Reconciliation
- After each run, and again at 22:00 Lisbon:
  - compare broker `positions` and `cash` against the ledger replay (qty tolerance 1e-6; cash tolerance 0.01 USD);
  - compare broker fills against IEX quotes at fill time, measuring how optimistic the simulator is.
- Mismatch → kill switch plus a report section. A weekly summary compares:
  - demo equity;
  - shadow equity after modelled costs;
  - PAPER-v3-001;
  - the benchmark (SPY total return).

### 4.8 Schedule and report
- One rebalance per US trading day, at about 15:00 Lisbon (10:00 ET), using **only** the decisions in that morning's report v3. No intraday trading: there is no tested intraday edge, and rate limits plus simulator optimism would make the numbers meaningless.
- Report v3 gets a short "Conta demo (Alpaca, dinheiro fictício)" block:
  - equity, P&L since start, versus benchmark and versus the cost-adjusted shadow;
  - open positions with thesis status;
  - anything that went wrong.

### 4.9 Acceptance before first demo order
- Unit tests for the guard: live host refused; redirect refused; non-PA account refused; kill file blocks; caps enforced; idempotent retry.
- A dry run for 3 days (intents only).
- A first read-only connection (account and clock only).
- Then `--submit` on Tiago's approval.

## 5. Risks
- **Demo optimism.** Alpaca paper ignores slippage, impact, queue position and dividends, and fills any size; paper P&L overstates live P&L. We publish the cost-adjusted shadow alongside it, and paper P&L is never used as statistical evidence of edge (that still comes from the pre-registered studies and holdouts).
- **Short sample.** A few months of demo trading cannot tell skill from luck. With a Sharpe of 0.5, 6 months of returns have a t-stat ≈ 0.35. The demo tests the machinery (signals → orders → risk → reconciliation), not the edge.
- **Overfitting to the demo.** Tuning strategies on demo results would be selection on noise. Changes still go through pre-registration.
- **Behavioural risk.** "Multiply as fast as possible" pushes towards leverage. Leverage and CFDs are excluded in v1; the brake rules apply even with fake money, so the habits are right.
- **Operational and security risk.** Key leakage (mitigated: paper-only keys, 0600 env, gitleaks); broker API changes (Trading 212 is beta; Alpaca changes docs often); the box's US IP; terms can change. The terms are re-checked before go-live.
- **Regulatory.** Personal paper trading needs no licence. A future live step would be Tiago's own account and decisions; the bot is decision support, and orders on a real account need his explicit approval each time until a separate decision says otherwise.
- **XTB workarounds** (cookie/serviceTicket, private websocket) are refused: they would bypass access controls and could get the account closed.

## 6. Sources (accessed 21 Oct 2026)
- XTB help centre "Do you offer API?" (updated 2025-03-14): https://www.xtb.com/en/help-center/our-platforms-4/do-you-offer-api ; XTB company news 13 Mar 2025 "xAPI withdrawal – 14.03.2025": https://www.xtb.com/en/company-news?page=72 ; XTB "automation tools": https://www.xtb.com/en/help-center/our-platforms/does-xtb-offer-investment-automation-tools ; X Open Hub xAPI docs: https://xopenhub.pro/api/xapi-protocol-documentation/ ; community threads: https://github.com/pawelkn/xapi-python/issues/12
- Alpaca Paper Trading docs: https://docs.alpaca.markets/us/docs/paper-trading ; registration: https://alpaca.markets/learn/register-on-alpaca ; Terms: https://files.alpaca.markets/disclosures/library/TermsAndConditions.pdf
- IBKR free trial: https://www.interactivebrokers.com/en/trading/free-trial.php ; paper account lesson: https://www.interactivebrokers.com/campus/trading-lessons/how-to-open-an-ibkr-paper-trading-account/ ; API & trial FAQ: https://www.interactivebrokers.com/docs/third-party-integrations/general-third-party-frequently-asked-questions.md ; countries (IB Ireland): https://www.interactivebrokers.ie/en/accounts/open-account-country-list.php
- Saxo: SIM login (20-day lifetime): https://developer.saxobank.com/sim/login/ ; security/tokens: https://developer.saxobank.com/openapi/learn/security ; personal use (updated 2026-10-15): https://openapi.help.saxo/hc/en-us/articles/4416505486481 ; delayed SIM quotes: https://openapi.help.saxo/hc/en-us/articles/4416934340625 ; rate limiting: https://www.developer.saxo/openapi/learn/rate-limiting
- Capital.com Public API: https://open-api.capital.com/ ; demo API help (updated 2026-08-28): https://help.capital.com/hc/en-us/articles/6630827886226
- IG Labs getting started: https://labs.ig.com/gettingstarted
- Trading 212 API environments: https://docs.trading212.com/api/section/general-information/api-environments ; API Terms (17 Oct 2025): https://www.trading212.com/legal-documentation/API-Terms_EN.pdf
- OANDA v20 introduction: https://developer.oanda.com/rest-live-v20/introduction/ ; OANDA division finder: https://help.oanda.com/eu/en/faqs/oanda-division.htm
- cTrader Open API: https://help.ctrader.com/open-api/ ; https://github.com/spotware/OpenApiPy
- MetaTrader 5 Linux: https://www.metatrader5.com/en/terminal/help/start_advanced/install_linux
- Binance demo mode docs: https://developers.binance.com/docs/binance-spot-api-docs/demo-mode/general-info
- Kraken API testing environment (updated 2026-07-07): https://support.kraken.com/articles/360024809011-api-testing-environment-derivatives ; https://docs.kraken.com/exchange/guides/futures/introduction
- Tradier: https://docs.tradier.com/docs/getting-started ; DEGIRO: https://www.degiro.com/uk/helpdesk/trading-platform/does-degiro-offer-api
