# Red team — S2 H-J8 spanning passes (2026-10-21)

Generated 2026-10-21T01:33:46+01:00 (Lisbon), code `8bb157f`, plan `RT-S2-2026-10-21` (H-J8R, 4 trials) registered before the run. Holdout months ≥ 2024-01 dropped.

```
Adversarial review of the S2 H-J8 spanning passes (world_ex_us/emerging x value/low_risk). --register-only | --run.

Counted trials (H-J8R, registered before running): the 4 passing cells re-estimated in the INDEPENDENT pre-2005 period
(first JKP month .. 2004-12) with cost-consistent regressors; gate: alpha > 0, Holm(4) two-sided p < 0.05.
Uncounted diagnostics (all on 2005-01..2023-12, holdout months >= 2024-01 dropped):
 D0 cost consistency: S2 used regressors NET of running costs, so a short quality hedge (beta < 0) *earns* its cost
    back inside alpha. Corrected: gross regressors and |beta| x cost subtracted (the hedge must be paid for).
 D1 benchmark choice: alpha vs market + ALL 12 other JKP themes.  D2 subperiods.  D3 stress costs (2x).
 D4 per-country independent cross-section (developed ex-US countries individually).  D5 trial-count haircut over all
    registered JKP trials (Bonferroni).  Look-ahead: JKP returns are realised returns of portfolios formed on lagged data;
    regression is contemporaneous attribution, not a forecast — no timing look-ahead, but factor DEFINITIONS are ex post.
```

| cell | S2 as run (net regressors) | D0 cost-consistent | H-J8R pre-2005 (Holm p) | D1 vs all themes | D2 05-14H1 / 14H2-23 | D3 stress 2x | D4 countries α>0 / t>2 | D5 Bonferroni p |
|---|---|---|---|---|---|---|---|---|
| world_ex_us:value | +3.71% (t 3.89) | +3.71% (t 3.89) | +5.74% (t 2.69), 228m, p 0.028 ✅ | -7.39% (t -23.29) | +4.59% (t 3.83) / +2.35% (t 1.88) | +1.32% (t 1.39) | 19/22 · 3 | 0.008 |
| world_ex_us:low_risk | +2.30% (t 3.04) | +2.01% (t 2.66) | +3.38% (t 1.91), 228m, p 0.133 ❌ | -10.04% (t -23.02) | +1.00% (t 0.91) / +2.13% (t 2.27) | +0.67% (t 0.88) | 12/22 · 2 | 0.586 |
| emerging:value | +4.18% (t 3.80) | +4.18% (t 3.80) | +3.33% (t 2.01), 193m, p 0.133 ❌ | -4.25% (t -8.36) | +4.80% (t 3.94) / +2.74% (t 1.66) | +2.15% (t 1.95) | 19/22 · 3 | 0.011 |
| emerging:low_risk | +3.37% (t 3.88) | +3.20% (t 3.68) | +0.73% (t 0.39), 193m, p 0.699 ❌ | -6.47% (t -10.66) | +1.16% (t 1.25) / +3.57% (t 2.61) | +1.91% (t 2.20) | 12/22 · 2 | 0.017 |

D5 counts 74 registered JKP trials (H-J*). Paper long-short returns; implementable returns are lower (short-side borrow in EM especially).
