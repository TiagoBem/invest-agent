# Study F1 — SEC XBRL fundamental forecasting (2026-10-20)

Generated 2026-10-20T22:42:55+01:00 (Lisbon), code `89a3fb6`. Data: SEC companyfacts bulk (one request, 2026-10-20; `reports/data_vintages/sec_companyfacts_2026-10-20.json`). 43763 firm-years, 6366 firms; origins 2012–2023 evaluated, ≥ 2024 vault untouched.

Limitations: XBRL era only (2009+); current bulk file includes deregistered filers but coverage of firms that stopped filing early is incomplete; revenue tag per firm-year: features use the highest-priority tag reported for t−1 and t as of F_t; the outcome uses the highest-priority tag reported for t and t+1 in the F_{t+1} filing (3,078 rows switch tag); restatements handled by measuring growth on the t+1 filing's basis.

## Target rev

| model | n | MAE | rel MAE vs RW | years better | p (1-sided) | Holm p | 80% coverage | direction acc (majority) | passes |
|---|---|---|---|---|---|---|---|---|---|
| RW | 21965 | 0.1809 | 1.000 | 0/11 | n/a | n/a | 0.738 | n/a (0.672) | no |
| B1 | 21965 | 0.2144 | 1.185 | 0/11 | 0.9990 | 1.0000 | 0.745 | 0.654 (0.672) | no |
| B2 | 21965 | 0.1720 | 0.951 | 8/11 | 0.0131 | 0.0523 | 0.738 | 0.672 (0.672) | no |
| M1 | 21965 | 0.1685 | 0.931 | 10/11 | 0.0006 | 0.0047 | 0.735 | 0.665 (0.672) | **yes** |
| M2 | 21965 | 0.1693 | 0.936 | 11/11 | 0.0011 | 0.0066 | 0.736 | 0.666 (0.672) | **yes** |
| M3 | 21965 | 0.1672 | 0.924 | 11/11 | 0.0001 | 0.0009 | 0.715 | 0.669 (0.672) | **yes** |

## Target eps

| model | n | MAE | rel MAE vs RW | years better | p (1-sided) | Holm p | 80% coverage | direction acc (majority) | passes |
|---|---|---|---|---|---|---|---|---|---|
| RW | 17023 | 0.7665 | 1.000 | 0/11 | n/a | n/a | 0.770 | n/a (0.557) | no |
| B1 | 17023 | 1.1785 | 1.537 | 0/11 | 1.0000 | 1.0000 | 0.767 | 0.456 (0.557) | no |
| B2 | 17023 | 0.7633 | 0.996 | 6/11 | 0.1085 | 0.3254 | 0.770 | 0.557 (0.557) | no |
| M1 | 17023 | 0.7462 | 0.973 | 10/11 | 0.0036 | 0.0181 | 0.770 | 0.589 (0.557) | **yes** |
| M2 | 17023 | 0.7324 | 0.955 | 11/11 | 0.0008 | 0.0056 | 0.771 | 0.597 (0.557) | **yes** |
| M3 | 17023 | 0.7317 | 0.955 | 11/11 | 0.0002 | 0.0020 | 0.753 | 0.595 (0.557) | **yes** |


## Notes added after the run (disclosure; no change to numbers or gates)

- Test year 2012 was skipped automatically (fewer than 500 training pairs with outcome filed before 2012-01-01), so 11 test years (2013–2023) instead of the pre-registered 12. The ≥ 9 years gate was applied unchanged (9/11 is stricter than 9/12).
- Origin year 2018 has fewer rows (2,093 vs ~3,000): firms whose FY2018 10-K changed the revenue basis (ASC 606) without restating FY2017 under the same tag are excluded. All models and RW are evaluated on the same rows.
- "rel MAE vs RW" is the MASE with the random-walk MAE as the scale. For annual data the seasonal random walk equals the random walk; a quarterly target (where they differ) is NOT implemented (10-Q facts not extracted).
- The 80% intervals (empirical training-residual quantiles) under-cover (72–77%): tails are heteroskedastic.
- Interpretation: the gain is the well-known mean reversion in growth (Chan, Karceski & Lakonishok 2003): 5–8% lower MAE than RW for revenue growth, 3–5% for EPS change. Revenue directional accuracy does NOT beat always-predicting the majority sign; EPS direction does (0.595 vs 0.557). This is forecast accuracy, not a return: whether prices already reflect it needs price data (blocked).
- Vault (origins ≥ 2024-01-01) not evaluated.
