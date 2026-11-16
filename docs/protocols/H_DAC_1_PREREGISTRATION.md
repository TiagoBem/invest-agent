# H-DAC-1 pre-registration (D-155, 9 Nov 2026)

Frozen companion of `H_DAC_1_PREREGISTRATION.json` (the JSON is the source of truth; never edit it, register H-DAC-2
instead).

- **Hypothesis.** The adversarial debate improves forecasts: post-debate Brier < blind round-0 Brier on the same
  live thesis.
- **Test.** d = Brier(pre) − Brier(post) per settled live thesis; bootstrap (10 000 resamples, seed 19) 95% CI of
  mean(d). Pass: n ≥ 60 and lower bound > 0. Fail at n ≥ 60: the default mode becomes Leve.
- **Secondary, descriptive only.** Winner vs the automatic answer on the same day; Westworld key days (chosen with
  hindsight, never decisive).
- **Code.** `python3 -m agent.evaluation.bot_board --refresh` writes `debate/placar.json` with an `h_dac_1` block.
- **Why now.** Designed on 26 Oct (D-106..D-109) but never registered (audit 9 Nov). Registered before the first
  tournament-format debate (10 Nov).
