# Policy-path proxy, EX-99.1 model surprise and BLS baseline (after the DAC r3 dual abstain, 28 Oct 2026)

QNT and MAC abstained in r3 (28 Oct). They cited four gaps: no policy odds, EX-99.1 levels without a consensus, no prior BLS vintage, and TLT and UST10Y being the same duration channel. This note records what was added with licence-cleared inputs only, and what is still a gap. [repo]

## 1. Fed policy path: `T:fed:implied:h15:*` (proxy, not odds)
- **Source:** Fed Board H.15 via the existing DDP adapter (`agent/adapters/fed_ddp.py`, D-095; public domain, cite the Board). Series: EFFR (`RIFSPFF`) and the 1m/3m/6m/1y/2y/10y CMT yields already on the allowlist. No new network call.
- **Keys** (session = latest H.15 day with EFFR, 3m, 6m and 1y; `available_at` = the next day at 00:00 New York):
  - `spread:<tenor>_effr:<day>` (bp)
  - `fwd:3m6m|6m12m|1y2y:<day>`: simple-interest forwards in %, with `minus_effr_bp` and `steps_25bp_equiv` in meta
  - `chg1d|chg5d:<tenor>_effr:<day>` (bp)
  - `chg1d:2s10s:<day>`: separates front-end repricing from the 10y duration channel
