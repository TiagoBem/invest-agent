# Integration note: debate eval gate in the Westworld key-day flow (D-174)

For the maintainer of `scripts/historical_sim/keyday_tournament.py` and the drain scripts. Nothing in those files was
edited by D-174..D-178; this note says how to call the gate.

1. Before sealing a new key-day tournament (after `keyday reveal`), per series:
   `python -m agent.evaluation.debate_gate route --context westworld_keyday --target-type keyday:<series>`
   Exit 0 = `full_debate`, exit 3 = `cheap_path`, exit 2 = error (treat as full_debate and log).
   Or in Python: `from agent.evaluation.debate_gate import route; route("westworld_keyday", "keyday:eurusd")`.
2. `effective_route == "cheap_path"` (mode enforce): skip R1..Rn and F. Proposed shape: the blind round-0 theses of
   QNT and MAC are the survivors; the usefulness key (D-172) picks the winner; RSK signs SIZE; JUI checks the
   scoreable line. The answer still carries a directional p per series (owner doctrine). Record a ledger event
   `{"event": "policy", "key": "debate_gate", "route": "cheap_path", "evidence": <route.evidence>, "decision": "D-174"}`
   at seal time, as D-172 does for its policy, so answered key days stay auditable and untouched.
3. `full_debate`: unchanged D-156/D-172 tournament (continues while challenge still changes the decision).
4. Refresh the evidence after each answered key day: `python -m agent.evaluation.debate_gate report --write`.
5. `python -m agent.ops.procedures keyday-step <rid> --apply` already wraps reveal -> sync/next -> assemble/answer
   and prints the relay per role; it does not apply the gate itself.
