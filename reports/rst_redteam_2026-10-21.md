# Red team — H-RST (2026-10-21)

Generated 2026-10-21T01:50:52+01:00 (Lisbon), code `1bd8439`. Post hoc, uncounted.

```
Red team for H-RST (uncounted diagnostics; written after reading the H-RST result, so it can only weaken it):
R1 size: difference within ln-size deciles (per year), then averaged; R2 excluding loss firms; R3 only 10-K/A filed in
the 3 years before origin; R4 placebo: firms whose FIRST 10-K/A comes after the outcome filing (future amenders) vs never
amended — if they also show larger errors, the effect is firm type, not information in the amendment; R5 subperiods.
```

| check | rev: diff (t, yrs+) | eps: diff (t, yrs+) |
|---|---|---|
| base | +0.0168 (t 5.71, 10/11) | +0.0251 (t 2.27, 8/11) |
| R1_size_deciles | +0.0127 (t 4.16, 10/11) | +0.0188 (t 1.81, 8/11) |
| R2_ex_loss | +0.0123 (t 3.09, 9/11) | +0.0380 (t 3.11, 10/11) |
| R3_last_3y | +0.0252 (t 5.93, 11/11) | +0.0772 (t 3.11, 9/11) |
| R4_placebo_future_amenders | +0.0273 (t 7.84, 11/11) | +0.1059 (t 8.51, 11/11) |
| R5_2012_17 | +0.0107 (t 2.27, 4/5) | -0.0006 (t -0.05, 2/5) |
| R5_2018_23 | +0.0219 (t 9.29, 6/6) | +0.0465 (t 3.61, 6/6) |

Reading: if R1 (size-matched) and R4 (placebo) are both large, the 10-K/A flag mostly marks a firm type; it is then a risk/uncertainty flag for forecast intervals, not new information and not a return signal.
