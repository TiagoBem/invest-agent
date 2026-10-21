# Red team — H-NT2 (2026-10-21)

Generated 2026-10-21T01:56:52+01:00 (Lisbon), code `36a76ac`. Uncounted diagnostics.

```
Red team for H-NT2 (rule in plan CALNT-2026-10-21; uncounted): N1 within ln-size deciles; N2 excluding loss firms;
N3 placebo: firms whose NT is filed AFTER the outcome (and none before the origin) vs never-NT firms; N4 subperiods.
```

| check | rev: diff (t, yrs+) | eps: diff (t, yrs+) |
|---|---|---|
| base | -0.0510 (t -4.54, 1/11 yrs > 0) | -0.1494 (t -2.77, 2/11 yrs > 0) |
| N1_size_deciles | -0.0494 (t -4.90, 1/11 yrs > 0) | -0.1664 (t -2.44, 3/11 yrs > 0) |
| N2_ex_loss | -0.0500 (t -3.78, 1/11 yrs > 0) | -0.1662 (t -3.65, 2/11 yrs > 0) |
| N3_placebo_future_nt | -0.0211 (t -2.61, 3/11 yrs > 0) | -0.2283 (t -3.75, 1/11 yrs > 0) |
| N4_2012_17 | -0.0650 (t -5.57, 0/5 yrs > 0) | -0.1618 (t -2.24, 1/5 yrs > 0) |
| N4_2018_23 | -0.0393 (t -2.23, 1/6 yrs > 0) | -0.1391 (t -1.64, 1/6 yrs > 0) |

Reading: the hypothesis predicts NEGATIVE differences. A placebo (N3) as negative as the base means the NT flag marks a firm type.
