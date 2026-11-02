# Convocatória r5 (post-FOMC) — DAC 2026-10-28

- **Packet:** `00_pacote.json` sha256 `a13ba67cbb9276611c8b9eab649ff0d720705ace82e61e7ebcc508ed8399b1b4`, bundle `03138e3794991268477016b2205489c63d20ef81cb0116ceac26e9a46845264d`, cutoff 2026-10-28 18:16 Lisbon.
- **New since r4:** `fed_policy.statement_hook` status `fetched` (federalreserve.gov press release, public domain). Parsed facts: decision hold, target range 3-3/4 to 4 percent, vote 10–2 with two dissents preferring a 1/4 point hike (hawkish dissent). Statement sentences are a packet block, not a bundle evidence item (no source contract yet).
- **Unchanged gap:** `policy_odds` stays null — no licence-cleared policy-odds source (CME FedWatch not scraped, FRED not used). H.15 front-end proxy and NY Fed SOFR/EFFR remain anchors, not odds.
- **Timing decision:** no same-evening micro-round. The statement landed at 18:00 Lisbon; the US cash close is 20:00 Lisbon and no tactical submit path exists before the next 14:00 EXE cycle, so a verdict tonight adds no execution value over a fresh morning round. This packet is the post-FOMC baseline for the 09:30 DAC routine on 2026-10-29 (QNT + MAC blind, JUI on scorability), which refreshes prices for the post-statement session.
- **r4** archived in `archive_r4/` (0 tactical orders).
