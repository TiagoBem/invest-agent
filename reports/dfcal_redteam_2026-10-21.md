# DFCAL red team (21 Oct 2026)

Read-only on stored cases; no new trials.

- FX: PIT ok
- rates: PIT ok
- FX passes in both halves on interval score: True; coverage high-vol tercile 0.801
- rates worse than coin in both halves: True

```
{
 "pit_violations": {
  "fx": 0,
  "rates": 0
 },
 "rates_same_day_outcome": 0,
 "nonoverlap_every_22nd": {
  "fx": {
   "n": 302,
   "cov": 0.7814569536423841,
   "is_diff": -0.04956738216659727
  },
  "rates": {
   "n": 359,
   "brier_diff": 0.031056881805520183,
   "hit": 0.43454038997214484
  }
 },
 "halves": {
  "fx": {
   "1999-2011": {
    "n": 3327,
    "cov": 0.7484220018034266,
    "is_diff": -0.06009462239788218
   },
   "2012-2024": {
    "n": 3305,
    "cov": 0.8124054462934948,
    "is_diff": -0.030575780999123135
   }
  },
  "rates": {
   "1990-2007": {
    "n": 4101,
    "brier_diff": 0.03373083197232503,
    "hit": 0.4198975859546452
   },
   "2008-2024": {
    "n": 3785,
    "brier_diff": 0.04307570320746171,
    "hit": 0.47344782034346106
   }
  }
 },
 "fx_vol_terciles": {
  "low": {
   "n": 2210,
   "cov": 0.7398190045248869,
   "is_diff": -0.039180746611003
  },
  "mid": {
   "n": 2211,
   "cov": 0.8000904568068747,
   "is_diff": -0.050193359039115204
  },
  "high": {
   "n": 2211,
   "cov": 0.8009950248756219,
   "is_diff": -0.04677557579106994
  }
 },
 "rates_extreme_p": {
  "p>=0.7": {
   "n": 1402,
   "brier_diff": 0.0997609781669947,
   "hit": 0.5014265335235378
  },
  "p<=0.3": {
   "n": 1446,
   "brier_diff": 0.06485247941663087,
   "hit": 0.44190871369294604
  }
 },
 "rates_constant_hit_rate_diagnostic": "a constant p equal to the in-sample hit rate is NOT a trial (look-ahead); shown only to size the drift effect: -0.0030 vs coin",
 "summary": [
  "FX: PIT ok",
  "rates: PIT ok",
  "FX passes in both halves on interval score: True; coverage high-vol tercile 0.801",
  "rates worse than coin in both halves: True"
 ]
}
```
