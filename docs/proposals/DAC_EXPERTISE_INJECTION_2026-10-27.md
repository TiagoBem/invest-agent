# DAC expertise injection from the lived hist-sim (27 Oct 2026)

Status: implemented (export + inject scripts), delivery by ORQ pending. Owner request: Tiago, 27 Oct 2026 —
"cada bot DAC fica o melhor do mundo no seu papel, fruto da simulação".

## 1. Honest tradeoff: host-central brain vs real multi-bot simulation

The lived pass (`studies/historical_sim/advanced_lived/`) uses **one host brain** that plays M0, QNT, MAC, ADV, JUI and
RSK in a single JSON answer per day. The real DAC bots (QNT, MAC, ADV, JUI, RSK, EXE) do **not** take part day by day.

| | Host-central (now) | Real bots in the loop |
|---|---|---|
| Independence of views | Weak: one mind writes all roles, so ADV rarely surprises QNT; correlated errors | Strong: separate contexts, genuine disagreement — the point of a debate |
| Role memory | None per bot; one shared ledger | Each bot accumulates its own context — but only within its context window / memory store |
| Throughput | ~7 s/day → ~14 h for 6997 days | ≥6 bot turns + ORQ routing per day; realistically 1–3 min/day → **5–15 days** wall clock, plus messaging rate limits |
| Cost / fragility | One process; timeouts fall back to rule_dac | 6× more turns; any one bot timing out stalls the day; partial days are hard to replay |
| PIT hygiene | One as-of packet enforced by the runner | Each bot must get the same as-of packet; bots carry live memory of 2026 that can leak into 2000 |
| Learning signal | Identical per day (Brier/hit per role is still computed per role) | Same scoring; the difference is *who* reads the feedback |

Key point: the bots do not "learn" by living days either. They are LLM agents without weight updates; their only durable
learning is **what is written into their memory / prompt**. A bot that lived 6997 days in chat would still have to
compress that into memory — the context window cannot hold it. So the per-bot result is, in both designs, a distilled
playbook. Including the real bots mainly buys **independent errors in the debate** (better debate quality), not more
durable knowledge per bot.

What we lose by not including them: (a) the debate signal is less adversarial than it could be; (b) role stats are
the host's performance *in that role*, not the specific bot's. What we gain: the full 26-year pass finishes in hours,
is replayable, and PIT-controlled.

Recommended hybrid (next step, optional): after the host pass, run **a sampled real-bot pass** (e.g. 1 day/week, ~1400
days, or the 40 hardest regime-change windows) where each bot answers its own role from the same packet. Compare their
Brier with the host-in-role stats; feed the differences back into each bot's playbook.

> Delivery log and current re-sync schedule (1,000 / 2,500 / 5,000 / 6,997 days): `docs/DAC_OPERATIONS.md` §6.4. Inject #1 at 438 days and #2 at 690 days were delivered and confirmed on 27 Oct 2026.

## 2. Why distil + inject

- Durable memory is the only mechanism: each bot gets `INJECT_<ROLE>.md` (≤800 words) into memory, plus the full
  `expertise/<ROLE>.md` as a reference file attached to the daily packet.
- Stats are per role and per series (hit, Brier, skill vs base, confidence bands, failure patterns, sizing/PnL buckets),
  computed from scored outcomes only — no outcome-picking.
- Hard PIT rules travel with every brief (never use post-as-of knowledge; leakage flag on host days).

## 3. Pipeline

```bash
python3 -m scripts.historical_sim.export_role_expertise      # -> advanced_lived/expertise/<ROLE>.md + .json
python3 -m scripts.historical_sim.inject_role_expertise      # -> INJECT_<ROLE>.md + EXPERTISE_INDEX.md (re-runs export)
```

Both are read-only on the run files (partial trailing JSONL lines skipped; state.json read with retry), safe mid-run,
and never touch the rule baseline `advanced/` unless `--root rule` is passed (then only `advanced/expertise/`).
Neither script sends anything; the ORQ delivers `INJECT_<ROLE>.md` to the matching bot (SendToAgent / memory) after
the owner approves.

## 4. Morning DAC packet (09:30 Lisbon)

For each role request in the DAC packet, attach:
1. `INJECT_<ROLE>.md` verbatim (≤800 words) as "role experience (hist-sim, paper, leakage-flagged)".
2. From `expertise/<ROLE>.md`, the sections "Headline stats" and "What works / failure modes" only.
EXE gets `INJECT_EXE.md` + RSK's sizing lines. The bot must cite these as priors and must not use them as evidence
for today's claims (evidence still comes only from the day's packet).

## 5. Re-sync cadence

Regenerate and re-deliver at **500, 1000, 2500, 5000 and done (6997)** lived days, and monthly afterwards. Each
re-delivery **replaces** the previous brief in bot memory (do not stack versions). `EXPERTISE_INDEX.md` records
`days_covered` and `generated_at` (Lisbon) for audit.

## 6. Known limits

- Stats are the host brain playing each role; not per-bot track records.
- Host days carry `parametric_leakage_risk` (2026 model knowledge of 2000s outcomes).
- Small series: us_mkt is monthly (n≈1/month) — no conclusions before n≥50.
- No GDELT (news) and no single-stock bars before IEX: news/technical/portfolio roles get no experience from this pass.
- ADV and RSK host overrides are sparse (ADV ~20% of days, RSK a handful); their stats are thin.
- Sim charges no fees/slippage; EXE PnL is gross.
