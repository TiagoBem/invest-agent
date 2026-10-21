# H-EV3M one-shot holdout protocol (DRAFT, frozen 21 Oct 2026; NOT opened, needs Tiago's authorisation)

**Hypothesis:** H-EV3M, buyback intensity top decile (primary) and top quintile (secondary). Signal: `px_monthly.corporate_pit` (plan amendment A1). Development result: `reports/study_PX1A1_2026-10-21.json` and `reports/redteam_PX1A1_EV3M_2026-10-21.json`.

**Window:** formations 2024-10-31 .. 2026-08-31, so holding months run 2024-11 .. 2026-09 (23 months). Prices come from IEX HIST month-end bars. These are built in the cache but no study has read them for this hypothesis.

**Code:** `scripts/study_px1.py --amend-a1` logic, unchanged except for `Panel(first="2024-09", last_month="2026-09")`. Costs are 25 bps per unit of turnover. The −30% delisting stress also applies.

**Single pre-fixed rule (q10 primary):**
1. Net mean active return vs the EW universe is > 0.
2. Newey-West t (lag 1) > 1.65, one-sided 5%. This is lower than the development t > 2 because 23 months give low power.
3. The same rule holds with the delisting stress.
4. The populated-universe benchmark mean is > 0.

- PASS: the paper basket can move from grade B− to grade B (validated OOS), with the 20% validated cap still subject to Tiago's limits.
- FAIL: the basket exits the paper portfolio, and H-EV3M is recorded as rejected out of sample.
- q5 is reported but does not change the verdict.

**Power warning:** with the development effect (+6.4%/yr, monthly sd of active ≈ 1.6%), 23 months give an expected t of about 1.6; if the true effect is half as large (usual post-publication decay), about 0.8. A true effect can therefore easily fail this rule. A failure is evidence against a large effect, not proof that there is none. The alternative is to wait for more prospective months. The paper ledger accumulates them from 21 Oct 2026.

**Procedure:**
1. `registry.touch_holdout("H-EV3M", ...)` before computing.
2. Run once.
3. Run `record_holdout_result` once.
4. Commit before any interpretation.
