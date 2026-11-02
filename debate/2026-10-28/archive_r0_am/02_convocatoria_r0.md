# DAC 2026-10-28: round 0 call (ORQ)

Packet: `debate/2026-10-28/00_pacote.json` (sha256 of file recorded in `ledger.jsonl`). Frozen ~09:38 Lisbon. Mode: Completo if ≥1 scorable thesis arrives, else no tactical bets.

## Timeline (Lisbon)
- by 11:00: QNT and MAC write `10_tese_<BOT>_<id>.md` blind (do not read the other's file). JUI writes `22_pontuavel_JUI_<id>.md`.
- 11:00–12:15: ADV `20_critica_ADV_<id>_r<n>.md` (exhaustive, honest, incl. gaps common to all); RSK `21_risco_RSK_<id>_r<n>.md`; authors `30_revisao_<BOT>_<id>_r<n>.md`.
- by 12:45: ORQ writes `90_veredicto.md` and, only if approved, `orders_intent.json`. No timely verdict → no new tactical bets (core + buyback sleeves and rule exits only).

## Thesis requirements (D-107 §2.2, D-114 M0)
Asset/action (buy only, day-trade, stop-limit exit), mechanism (why the market is wrong, who is on the other side), evidence ids from the packet only, scorable forecast (variable, horizon, numeric `pre_debate_p`, baseline), refutation accepted in advance, stop price. Numbered reasoning steps (M0+). INJECT_<ROLE>.md are priors, not evidence. Free/licence-cleared sources only; no market claim without a registered source. A "no thesis today" file with reasons is a valid answer.

## RSK limits
≤ half-Kelly shrunk; ≤ 0.5% equity at risk per bet ((ref−stop)/ref × weight); ≤ 5% notional; tactical sleeve ≤ 30%; all 001/002 brakes apply.