- **Caveats** (carried in each output's meta): bills include term premium, bill supply and the bill–OIS basis. CMT yields are bond-equivalent. `is_probability=False`.
- **Still blocked:**
  - CME FedWatch: CME data terms forbid collection, derivative works and AI/ML use.
  - Atlanta Fed Market Probability Tracker: built on CME SOFR options under CME permission, so the same restriction applies.
  - FRED: ADR-0001.
  - NY Fed Markets API (EFFR/SOFR): **registered on 28 Oct (D-118)** after Tiago authorised AI use. See §1b. It publishes realised rates, not futures or options, so it does not supply odds.

## 1b. NY Fed reference rates: `T:rates:nyfed:*` and `T:fed:implied:nyfed_h15:*` (D-118; realised rates and proxies, not odds)
- **Source:** Federal Reserve Bank of New York Markets Data API, contract `nyfed_markets`. Terms of Use, Reference Rates section: use and distribution are allowed with the prescribed notice; no endorsement may be implied; derived values are labelled. The terms do not address AI use; Tiago authorised it on 28 Oct ~14:30 Lisbon. The contract carries a dated change record, so a replay before that time sees `allowed_ai_use=None`.
- **Adapter:** `agent/adapters/nyfed_markets.py`. One keyless request per run (`/api/rates/all/search.json`, last 120 days), cached as `data-cache/nyfed/rates_all_<day>.json` with a sha256 manifest. Network only when `INVEST_AGENT_DAILY_BOX_ENV=1`; otherwise the latest cached file is read; no file → gap `nyfed: …`.
- **Availability:** overnight rates for day D are published the next business day (~08:00–09:00 ET): `available_at` = next weekday 09:30 New York. SOFR Averages/Index dated D: D 08:30 New York. US holidays are not modelled.
- **Keys** (`<day>` = latest EFFR effective date at the cutoff):
  - `T:rates:nyfed:<sofr|effr|obfr|tgcr|bgcr>:<day>`: published rate; meta has p1/p25/p75/p99, volume, the target range (EFFR) and the revision flag
  - `T:rates:nyfed:series:<type>` and `T:rates:nyfed:series:target_range`
  - `T:rates:nyfed:sofr_avg30|avg90|avg180|sofr_index:<date>`: backward-looking compounded averages
  - Derived: `spread:sofr_effr`, `dispersion:sofr|effr` (p99−p1, with p75−p25 in meta), `chg1d|chg5d:sofr|effr`, `target_range` (midpoint; meta: last range change in the window), `effr_minus_floor`, `sofr_minus_avg30`
  - `T:fed:implied:nyfed_h15:spread:<tenor>_sofr:<h15 day>`: H.15 CMT minus SOFR on the same day
  - `T:fed:implied:nyfed_h15:fwd_minus_mid:<3m6m|6m12m|1y2y>:<h15 day>` and `spread:3m_mid`: H.15 forwards / 3m minus the target-range midpoint, with `steps_25bp_equiv` as a scale
- **Packet:** `evidence_keys.nyfed`, block `nyfed_rates`, `fed_policy.nyfed_keys`, `fed_policy.target_range`, `fed_policy_path.nyfed_anchor_keys`, and an `E:source_status:nyfed_markets` item.
- **Labels:** every output has `proxy=True`, `derived=True` where computed, `is_probability=False`, and the NY Fed notice in meta. `fed_policy.policy_odds` stays `null`.
- **What it closes and what it does not:** the H.15 path is now measured against the administered anchor (target-range midpoint) and against SOFR, the same overnight rate that CME SOFR futures settle on. That removes the "EFFR level only" weakness. It is still not a probability: bills carry term premium, supply effects and the bill–SOFR basis. Meeting-by-meeting odds would need SOFR or fed funds futures, and those stay licence-blocked (CME).

## 2. EX-99.1 surprise without the street: `T:sec:8k:ex99:<ACC>:<metric>:*`
- **Module:** `agent/daily/earnings_baseline.py`. This is the WC2 / D-046 path. Yahoo, Zacks and third-party calendars are not used.
- **History:**
  - The issuer's own SEC companyfacts XBRL. These snapshots are already in `data/snapshots`. On a box-env run, `ensure_companyfacts` fetches them for 8-K calendar CIKs that have none (licence checked first; capped at 12; 0.2 s between requests).
  - Point in time: only facts with `filed` strictly before the 8-K acceptance date.
  - Fallback: the same fiscal quarter of the prior year from an earlier EX-99.1 vintage (v2 numeric facts).
- **Keys:**
  - `est:srw` and `surprise:srw`: E = Q(t−4).
  - `est:srw_drift` and `sue:srw_drift`: Foster / Bernard–Thomas SUE. Needs at least 4 seasonal differences; uses up to 8.
  - `yoy_stated`: the issuer-stated YoY %, quoted from the release; not an estimate.
  - `T:sec:8k:next_window:<CIK>`: cadence estimate of the next release window.
  - Every model output carries `is_estimate=True`.
- **Guards:**
  - Sub-line revenue: no baseline.
  - Adjusted (non-GAAP) EPS: no baseline, because XBRL is GAAP only.
  - A/Q(t−4) outside [0.4, 2.5]: no surprise is emitted.
  - The XBRL Q(t−4) is cross-checked against the prior value implied by `yoy_stated`. A difference above 3% is flagged.
- **Live check, 28 Oct packet events, temp base:**
  - Scorable: CHE, NVR, DECK, ELV (revenue), META, MEDP, CNC (EPS).
  - The stated-YoY cross-check agrees within 0.03% for CHE, DECK, META and MEDP, and within 1.3% for ELV.
  - Gaps: CNC revenue (sub-line), INTA (sub-line revenue and adjusted EPS), COR (no parsed facts).

## 3. BLS
- `load_bls` writes today's vintage atomically, with a `.meta.json` sidecar (sha256, api, time).
- When no earlier daily vintage exists, revisions use the pinned studies vintage (`bls:v1:2017-2026`, retrieved 20 Oct) as a seed. It covers CPI-U SA, payrolls and the unemployment rate. `revision_baseline_kind` says which baseline was used.
- `T:macro:bls:surp:<SERIES>:<MONTH>` is the latest change against the mean and stdev of the prior 12 changes. It is a model expectation, labelled `is_estimate`; there is still no street consensus.
- The vintage directory can be overridden with `INVEST_AGENT_BLS_VINTAGE_DIR`. A test that used to call the live BLS API and write into the real cache is now stubbed.

## Update 28 Oct 2026 night (D-120..D-123)
- **Policy odds:** the licence gap is narrowed, not closed. Polymarket prediction-market probabilities per Fed/ECB meeting bucket (`T:odds:polymarket:*`, D-120) now fill `fed_policy.policy_odds` and `ecb_policy.policy_odds`, labelled as prediction-market prices. CME FedWatch, Atlanta Fed MPT and FRED stay blocked; the H.15 and NY Fed blocks stay proxies.
- **Positioning:** CFTC TFF net positions for the rates, FX and equity-index futures behind TLT/IEF/FXE/UUP/SPY/QQQ (`T:positioning:cftc_tff:*`, D-121), descriptive only.
- **Narrative:** X post-count attention and story headlines from an agent drop (`T:narrative:x:*`, D-122), never odds.
- **H.15 freshness:** the daily build now refetches the DDP package when the cached one is from an earlier day or older than 6 h (D-123a).
- **EX-99.1:** parser v3 gives CNC and INTA total-revenue and GAAP-EPS baselines; COR's 21 Oct EX-99.1 is an acquisition release with no quarter figures (D-123b).
- **Residual honest gaps:** street consensus (no licence-cleared source, D-046); GDELT DOC API empty or HTTP 429 from the box; FXE has no IEX trade on 16 and 21 Oct; BLS revisions for two series start from the 28 Oct vintage; WBA has no current ticker; the ECB decision enters only after the 13:15 Lisbon release via `scripts/dac_repack.py`.
