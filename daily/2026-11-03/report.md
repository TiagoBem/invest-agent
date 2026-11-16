# Daily intelligence report: 2026-11-03

- Run `daily-2026-11-03`; information cutoff `2026-11-03T07:54:43+00:00` (Europe/Lisbon); agents provider `grok-bot-host-session`; health `failed`; manifest `daily/2026-11-03/manifest.json`.
- **Not investment advice.** Research aid only; the owner makes every decision. No orders, no trading.

## Actionability

Validated IEX session closes are in this run (venue trades, not the official consolidated close). They are a reference for research, not a trading signal, a valuation, or an expected return. An in-memory SIP cross-check is flagged on each close when a paper account is configured.

## Data status

| Input | Source key | Snapshot | Status | Retrieved (UTC) |
|---|---|---|---|---|
| `ecb` | `ecb_eurofxref:hist90d` | `S:ecb_eurofxref_hist90d:f5a838828ed438a6` | `ok` | `2026-11-03T07:49:23Z` |
| `frames:RevenueFromContractWithCustomerExcludingAssessedTax` | `sec_frames:RevenueFromContractWithCustomerExcludingAssessedTax:CY2024` | `S:sec_frames_RevenueFromContractWithCustomerExcludingAssessedTax_CY2024:9492638009df89c7` | `ok` | `2026-11-03T07:49:24Z` |
| `frames:Revenues` | `sec_frames:Revenues:CY2024` | `S:sec_frames_Revenues_CY2024:e253d5bdad59a113` | `ok` | `2026-11-03T07:49:24Z` |
| `treasury` | `us_treasury_par_yield:2026` | `S:us_treasury_par_yield_2026:8b503bc1f0a1485b` | `ok` | `2026-11-03T07:49:23Z` |

- SEC companyfacts: `25` of `25` fetched today; `0` from pinned snapshots. Universe size 25 [T4]; ranked 17 [T5]; excluded 8 [T6]; fetch failures 0 [T7].
- Prices: IEX closes for 55 [T1]. News: metadata is in the packet. Holdings: paper book supplied; open positions 28 [T2]; cash USD 44,667.76 [T3].

### Validated prices (IEX HIST)

- `AAPL` session `2026-10-30`: USD 344.77/share [T9]; cross-check `pass`. Absolute relative difference 0.0% [T8].
- `ADBE` session `2026-10-30`: USD 250.12/share [T11]; cross-check `pass`. Absolute relative difference 0.0% [T10].
- `AMZN` session `2026-10-30`: USD 240.34/share [T13]; cross-check `pass`. Absolute relative difference 0.0% [T12].
- `APP` session `2026-10-30`: USD 228.47/share [T15]; cross-check `pass`. Absolute relative difference 0.0% [T14].
- `BRK.B` session `2026-10-30`: USD 542.82/share [T17]; cross-check `pass`. Absolute relative difference 0.1% [T16].
- `CAH` session `2026-10-30`: USD 250.62/share [T19]; cross-check `pass`. Absolute relative difference 0.1% [T18].
- `CARG` session `2026-10-30`: USD 32.24/share [T21]; cross-check `pass`. Absolute relative difference 0.2% [T20].
- `CART` session `2026-10-30`: USD 56.47/share [T23]; cross-check `pass`. Absolute relative difference 0.0% [T22].
- `CHE` session `2026-10-30`: USD 533.85/share [T25]; cross-check `pass`. Absolute relative difference 0.2% [T24].
- `CI` session `2026-10-30`: USD 298.34/share [T27]; cross-check `pass`. Absolute relative difference 0.0% [T26].
- `CNC` session `2026-10-30`: USD 68.46/share [T29]; cross-check `pass`. Absolute relative difference 0.0% [T28].
- `COKE` session `2026-10-30`: USD 210.44/share [T31]; cross-check `pass`. Absolute relative difference 0.1% [T30].
- `COR` session `2026-10-30`: USD 330.99/share [T33]; cross-check `pass`. Absolute relative difference 0.0% [T32].
- `COST` session `2026-10-30`: USD 1,012.52/share [T35]; cross-check `pass`. Absolute relative difference 0.0% [T34].
- `CVS` session `2026-10-30`: USD 90.23/share [T37]; cross-check `pass`. Absolute relative difference 0.0% [T36].
- `CVX` session `2026-10-30`: USD 235.64/share [T39]; cross-check `pass`. Absolute relative difference 0.1% [T38].
- `DBX` session `2026-10-30`: USD 36.26/share [T41]; cross-check `pass`. Absolute relative difference 0.0% [T40].
- `DECK` session `2026-10-30`: USD 81.98/share [T43]; cross-check `pass`. Absolute relative difference 0.0% [T42].
- `DOCS` session `2026-10-30`: USD 32.76/share [T45]; cross-check `pass`. Absolute relative difference 0.0% [T44].
- `ELV` session `2026-10-30`: USD 420.01/share [T47]; cross-check `pass`. Absolute relative difference 0.0% [T46].
- `EXEL` session `2026-10-30`: USD 69.40/share [T49]; cross-check `pass`. Absolute relative difference 0.0% [T48].
- `F` session `2026-10-30`: USD 12.22/share [T51]; cross-check `pass`. Absolute relative difference 0.2% [T50].
- `FICO` session `2026-10-30`: USD 711.40/share [T53]; cross-check `pass`. Absolute relative difference 0.0% [T52].
- `FXE` session `2026-10-30`: USD 103.10/share [T55]; cross-check `pass`. Absolute relative difference 0.0% [T54].
- `GM` session `2026-10-30`: USD 87.40/share [T57]; cross-check `pass`. Absolute relative difference 0.0% [T56].
- `GOOGL` session `2026-10-30`: USD 279.90/share [T59]; cross-check `pass`. Absolute relative difference 0.0% [T58].
- `GRND` session `2026-10-30`: USD 12.63/share [T61]; cross-check `pass`. Absolute relative difference 0.2% [T60].
- `HD` session `2026-10-30`: USD 329.24/share [T63]; cross-check `pass`. Absolute relative difference 0.0% [T62].
- `IBTA` session `2026-10-30`: USD 48.65/share [T65]; cross-check `pass`. Absolute relative difference 0.1% [T64].
- `IDXX` session `2026-10-30`: USD 551.48/share [T67]; cross-check `pass`. Absolute relative difference 0.0% [T66].
- `IEF` session `2026-10-30`: USD 91.75/share [T69]; cross-check `pass`. Absolute relative difference 0.0% [T68].
- `INTA` session `2026-10-30`: USD 42.20/share [T71]; cross-check `pass`. Absolute relative difference 0.0% [T70].
- `JD` session `2026-10-30`: USD 25.71/share [T73]; cross-check `pass`. Absolute relative difference 0.1% [T72].
- `JPM` session `2026-10-30`: USD 337.14/share [T75]; cross-check `pass`. Absolute relative difference 0.0% [T74].
- `KR` session `2026-10-30`: USD 66.77/share [T77]; cross-check `pass`. Absolute relative difference 0.0% [T76].
- `KROS` session `2026-10-30`: USD 11.03/share [T79]; cross-check `pass`. Absolute relative difference 0.1% [T78].
- `MANH` session `2026-10-30`: USD 248.31/share [T81]; cross-check `pass`. Absolute relative difference 0.0% [T80].
- `MCK` session `2026-10-30`: USD 995.46/share [T83]; cross-check `pass`. Absolute relative difference 0.1% [T82].
- `MEDP` session `2026-10-30`: USD 651.95/share [T85]; cross-check `pass`. Absolute relative difference 0.0% [T84].
- `META` session `2026-10-30`: USD 614.86/share [T87]; cross-check `pass`. Absolute relative difference 0.0% [T86].
- `MSCI` session `2026-10-30`: USD 624.48/share [T89]; cross-check `pass`. Absolute relative difference 0.2% [T88].
- `MSFT` session `2026-10-30`: USD 521.97/share [T91]; cross-check `pass`. Absolute relative difference 0.0% [T90].
- `NVR` session `2026-10-30`: USD 5,961.80/share [T93]; cross-check `pass`. Absolute relative difference 0.1% [T92].
- `PEGA` session `2026-10-30`: USD 33.92/share [T95]; cross-check `pass`. Absolute relative difference 0.0% [T94].
- `QQQ` session `2026-10-30`: USD 690.54/share [T97]; cross-check `pass`. Absolute relative difference 0.0% [T96].
- `RUM` session `2026-10-30`: USD 5.34/share [T99]; cross-check `pass`. Absolute relative difference 0.4% [T98].
- `SPY` session `2026-10-30`: USD 755.72/share [T101]; cross-check `pass`. Absolute relative difference 0.0% [T100].
- `TEAM` session `2026-10-30`: USD 191.60/share [T103]; cross-check `pass`. Absolute relative difference 0.1% [T102].
- `TLT` session `2026-10-30`: USD 81.85/share [T105]; cross-check `pass`. Absolute relative difference 0.0% [T104].
- `UNH` session `2026-10-30`: USD 406.92/share [T107]; cross-check `pass`. Absolute relative difference 0.0% [T106].
- `UUP` session `2026-10-30`: USD 29.01/share [T109]; cross-check `pass`. Absolute relative difference 0.0% [T108].
- `WING` session `2026-10-30`: USD 149.82/share [T111]; cross-check `pass`. Absolute relative difference 0.1% [T110].
- `WMT` session `2026-10-30`: USD 123.51/share [T113]; cross-check `pass`. Absolute relative difference 0.0% [T112].
- `XOM` session `2026-10-30`: USD 187.26/share [T115]; cross-check `pass`. Absolute relative difference 0.0% [T114].
- `YELP` session `2026-10-30`: USD 19.09/share [T117]; cross-check `pass`. Absolute relative difference 0.0% [T116].
Multi-day IEX series (venue closes, not a signal). Each line is the session count and the last close, not the path:
- `T:price:series:iex:AAPL`: AAPL IEX daily close series: 60 [T118] points, from 2026 [T118]-08 [T118]-07 [T118] to 2026 [T118]-10 [T118]-30, [T118] last 344.77 [T118].
- `T:price:series:iex:ADBE`: ADBE IEX daily close series: 60 [T119] points, from 2026 [T119]-08 [T119]-07 [T119] to 2026 [T119]-10 [T119]-30, [T119] last 250.12 [T119].
- `T:price:series:iex:AMZN`: AMZN IEX daily close series: 60 [T120] points, from 2026 [T120]-08 [T120]-07 [T120] to 2026 [T120]-10 [T120]-30, [T120] last 240.345 [T120].
- `T:price:series:iex:APP`: APP IEX daily close series: 60 [T121] points, from 2026 [T121]-08 [T121]-07 [T121] to 2026 [T121]-10 [T121]-30, [T121] last 228.47 [T121].
- `T:price:series:iex:BRK.B`: BRK.B IEX daily close series: 60 [T122] points, from 2026 [T122]-08 [T122]-07 [T122] to 2026 [T122]-10 [T122]-30, [T122] last 542.82 [T122].
- `T:price:series:iex:CAH`: CAH IEX daily close series: 60 [T123] points, from 2026 [T123]-08 [T123]-07 [T123] to 2026 [T123]-10 [T123]-30, [T123] last 250.62 [T123].
- `T:price:series:iex:CARG`: CARG IEX daily close series: 60 [T124] points, from 2026 [T124]-08 [T124]-07 [T124] to 2026 [T124]-10 [T124]-30, [T124] last 32.24 [T124].
- `T:price:series:iex:CART`: CART IEX daily close series: 60 [T125] points, from 2026 [T125]-08 [T125]-07 [T125] to 2026 [T125]-10 [T125]-30, [T125] last 56.47 [T125].
- `T:price:series:iex:CHE`: CHE IEX daily close series: 60 [T126] points, from 2026 [T126]-08 [T126]-07 [T126] to 2026 [T126]-10 [T126]-30, [T126] last 533.85 [T126].
- `T:price:series:iex:CI`: CI IEX daily close series: 60 [T127] points, from 2026 [T127]-08 [T127]-07 [T127] to 2026 [T127]-10 [T127]-30, [T127] last 298.34 [T127].
- `T:price:series:iex:CNC`: CNC IEX daily close series: 60 [T128] points, from 2026 [T128]-08 [T128]-07 [T128] to 2026 [T128]-10 [T128]-30, [T128] last 68.46 [T128].
- `T:price:series:iex:COKE`: COKE IEX daily close series: 60 [T129] points, from 2026 [T129]-08 [T129]-07 [T129] to 2026 [T129]-10 [T129]-30, [T129] last 210.44 [T129].
- `T:price:series:iex:COR`: COR IEX daily close series: 60 [T130] points, from 2026 [T130]-08 [T130]-07 [T130] to 2026 [T130]-10 [T130]-30, [T130] last 330.985 [T130].
- `T:price:series:iex:COST`: COST IEX daily close series: 60 [T131] points, from 2026 [T131]-08 [T131]-07 [T131] to 2026 [T131]-10 [T131]-30, [T131] last 1012.52 [T131].
- `T:price:series:iex:CVS`: CVS IEX daily close series: 60 [T132] points, from 2026 [T132]-08 [T132]-07 [T132] to 2026 [T132]-10 [T132]-30, [T132] last 90.23 [T132].
- `T:price:series:iex:CVX`: CVX IEX daily close series: 60 [T133] points, from 2026 [T133]-08 [T133]-07 [T133] to 2026 [T133]-10 [T133]-30, [T133] last 235.64 [T133].
- `T:price:series:iex:DBX`: DBX IEX daily close series: 60 [T134] points, from 2026 [T134]-08 [T134]-07 [T134] to 2026 [T134]-10 [T134]-30, [T134] last 36.26 [T134].
- `T:price:series:iex:DECK`: DECK IEX daily close series: 60 [T135] points, from 2026 [T135]-08 [T135]-07 [T135] to 2026 [T135]-10 [T135]-30, [T135] last 81.98 [T135].
- `T:price:series:iex:DOCS`: DOCS IEX daily close series: 60 [T136] points, from 2026 [T136]-08 [T136]-07 [T136] to 2026 [T136]-10 [T136]-30, [T136] last 32.76 [T136].
- `T:price:series:iex:ELV`: ELV IEX daily close series: 60 [T137] points, from 2026 [T137]-08 [T137]-07 [T137] to 2026 [T137]-10 [T137]-30, [T137] last 420.01 [T137].
- `T:price:series:iex:EXEL`: EXEL IEX daily close series: 60 [T138] points, from 2026 [T138]-08 [T138]-07 [T138] to 2026 [T138]-10 [T138]-30, [T138] last 69.4 [T138].
- `T:price:series:iex:F`: F IEX daily close series: 60 [T139] points, from 2026 [T139]-08 [T139]-07 [T139] to 2026 [T139]-10 [T139]-30, [T139] last 12.22 [T139].
- `T:price:series:iex:FICO`: FICO IEX daily close series: 60 [T140] points, from 2026 [T140]-08 [T140]-07 [T140] to 2026 [T140]-10 [T140]-30, [T140] last 711.4 [T140].
- `T:price:series:iex:FXE`: FXE IEX daily close series: 58 [T141] points, from 2026 [T141]-08 [T141]-07 [T141] to 2026 [T141]-10 [T141]-30, [T141] last 103.1 [T141].
- `T:price:series:iex:GM`: GM IEX daily close series: 60 [T142] points, from 2026 [T142]-08 [T142]-07 [T142] to 2026 [T142]-10 [T142]-30, [T142] last 87.4 [T142].
- `T:price:series:iex:GOOGL`: GOOGL IEX daily close series: 60 [T143] points, from 2026 [T143]-08 [T143]-07 [T143] to 2026 [T143]-10 [T143]-30, [T143] last 279.9 [T143].
- `T:price:series:iex:GRND`: GRND IEX daily close series: 60 [T144] points, from 2026 [T144]-08 [T144]-07 [T144] to 2026 [T144]-10 [T144]-30, [T144] last 12.63 [T144].
- `T:price:series:iex:HD`: HD IEX daily close series: 60 [T145] points, from 2026 [T145]-08 [T145]-07 [T145] to 2026 [T145]-10 [T145]-30, [T145] last 329.24 [T145].
- `T:price:series:iex:IBTA`: IBTA IEX daily close series: 60 [T146] points, from 2026 [T146]-08 [T146]-07 [T146] to 2026 [T146]-10 [T146]-30, [T146] last 48.645 [T146].
- `T:price:series:iex:IDXX`: IDXX IEX daily close series: 60 [T147] points, from 2026 [T147]-08 [T147]-07 [T147] to 2026 [T147]-10 [T147]-30, [T147] last 551.48 [T147].
- `T:price:series:iex:IEF`: IEF IEX daily close series: 60 [T148] points, from 2026 [T148]-08 [T148]-07 [T148] to 2026 [T148]-10 [T148]-30, [T148] last 91.75 [T148].
- `T:price:series:iex:INTA`: INTA IEX daily close series: 60 [T149] points, from 2026 [T149]-08 [T149]-07 [T149] to 2026 [T149]-10 [T149]-30, [T149] last 42.2 [T149].
- `T:price:series:iex:JD`: JD IEX daily close series: 60 [T150] points, from 2026 [T150]-08 [T150]-07 [T150] to 2026 [T150]-10 [T150]-30, [T150] last 25.71 [T150].
- `T:price:series:iex:JPM`: JPM IEX daily close series: 60 [T151] points, from 2026 [T151]-08 [T151]-07 [T151] to 2026 [T151]-10 [T151]-30, [T151] last 337.14 [T151].
- `T:price:series:iex:KR`: KR IEX daily close series: 60 [T152] points, from 2026 [T152]-08 [T152]-07 [T152] to 2026 [T152]-10 [T152]-30, [T152] last 66.765 [T152].
- `T:price:series:iex:KROS`: KROS IEX daily close series: 60 [T153] points, from 2026 [T153]-08 [T153]-07 [T153] to 2026 [T153]-10 [T153]-30, [T153] last 11.03 [T153].
- `T:price:series:iex:MANH`: MANH IEX daily close series: 60 [T154] points, from 2026 [T154]-08 [T154]-07 [T154] to 2026 [T154]-10 [T154]-30, [T154] last 248.31 [T154].
- `T:price:series:iex:MCK`: MCK IEX daily close series: 60 [T155] points, from 2026 [T155]-08 [T155]-07 [T155] to 2026 [T155]-10 [T155]-30, [T155] last 995.455 [T155].
- `T:price:series:iex:MEDP`: MEDP IEX daily close series: 60 [T156] points, from 2026 [T156]-08 [T156]-07 [T156] to 2026 [T156]-10 [T156]-30, [T156] last 651.95 [T156].
- `T:price:series:iex:META`: META IEX daily close series: 60 [T157] points, from 2026 [T157]-08 [T157]-07 [T157] to 2026 [T157]-10 [T157]-30, [T157] last 614.86 [T157].
- `T:price:series:iex:MSCI`: MSCI IEX daily close series: 60 [T158] points, from 2026 [T158]-08 [T158]-07 [T158] to 2026 [T158]-10 [T158]-30, [T158] last 624.48 [T158].
- `T:price:series:iex:MSFT`: MSFT IEX daily close series: 60 [T159] points, from 2026 [T159]-08 [T159]-07 [T159] to 2026 [T159]-10 [T159]-30, [T159] last 521.97 [T159].
- `T:price:series:iex:NVR`: NVR IEX daily close series: 60 [T160] points, from 2026 [T160]-08 [T160]-07 [T160] to 2026 [T160]-10 [T160]-30, [T160] last 5961.8 [T160].
- `T:price:series:iex:PEGA`: PEGA IEX daily close series: 60 [T161] points, from 2026 [T161]-08 [T161]-07 [T161] to 2026 [T161]-10 [T161]-30, [T161] last 33.925 [T161].
- `T:price:series:iex:QQQ`: QQQ IEX daily close series: 60 [T162] points, from 2026 [T162]-08 [T162]-07 [T162] to 2026 [T162]-10 [T162]-30, [T162] last 690.54 [T162].
- `T:price:series:iex:RUM`: RUM IEX daily close series: 60 [T163] points, from 2026 [T163]-08 [T163]-07 [T163] to 2026 [T163]-10 [T163]-30, [T163] last 5.34 [T163].
- `T:price:series:iex:SPY`: SPY IEX daily close series: 60 [T164] points, from 2026 [T164]-08 [T164]-07 [T164] to 2026 [T164]-10 [T164]-30, [T164] last 755.72 [T164].
- `T:price:series:iex:TEAM`: TEAM IEX daily close series: 60 [T165] points, from 2026 [T165]-08 [T165]-07 [T165] to 2026 [T165]-10 [T165]-30, [T165] last 191.6 [T165].
- `T:price:series:iex:TLT`: TLT IEX daily close series: 60 [T166] points, from 2026 [T166]-08 [T166]-07 [T166] to 2026 [T166]-10 [T166]-30, [T166] last 81.85 [T166].
- `T:price:series:iex:UNH`: UNH IEX daily close series: 60 [T167] points, from 2026 [T167]-08 [T167]-07 [T167] to 2026 [T167]-10 [T167]-30, [T167] last 406.92 [T167].
- `T:price:series:iex:UUP`: UUP IEX daily close series: 60 [T168] points, from 2026 [T168]-08 [T168]-07 [T168] to 2026 [T168]-10 [T168]-30, [T168] last 29.01 [T168].
- `T:price:series:iex:WING`: WING IEX daily close series: 60 [T169] points, from 2026 [T169]-08 [T169]-07 [T169] to 2026 [T169]-10 [T169]-30, [T169] last 149.82 [T169].
- `T:price:series:iex:WMT`: WMT IEX daily close series: 60 [T170] points, from 2026 [T170]-08 [T170]-07 [T170] to 2026 [T170]-10 [T170]-30, [T170] last 123.51 [T170].
- `T:price:series:iex:XOM`: XOM IEX daily close series: 60 [T171] points, from 2026 [T171]-08 [T171]-07 [T171] to 2026 [T171]-10 [T171]-30, [T171] last 187.26 [T171].
- `T:price:series:iex:YELP`: YELP IEX daily close series: 60 [T172] points, from 2026 [T172]-08 [T172]-07 [T172] to 2026 [T172]-10 [T172]-30, [T172] last 19.095 [T172].

- News evidence ids: `E:news:benzinga:batch`. Titles from the Benzinga wire are not stored.
- Benzinga metadata items: 29 [T173].


## Macro snapshot (official data)

### US Treasury par yield curve

| Tenor | Latest | Change, one week | Change, one month |
|---|---|---|---|
| one-month | 4.05% [T174] | -6 bp [T175] | +1 bp [T176] |
| three-month | 4.21% [T177] | -1 bp [T178] | +2 bp [T179] |
| six-month | 4.25% [T180] | -10 bp [T181] | -2 bp [T182] |
| one-year | 4.38% [T183] | -9 bp [T184] | -8 bp [T185] |
| two-year | 4.59% [T186] | -9 bp [T187] | -24 bp [T188] |
| five-year | 4.70% [T189] | -14 bp [T190] | -36 bp [T191] |
| ten-year | 4.91% [T192] | -9 bp [T193] | -37 bp [T194] |
| thirty-year | 5.28% [T195] | -3 bp [T196] | -35 bp [T197] |

- Curve spread, ten-year minus two-year (2026 [T198]-11 [T198]-02 [T198]): 0.32% [T198]
- Curve spread, ten-year minus three-month (2026 [T199]-11 [T199]-02 [T199]): 0.70% [T199]

### Fed selected interest rates

Labels that contain a series number are cited. A path is the session count and the last print, not every print.
- Fed H15 RIFLGFCM01: 4.06 [T200]
- Fed H15 RIFLGFCM03: 4.16 [T201]
- Fed H15 RIFLGFCM06: 4.25 [T202]
- Fed H15 RIFLGFCY01: 4.36 [T203]
- Fed H15 RIFLGFCY02: 4.56 [T204]
- Fed H15 RIFLGFCY03: 4.65 [T205]
- Fed H15 RIFLGFCY05: 4.71 [T206]
- Fed H15 RIFLGFCY07: 4.8 [T207]
- Fed H15 RIFLGFCY10: 4.94 [T208]
- Fed H15 RIFLGFCY20: 5.34 [T209]
- Fed H15 RIFLGFCY30: 5.31 [T210]
- Fed H15 RIFSPFF: 3.88 [T211]
- Fed H15 RIFLGFCM01 series: 60 [T212] points, from 2026 [T212]-08 [T212]-10 [T212] to 2026 [T212]-10 [T212]-30, [T212] last 4.06 [T212]
- Fed H15 RIFLGFCM03 series: 60 [T213] points, from 2026 [T213]-08 [T213]-10 [T213] to 2026 [T213]-10 [T213]-30, [T213] last 4.16 [T213]
- Fed H15 RIFLGFCM06 series: 60 [T214] points, from 2026 [T214]-08 [T214]-10 [T214] to 2026 [T214]-10 [T214]-30, [T214] last 4.25 [T214]
- Fed H15 RIFLGFCY01 series: 60 [T215] points, from 2026 [T215]-08 [T215]-10 [T215] to 2026 [T215]-10 [T215]-30, [T215] last 4.36 [T215]
- Fed H15 RIFLGFCY02 series: 60 [T216] points, from 2026 [T216]-08 [T216]-10 [T216] to 2026 [T216]-10 [T216]-30, [T216] last 4.56 [T216]
- Fed H15 RIFLGFCY03 series: 60 [T217] points, from 2026 [T217]-08 [T217]-10 [T217] to 2026 [T217]-10 [T217]-30, [T217] last 4.65 [T217]
- Fed H15 RIFLGFCY05 series: 60 [T218] points, from 2026 [T218]-08 [T218]-10 [T218] to 2026 [T218]-10 [T218]-30, [T218] last 4.71 [T218]
- Fed H15 RIFLGFCY07 series: 60 [T219] points, from 2026 [T219]-08 [T219]-10 [T219] to 2026 [T219]-10 [T219]-30, [T219] last 4.8 [T219]
- Fed H15 RIFLGFCY10 series: 60 [T220] points, from 2026 [T220]-08 [T220]-10 [T220] to 2026 [T220]-10 [T220]-30, [T220] last 4.94 [T220]
- Fed H15 RIFLGFCY20 series: 60 [T221] points, from 2026 [T221]-08 [T221]-10 [T221] to 2026 [T221]-10 [T221]-30, [T221] last 5.34 [T221]
- Fed H15 RIFLGFCY30 series: 60 [T222] points, from 2026 [T222]-08 [T222]-10 [T222] to 2026 [T222]-10 [T222]-30, [T222] last 5.31 [T222]
- Fed H15 RIFSPFF series: 60 [T223] points, from 2026 [T223]-08 [T223]-10 [T223] to 2026 [T223]-10 [T223]-30, [T223] last 3.88 [T223]

### Policy-odds proxy

Normalised prices from a public prediction market. Not a central-bank probability and not CME FedWatch.
- ECB Interest Rates: December 2026 [T224] 25 [T224] bps decrease (Polymarket): 0.002523 [T224]
- ECB Interest Rates: December 2026 [T225] 50 [T225]+ bps decrease (Polymarket): 0.003027 [T225]
- ECB Interest Rates: December 2026 [T226] expected_change_bp (Polymarket, derived): 21.38 [T226]
- ECB Interest Rates: December 2026 [T227] 25 [T227] bps increase (Polymarket): 0.842583 [T227]
- ECB Interest Rates: December 2026 [T228] 50 [T228]+ bps increase (Polymarket): 0.010595 [T228]
- ECB Interest Rates: December 2026 [T229] No change (Polymarket): 0.141271 [T229]
- ECB Interest Rates: December 2026 [T230] sum_of_mids (Polymarket, derived): 99.1% [T230]
- ECB Interest Rates: February 2027 [T231] 25 [T231] bps decrease (Polymarket): 0.036195 [T231]
- ECB Interest Rates: February 2027 [T232] 50 [T232]+ bps decrease (Polymarket): 0.035731 [T232]
- ECB Interest Rates: February 2027 [T233] expected_change_bp (Polymarket, derived): 3.921 [T233]
- ECB Interest Rates: February 2027 [T234] 25 [T234] bps increase (Polymarket): 0.190255 [T234]
- ECB Interest Rates: February 2027 [T235] 50 [T235]+ bps increase (Polymarket): 0.037123 [T235]
- ECB Interest Rates: February 2027 [T236] No Change (Polymarket): 0.700696 [T236]
- ECB Interest Rates: February 2027 [T237] sum_of_mids (Polymarket, derived): 107.7% [T237]
- ECB Interest Rates: March 2027 [T238] 25 [T238] bps decrease (Polymarket): 0.01252 [T238]
- ECB Interest Rates: March 2027 [T239] 50 [T239]+ bps decrease (Polymarket): 0.039739 [T239]
- ECB Interest Rates: March 2027 [T240] expected_change_bp (Polymarket, derived): 12.97 [T240]
- ECB Interest Rates: March 2027 [T241] 25 [T241] bps increase (Polymarket): 0.500817 [T241]
- ECB Interest Rates: March 2027 [T242] 50 [T242]+ bps increase (Polymarket): 0.054981 [T242]
- ECB Interest Rates: March 2027 [T243] No Change (Polymarket): 0.391943 [T243]
- ECB Interest Rates: March 2027 [T244] sum_of_mids (Polymarket, derived): 91.8% [T244]
- Fed Decision in December? 25 [T245] bps decrease (Polymarket): 0.005456 [T245]
- Fed Decision in December? 50 [T246]+ bps decrease (Polymarket): 0.003472 [T246]
- Fed Decision in December? expected_change_bp (Polymarket, derived): 18.614 [T247]
- Fed Decision in December? 25 [T248] bps increase (Polymarket): 0.719246 [T248]
- Fed Decision in December? 50 [T249]+ bps increase (Polymarket): 0.018849 [T249]
- Fed Decision in December? No change (Polymarket): 0.252976 [T250]
- Fed Decision in December? sum_of_mids (Polymarket, derived): 100.8% [T251]
- Fed Decision in January? 25 [T252] bps decrease (Polymarket): 0.02145 [T252]
- Fed Decision in January? 50 [T253]+ bps decrease (Polymarket): 0.005618 [T253]
- Fed Decision in January? expected_change_bp (Polymarket, derived): 5.95 [T254]
- Fed Decision in January? 25 [T255] bps increase (Polymarket): 0.255363 [T255]
- Fed Decision in January? 50 [T256]+ bps increase (Polymarket): 0.007661 [T256]
- Fed Decision in January? No change (Polymarket): 0.709908 [T257]
- Fed Decision in January? sum_of_mids (Polymarket, derived): 97.9% [T258]
- Fed Decision in March? 25 [T259] bps decrease (Polymarket): 0.047573 [T259]
- Fed Decision in March? 50 [T260]+ bps decrease (Polymarket): 0.013936 [T260]
- Fed Decision in March? expected_change_bp (Polymarket, derived): 11.281 [T261]
- Fed Decision in March? 25 [T262] bps increase (Polymarket): 0.475733 [T262]
- Fed Decision in March? 50 [T263]+ bps increase (Polymarket): 0.025469 [T263]
- Fed Decision in March? No change (Polymarket): 0.43729 [T264]
- Fed Decision in March? sum_of_mids (Polymarket, derived): 104.0% [T265]
- Fed Decision in April? 25 [T266] bps decrease (Polymarket): 0.147493 [T266]
- Fed Decision in April? 50 [T267]+ bps decrease (Polymarket): 0.049164 [T267]
- Fed Decision in April? expected_change_bp (Polymarket, derived): 1.45 [T268]
- Fed Decision in April? 25 [T269] bps increase (Polymarket): 0.250737 [T269]
- Fed Decision in April? 50 [T270]+ bps increase (Polymarket): 0.026549 [T270]
- Fed Decision in April? No change (Polymarket): 0.526057 [T271]
- Fed Decision in April? sum_of_mids (Polymarket, derived): 101.7% [T272]

### Positioning

CFTC Traders in Financial Futures. Descriptive context for the risk section. Earlier COT tests were not supported, so these rows are not a signal.
- E-mini S&P 500 [T273] (CME) asset managers net (contracts): 923449 [T273]
- E-mini S&P 500 [T274] (CME) asset managers net 1w change: 22072 [T274]
- E-mini S&P 500 [T275] (CME) asset managers net % of OI: 47.218 [T275]
- E-mini S&P 500 [T276] (CME) asset managers net z vs trailing 52 [T276] reports: -0.596 [T276]
- E-mini S&P 500 [T277] (CME) dealers net (contracts): -639593 [T277]
- E-mini S&P 500 [T278] (CME) dealers net 1w change: -2662 [T278]
- E-mini S&P 500 [T279] (CME) dealers net % of OI: -32.704 [T279]
- E-mini S&P 500 [T280] (CME) dealers net z vs trailing 52 [T280] reports: 1.042 [T280]
- E-mini S&P 500 [T281] (CME) leveraged funds net (contracts): -400604 [T281]
- E-mini S&P 500 [T282] (CME) leveraged funds net 1w change: -29359 [T282]
- E-mini S&P 500 [T283] (CME) leveraged funds net % of OI: -20.484 [T283]
- E-mini S&P 500 [T284] (CME) leveraged funds net z vs trailing 52 [T284] reports: -0.259 [T284]
- Euro FX (CME) asset managers net (contracts): 173249 [T285]
- Euro FX (CME) asset managers net 1w change: -17172 [T286]
- Euro FX (CME) asset managers net % of OI: 19.955 [T287]
- Euro FX (CME) asset managers net z vs trailing 52 [T288] reports: -1.792 [T288]
- Euro FX (CME) dealers net (contracts): -138016 [T289]
- Euro FX (CME) dealers net 1w change: 17702 [T290]
- Euro FX (CME) dealers net % of OI: -15.897 [T291]
- Euro FX (CME) dealers net z vs trailing 52 [T292] reports: 1.771 [T292]
- Euro FX (CME) leveraged funds net (contracts): -71574 [T293]
- Euro FX (CME) leveraged funds net 1w change: -2734 [T294]
- Euro FX (CME) leveraged funds net % of OI: -8.244 [T295]
- Euro FX (CME) leveraged funds net z vs trailing 52 [T296] reports: -1.795 [T296]
- 30 [T297]-day Fed funds (CBOT) asset managers net (contracts): -152987 [T297]
- 30 [T298]-day Fed funds (CBOT) asset managers net 1w change: -55185 [T298]
- 30 [T299]-day Fed funds (CBOT) asset managers net % of OI: -5.307 [T299]
- 30 [T300]-day Fed funds (CBOT) asset managers net z vs trailing 52 [T300] reports: -1.996 [T300]
- 30 [T301]-day Fed funds (CBOT) dealers net (contracts): -382537 [T301]
- 30 [T302]-day Fed funds (CBOT) dealers net 1w change: -80298 [T302]
- 30 [T303]-day Fed funds (CBOT) dealers net % of OI: -13.271 [T303]
- 30 [T304]-day Fed funds (CBOT) dealers net z vs trailing 52 [T304] reports: -1.921 [T304]
- 30 [T305]-day Fed funds (CBOT) leveraged funds net (contracts): 513581 [T305]
- 30 [T306]-day Fed funds (CBOT) leveraged funds net 1w change: 137412 [T306]
- 30 [T307]-day Fed funds (CBOT) leveraged funds net % of OI: 17.817 [T307]
- 30 [T308]-day Fed funds (CBOT) leveraged funds net z vs trailing 52 [T308] reports: 2.463 [T308]
- Nasdaq mini (CME) asset managers net (contracts): 65381 [T309]
- Nasdaq mini (CME) asset managers net 1w change: -12409 [T310]
- Nasdaq mini (CME) asset managers net % of OI: 24.35 [T311]
- Nasdaq mini (CME) asset managers net z vs trailing 52 [T312] reports: -1.03 [T312]
- Nasdaq mini (CME) dealers net (contracts): -85514 [T313]
- Nasdaq mini (CME) dealers net 1w change: 8608 [T314]
- Nasdaq mini (CME) dealers net % of OI: -31.848 [T315]
- Nasdaq mini (CME) dealers net z vs trailing 52 [T316] reports: -0.959 [T316]
- Nasdaq mini (CME) leveraged funds net (contracts): 2301 [T317]
- Nasdaq mini (CME) leveraged funds net 1w change: 1351 [T318]
- Nasdaq mini (CME) leveraged funds net % of OI: 0.857 [T319]
- Nasdaq mini (CME) leveraged funds net z vs trailing 52 [T320] reports: 1.345 [T320]
- SOFR-3M (CME) asset managers net (contracts): -105182 [T321]
- SOFR-3M (CME) asset managers net 1w change: 126428 [T322]
- SOFR-3M (CME) asset managers net % of OI: -0.804 [T323]
- SOFR-3M (CME) asset managers net z vs trailing 52 [T324] reports: 0.162 [T324]
- SOFR-3M (CME) dealers net (contracts): 2711454 [T325]
- SOFR-3M (CME) dealers net 1w change: 82616 [T326]
- SOFR-3M (CME) dealers net % of OI: 20.732 [T327]
- SOFR-3M (CME) dealers net z vs trailing 52 [T328] reports: 0.771 [T328]
- SOFR-3M (CME) leveraged funds net (contracts): -2535985 [T329]
- SOFR-3M (CME) leveraged funds net 1w change: -162945 [T330]
- SOFR-3M (CME) leveraged funds net % of OI: -19.39 [T331]
- SOFR-3M (CME) leveraged funds net z vs trailing 52 [T332] reports: -1.073 [T332]
- USD index (ICE US) asset managers net (contracts): 16713 [T333]
- USD index (ICE US) asset managers net 1w change: -307 [T334]
- USD index (ICE US) asset managers net % of OI: 34.629 [T335]
- USD index (ICE US) asset managers net z vs trailing 52 [T336] reports: 0.796 [T336]
- USD index (ICE US) dealers net (contracts): -19547 [T337]
- USD index (ICE US) dealers net 1w change: 432 [T338]
- USD index (ICE US) dealers net % of OI: -40.501 [T339]
- USD index (ICE US) dealers net z vs trailing 52 [T340] reports: -0.847 [T340]
- USD index (ICE US) leveraged funds net (contracts): 3158 [T341]
- USD index (ICE US) leveraged funds net 1w change: -25 [T342]
- USD index (ICE US) leveraged funds net % of OI: 6.543 [T343]
- USD index (ICE US) leveraged funds net z vs trailing 52 [T344] reports: 0.94 [T344]
- UST 10y note (CBOT) asset managers net (contracts): 3000164 [T345]
- UST 10y note (CBOT) asset managers net 1w change: 74748 [T346]
- UST 10y note (CBOT) asset managers net % of OI: 51.009 [T347]
- UST 10y note (CBOT) asset managers net z vs trailing 52 [T348] reports: 2.514 [T348]
- UST 10y note (CBOT) dealers net (contracts): -630026 [T349]
- UST 10y note (CBOT) dealers net 1w change: 52202 [T350]
- UST 10y note (CBOT) dealers net % of OI: -10.712 [T351]
- UST 10y note (CBOT) dealers net z vs trailing 52 [T352] reports: -1.359 [T352]
- UST 10y note (CBOT) leveraged funds net (contracts): -2227275 [T353]
- UST 10y note (CBOT) leveraged funds net 1w change: -120051 [T354]
- UST 10y note (CBOT) leveraged funds net % of OI: -37.869 [T355]
- UST 10y note (CBOT) leveraged funds net z vs trailing 52 [T356] reports: -0.937 [T356]
- UST 2y note (CBOT) asset managers net (contracts): 1837491 [T357]
- UST 2y note (CBOT) asset managers net 1w change: 113911 [T358]
- UST 2y note (CBOT) asset managers net % of OI: 40.612 [T359]
- UST 2y note (CBOT) asset managers net z vs trailing 52 [T360] reports: -0.769 [T360]
- UST 2y note (CBOT) dealers net (contracts): -515674 [T361]
- UST 2y note (CBOT) dealers net 1w change: -21557 [T362]
- UST 2y note (CBOT) dealers net % of OI: -11.398 [T363]
- UST 2y note (CBOT) dealers net z vs trailing 52 [T364] reports: -1.2 [T364]
- UST 2y note (CBOT) leveraged funds net (contracts): -1357658 [T365]
- UST 2y note (CBOT) leveraged funds net 1w change: -72110 [T366]
- UST 2y note (CBOT) leveraged funds net % of OI: -30.007 [T367]
- UST 2y note (CBOT) leveraged funds net z vs trailing 52 [T368] reports: 1.329 [T368]
- UST 5y note (CBOT) asset managers net (contracts): 2938901 [T369]
- UST 5y note (CBOT) asset managers net 1w change: 10849 [T370]
- UST 5y note (CBOT) asset managers net % of OI: 44.625 [T371]
- UST 5y note (CBOT) asset managers net z vs trailing 52 [T372] reports: -0.54 [T372]
- UST 5y note (CBOT) dealers net (contracts): -850543 [T373]
- UST 5y note (CBOT) dealers net 1w change: -73 [T374]
- UST 5y note (CBOT) dealers net % of OI: -12.915 [T375]
- UST 5y note (CBOT) dealers net z vs trailing 52 [T376] reports: -1.074 [T376]
- UST 5y note (CBOT) leveraged funds net (contracts): -2077860 [T377]
- UST 5y note (CBOT) leveraged funds net 1w change: 39684 [T378]
- UST 5y note (CBOT) leveraged funds net % of OI: -31.551 [T379]
- UST 5y note (CBOT) leveraged funds net z vs trailing 52 [T380] reports: 1.011 [T380]
- UST bond (CBOT) asset managers net (contracts): 383981 [T381]
- UST bond (CBOT) asset managers net 1w change: -4026 [T382]
- UST bond (CBOT) asset managers net % of OI: 20.31 [T383]
- UST bond (CBOT) asset managers net z vs trailing 52 [T384] reports: -1.566 [T384]
- UST bond (CBOT) dealers net (contracts): -218316 [T385]
- UST bond (CBOT) dealers net 1w change: -35610 [T386]
- UST bond (CBOT) dealers net % of OI: -11.548 [T387]
- UST bond (CBOT) dealers net z vs trailing 52 [T388] reports: 0.45 [T388]
- UST bond (CBOT) leveraged funds net (contracts): -150393 [T389]
- UST bond (CBOT) leveraged funds net 1w change: 12364 [T390]
- UST bond (CBOT) leveraged funds net % of OI: -7.955 [T391]
- UST bond (CBOT) leveraged funds net z vs trailing 52 [T392] reports: 2.125 [T392]
- Ultra UST bond (CBOT) asset managers net (contracts): 858168 [T393]
- Ultra UST bond (CBOT) asset managers net 1w change: 8785 [T394]
- Ultra UST bond (CBOT) asset managers net % of OI: 36.558 [T395]
- Ultra UST bond (CBOT) asset managers net z vs trailing 52 [T396] reports: -1.399 [T396]
- Ultra UST bond (CBOT) dealers net (contracts): -112553 [T397]
- Ultra UST bond (CBOT) dealers net 1w change: -19133 [T398]
- Ultra UST bond (CBOT) dealers net % of OI: -4.795 [T399]
- Ultra UST bond (CBOT) dealers net z vs trailing 52 [T400] reports: 1.985 [T400]
- Ultra UST bond (CBOT) leveraged funds net (contracts): -805828 [T401]
- Ultra UST bond (CBOT) leveraged funds net 1w change: -1020 [T402]
- Ultra UST bond (CBOT) leveraged funds net % of OI: -34.328 [T403]
- Ultra UST bond (CBOT) leveraged funds net z vs trailing 52 [T404] reports: -0.08 [T404]

### ECB euro reference rates

| Currency | Latest | Change, one week | Change, one month |
|---|---|---|---|
| USD | 1.1216 USD per EUR [T405] | +0.25% [T406] | -0.08% [T407] |
| GBP | 0.8358 GBP per EUR [T408] | -0.29% [T409] | -1.71% [T410] |
| JPY | 177.1000 JPY per EUR [T411] | +0.54% [T412] | +0.06% [T413] |
| CHF | 0.9193 CHF per EUR [T414] | -0.54% [T415] | -0.93% [T416] |

- Treasury rows carry no publication timestamp; availability is the following midnight New York (conservative). ECB rates are for information only (ECB).

## Fundamental screen and ranking (NOT a recommendation, NOT a valuation)

- Universe rule `U/1`: largest US-GAAP filers by calendar-year revenue in SEC XBRL frames (`CY2024`). Biases: size, survivorship (current filers only), frames not point-in-time, US-GAAP only, banks/insurers poorly served by industrial metrics.
- Ranking rule `R/1`: mean of direction-aware percentiles over the screen metrics; a company needs `5` or more metrics. It measures reported quality/growth only and says **nothing** about price, valuation or expected return.

| Position | Company | Composite | FCF margin | Operating margin | ROIC (approx.) | Revenue growth, three-year |
|---|---|---|---|---|---|---|
| rank 1 [T417] | GENERAL MOTORS COMPANY (`CIK1467858`, FY end `2025-12-31`) | 0.702 [T418] | 10.5% [T419] | 1.7% [T420] | n/a | 5.3% [T421] |
| rank 2 [T422] | Meta Platforms, Inc. (`CIK1326801`, FY end `2025-12-31`) | 0.685 [T423] | 22.9% [T424] | 41.4% [T425] | 35.7% [T426] | 19.9% [T427] |
| rank 3 [T428] | Alphabet Inc. (`CIK1652044`, FY end `2025-12-31`) | 0.594 [T429] | 18.2% [T430] | 32.0% [T431] | 36.9% [T432] | 12.5% [T433] |
| rank 4 [T434] | Apple Inc. (`CIK320193`, FY end `2025-09-27`) | 0.585 [T435] | 23.7% [T436] | 32.0% [T437] | 103.9% [T438] | 1.8% [T439] |
| rank 5 [T440] | McKESSON CORPORATION (`CIK927653`, FY end `2026-03-31`) | 0.574 [T441] | 1.4% [T442] | 1.5% [T443] | n/a | 13.4% [T444] |
| rank 6 [T445] | UnitedHealth Group Incorporated (`CIK731766`, FY end `2025-12-31`) | 0.559 [T446] | 3.6% [T447] | 4.2% [T448] | n/a | 11.4% [T449] |
| rank 7 [T450] | Cencora, Inc. (`CIK1140859`, FY end `2025-09-30`) | 0.539 [T451] | 1.0% [T452] | 0.8% [T453] | n/a | 10.4% [T454] |
| rank 8 [T455] | MICROSOFT CORPORATION (`CIK789019`, FY end `2026-06-30`) | 0.539 [T456] | 20.2% [T457] | 46.8% [T458] | n/a | 16.1% [T459] |
| rank 9 [T460] | Cardinal Health, Inc. (`CIK721371`, FY end `2026-06-30`) | 0.517 [T461] | 1.8% [T462] | 1.0% [T463] | n/a | 7.4% [T464] |
| rank 10 [T465] | COSTCO WHOLESALE CORP /NEW (`CIK909832`, FY end `2026-08-30`) | 0.486 [T466] | 3.1% [T467] | 3.9% [T468] | n/a | 7.8% [T469] |
| … | … | … | … | … | … | … |
| rank 13 [T470] | CVS HEALTH CORPORATION (`CIK64803`, FY end `2025-12-31`) | 0.411 [T471] | 1.9% [T472] | 1.2% [T473] | n/a | 7.6% [T474] |
| rank 14 [T475] | Exxon Mobil Corporation (`CIK34088`, FY end `2025-12-31`) | 0.408 [T476] | 7.1% [T477] | n/a | n/a | -7.0% [T478] |
| rank 15 [T479] | ELEVANCE HEALTH, INC. (`CIK1156039`, FY end `2025-12-31`) | 0.399 [T480] | 1.6% [T481] | 3.6% [T482] | 15.3% [T483] | 8.3% [T484] |
| rank 16 [T485] | Centene Corporation (`CIK1071739`, FY end `2025-12-31`) | 0.386 [T486] | 2.5% [T487] | -4.4% [T488] | n/a | 8.8% [T489] |
| rank 17 [T490] | WALGREENS BOOTS ALLIANCE, INC. (`CIK1618921`, FY end `2024-08-31`) | 0.165 [T491] | -0.2% [T492] | -9.5% [T493] | -64.2% [T494] | 3.7% [T495] |

Excluded from the ranking:

- BERKSHIRE HATHAWAY INC (`CIK1067983`): `only 4 of 8 screen metrics available (< 5)`
- The Cigna Group (`CIK1739940`): `only 4 of 8 screen metrics available (< 5)`
- Chevron Corp (`CIK93410`): `only 1 of 8 screen metrics available (< 5)`
- Ford Motor Co (`CIK37996`): `only 3 of 8 screen metrics available (< 5)`
- JPMorgan Chase & Co (`CIK19617`): `only 3 of 8 screen metrics available (< 5)`
- HOME DEPOT, INC. (`CIK354950`): `only 4 of 8 screen metrics available (< 5)`
- JD.com, Inc. (`CIK1549802`): `no annual 10-K facts usable: no annual revenue facts found; cannot determine fiscal years`
- KROGER CO (`CIK56873`): `only 3 of 8 screen metrics available (< 5)`

## Opportunities

| Field | Status |
|---|---|
| Validated price | IEX closes are in this report |
| Valuation (multiples, DCF vs price) | **not computed** |
| Expected return | **not estimated** |
| Timing / technical signal | see the technical analyst section |
| News / catalysts | metadata in the packet |
| Fit with holdings | paper book in the packet |
| Actionable | **no** |

A high fundamental rank is a reason to research a company, not to buy it.

## Agent research run: DAILY

**Question:** Daily intelligence: describe today's official macro data and the SEC-based fundamental screen; state explicitly what cannot be concluded without validated prices, news and holdings.

- As of `2026-11-03`; information cutoff `2026-11-03T07:54:43+00:00`; provider `grok-bot-host-session`; status `complete`.
- **Not investment advice.** Research aid only; the owner makes every decision. Agent statements are labelled by claim type; interpretations are not facts.

### Agent outputs

#### Macro Analyst — `ok`
- Produced by `grok-bot-host-session`, model `unreported`, at `2026-11-03T07:57:01+00:00`.
- `MAC-1` *observed_fact* (high): US Treasury par yields on the latest published date (2026-11-02) at the two-year, five-year, ten-year and thirty-year tenors. Values: US Treasury par yield, two-year tenor (2026 [T186]-11 [T186]-02 [T186]): 4.59% [T186]; US Treasury par yield, five-year tenor (2026 [T189]-11 [T189]-02 [T189]): 4.70% [T189]; US Treasury par yield, ten-year tenor (2026 [T192]-11 [T192]-02 [T192]): 4.91% [T192]; US Treasury par yield, thirty-year tenor (2026 [T195]-11 [T195]-02 [T195]): 5.28% [T195]. Sources: [E1].
- `MAC-2` *observed_fact* (high): Bill and one-year par yields on 2026-11-02 at the one-month, three-month, six-month and one-year tenors. Values: US Treasury par yield, one-month tenor (2026 [T174]-11 [T174]-02 [T174]): 4.05% [T174]; US Treasury par yield, three-month tenor (2026 [T177]-11 [T177]-02 [T177]): 4.21% [T177]; US Treasury par yield, six-month tenor (2026 [T180]-11 [T180]-02 [T180]): 4.25% [T180]; US Treasury par yield, one-year tenor (2026 [T183]-11 [T183]-02 [T183]): 4.38% [T183]. Sources: [E1].
- `MAC-3` *model_derived_estimate* (high): The par curve slopes upward on 2026-11-02: the ten-year is above both the two-year and the three-month yield, and yields rise with each successive tenor through the thirty-year. Values: Curve spread, ten-year minus two-year (2026 [T198]-11 [T198]-02 [T198]): 0.32% [T198]; Curve spread, ten-year minus three-month (2026 [T199]-11 [T199]-02 [T199]): 0.70% [T199]. Sources: [E1]. Derived from: `MAC-1`, `MAC-2`.
- `MAC-4` *model_derived_estimate* (high): Over the week to 2026-11-02 every tenor fell; the declines were largest at the five-year and smallest at the three-month and thirty-year. Over the month the belly and long end fell clearly while the bill end was roughly unchanged. Values: Change in three-month par yield over one week (to 2026 [T178]-11 [T178]-02, [T178] from 2026 [T178]-10 [T178]-26 [T178]): -1 [T178] bp; Change in five-year par yield over one week (to 2026 [T190]-11 [T190]-02, [T190] from 2026 [T190]-10 [T190]-26 [T190]): -14 [T190] bp; Change in thirty-year par yield over one week (to 2026 [T196]-11 [T196]-02, [T196] from 2026 [T196]-10 [T196]-26 [T196]): -3 [T196] bp; Change in two-year par yield over one month (to 2026 [T188]-11 [T188]-02, [T188] from 2026 [T188]-10 [T188]-02 [T188]): -24 [T188] bp; Change in five-year par yield over one month (to 2026 [T191]-11 [T191]-02, [T191] from 2026 [T191]-10 [T191]-02 [T191]): -36 [T191] bp; Change in ten-year par yield over one month (to 2026 [T194]-11 [T194]-02, [T194] from 2026 [T194]-10 [T194]-02 [T194]): -37 [T194] bp; Change in three-month par yield over one month (to 2026 [T179]-11 [T179]-02, [T179] from 2026 [T179]-10 [T179]-02 [T179]): +2 [T179] bp. Sources: [E1].
- `MAC-5` *model_derived_estimate* (high): NY Fed reference rates for 2026-10-30: EFFR sits at the target-range midpoint and was unchanged over five days, SOFR is above EFFR, and EFFR is above the range floor. Values: NY Fed EFFR (published rate): 3.88 [T496]; FOMC target range midpoint (NY Fed EFFR row): 3.875 [T497]; EFFR change over 5d: 0.0 [T498]; NY Fed SOFR (published rate): 3.95 [T499]; SOFR minus EFFR (secured vs unsecured overnight): 7.0 [T500]; EFFR minus target-range floor: 13.0 [T501]. Sources: [E2].
- `MAC-6` *interpretation* (medium): Treasury bill and term yields sit above the policy midpoint and the simple forwards are above it as well, so the curve on these dates does not price policy easing at the front end; the spreads of one-year and two-year yields over EFFR narrowed over five days, a move toward less tightening priced, not a cut signal. Values: H.15 [T502] 3m CMT minus target-range midpoint: 28.5 [T502]; H.15 [T503] simple forward 3m6m minus target-range midpoint: 46.5 [T503]; H.15 [T504] simple forward 6m12m minus target-range midpoint: 59.5 [T504]; H.15 [T505] 1y-EFFR change over 5d: -8.0 [T505]; H.15 [T506] 2y-EFFR change over 5d: -13.0 [T506]. Sources: [E3] [E2]. Derived from: `MAC-5`.
- `MAC-7` *model_derived_estimate* (high): ECB reference rates on 2026-11-02: over the week the euro rose against the dollar and yen and fell against sterling and the Swiss franc; over the month it fell most against sterling. Values: ECB euro reference rate, USD per EUR (2026 [T405]-11 [T405]-02 [T405]): 1.1216 [T405] USD per EUR; Relative change of USD per EUR over one week (to 2026 [T406]-11 [T406]-02 [T406]): +0.25% [T406]; Relative change of JPY per EUR over one week (to 2026 [T412]-11 [T412]-02 [T412]): +0.54% [T412]; Relative change of GBP per EUR over one week (to 2026 [T409]-11 [T409]-02 [T409]): -0.29% [T409]; Relative change of CHF per EUR over one week (to 2026 [T415]-11 [T415]-02 [T415]): -0.54% [T415]; Relative change of GBP per EUR over one month (to 2026 [T410]-11 [T410]-02 [T410]): -1.71% [T410]. Sources: [E4].
- `MAC-8` *model_derived_estimate* (high): The Fed broad trade-weighted dollar index as of 2026-10-30, from the Board data download program. Values: Fed H10 JRXWTFB: 121.6656 [T507]. Sources: [E3].
- `MAC-9` *unknown* (low): The causes of the rate and currency moves, and any forward path for policy beyond what the curve shows, cannot be concluded from this packet. Sources: [E5]. Unknown because: No causal news or policy-communication evidence in the macro packet.

#### Quantitative Analyst — `ok`
- Produced by `grok-bot-host-session`, model `unreported`, at `2026-11-03T07:57:01+00:00`.
- `QNT-1` *model_derived_estimate* (high): Under rule `R/1` the three highest composite scores belong to General Motors, Meta Platforms and Alphabet, followed by Apple and McKesson. Values: GENERAL MOTORS COMPANY: fundamental composite score (mean direction-aware percentile): 0.702 [T418]; Meta Platforms, Inc.: fundamental composite score (mean direction-aware percentile): 0.685 [T423]; Alphabet Inc.: fundamental composite score (mean direction-aware percentile): 0.594 [T429]; Apple Inc.: fundamental composite score (mean direction-aware percentile): 0.585 [T435]; McKESSON CORPORATION: fundamental composite score (mean direction-aware percentile): 0.574 [T441]. Sources: [E6].
- `QNT-2` *interpretation* (medium): The first place for General Motors is fragile: it rests on an extreme ratio of free cash flow to net income, strong free-cash-flow growth and a large share-count reduction, while its operating margin is the weakest among the top three and its return-on-capital approximation could not be computed. Values: GENERAL MOTORS COMPANY: free cash flow relative to net income, fiscal year ending 2025 [T508]-12 [T508]-31 [T508]: 651.2% [T508]; GENERAL MOTORS COMPANY: three-year free-cash-flow growth rate, fiscal year ending 2025 [T509]-12 [T509]-31 [T509]: 37.2% [T509]; GENERAL MOTORS COMPANY: year-on-year change in share count (lower = less dilution), fiscal year ending 2025 [T510]-12 [T510]-31 [T510]: -9.1% [T510]; GENERAL MOTORS COMPANY: operating margin, fiscal year ending 2025 [T420]-12 [T420]-31 [T420]: 1.7% [T420]. Sources: [E7]. Derived from: `QNT-1`.
- `QNT-3` *interpretation* (medium): A mean-of-percentiles composite gives an outlier ratio the same weight as any other metric and ignores business-model differences such as captive finance arms or low-margin distribution, so rank order near the top should not be read as a quality ordering without checking the components. Sources: [E6] [E8].
- `QNT-4` *model_derived_estimate* (medium): Meta Platforms and Alphabet combine high operating margins with high return-on-capital approximations; their positions do not depend on a single outlier metric, although both carry the highest share-based compensation relative to revenue among ranked companies. Values: Meta Platforms, Inc.: operating margin, fiscal year ending 2025 [T425]-12 [T425]-31 [T425]: 41.4% [T425]; Meta Platforms, Inc.: return on invested capital (approximation), fiscal year ending 2025 [T426]-12 [T426]-31 [T426]: 35.7% [T426]; Alphabet Inc.: operating margin, fiscal year ending 2025 [T431]-12 [T431]-31 [T431]: 32.0% [T431]; Alphabet Inc.: return on invested capital (approximation), fiscal year ending 2025 [T432]-12 [T432]-31 [T432]: 36.9% [T432]; Meta Platforms, Inc.: share-based compensation relative to revenue, fiscal year ending 2025 [T511]-12 [T511]-31 [T511]: 10.2% [T511]; Alphabet Inc.: share-based compensation relative to revenue, fiscal year ending 2025 [T512]-12 [T512]-31 [T512]: 6.2% [T512]. Sources: [E9] [E10].
- `QNT-5` *model_derived_estimate* (high): Walgreens Boots Alliance ranks last with negative operating margin and negative return-on-capital approximation; its latest fiscal year in the screen ends on 2024-08-31, earlier than those of all peers, so the comparison is not period-aligned. Values: WALGREENS BOOTS ALLIANCE, INC.: position in the fundamental ranking: rank 17 [T490]; WALGREENS BOOTS ALLIANCE, INC.: operating margin, fiscal year ending 2024 [T493]-08 [T493]-31 [T493]: -9.5% [T493]; WALGREENS BOOTS ALLIANCE, INC.: return on invested capital (approximation), fiscal year ending 2024 [T494]-08 [T494]-31 [T494]: -64.2% [T494]. Sources: [E11].
- `QNT-6` *unknown* (high): Several of the largest filers, including Berkshire Hathaway, JPMorgan Chase, Chevron, Cigna, Ford, Home Depot, Kroger and JD.com, are not ranked because too few screen metrics could be computed or no usable annual facts were found; the ranking therefore under-represents financials, conglomerates and energy. Values: Companies excluded from the ranking: 8 [T6]; Companies ranked (enough screen metrics): 17 [T5]; Companies in the screening universe: 25 [T4]. Sources: [E6]. Unknown because: industrial screen metrics are not defined or not reported for these business models in the extracted facts
- `QNT-7` *interpretation* (high): Fiscal years in the screen end on different dates between 2024-08-31 and 2026-08-30, so metrics compare companies over periods that are not aligned; this is an accounting-period bias on top of size and survivorship bias from a universe built from today's largest filers. Sources: [E12] [E13] [E14] [E15].
- `QNT-8` *interpretation* (high): The ranking measures reported fundamentals only; it is not a valuation, an expected return or a portfolio-fit statement, and no company here should be described as attractive on this basis alone. Sources: [E6] [E8].

#### Technical Analyst — `ok`
- Produced by `grok-bot-host-session`, model `unreported`, at `2026-11-03T07:57:01+00:00`.
- `TEC-1` *model_derived_estimate* (high): The latest validated IEX session close in the packet is 2026-10-30 for SPY, QQQ, TLT and UUP; each matched the in-memory SIP cross-check closely. No validated close for 2026-11-02 is in the packet. Values: SPY IEX session close: USD 755.72 [T101]/share; QQQ IEX session close: USD 690.54 [T97]/share; TLT IEX session close: USD 81.85 [T105]/share; UUP IEX session close: USD 29.01 [T109]/share; SPY absolute relative difference of the in-memory SIP cross-check: 0.0% [T100]; QQQ absolute relative difference of the in-memory SIP cross-check: 0.0% [T96].
- `TEC-2` *model_derived_estimate* (medium): In the IEX close series, SPY and QQQ rose from 2026-10-23 to a local high on 2026-10-28 and then fell over the next two sessions, with QQQ falling more sharply; on 2026-10-30 both closed below their 2026-08-07 starting closes in the series. Values: SPY IEX daily close series: 60 [T164] points, from 2026 [T164]-08 [T164]-07 [T164] to 2026 [T164]-10 [T164]-30, [T164] last 755.72 [T164]; QQQ IEX daily close series: 60 [T162] points, from 2026 [T162]-08 [T162]-07 [T162] to 2026 [T162]-10 [T162]-30, [T162] last 690.54 [T162]. Derived from: `TEC-1`.
- `TEC-3` *model_derived_estimate* (medium): TLT edged higher over the last two sessions to 2026-10-30, consistent in direction with the weekly fall in Treasury yields, while UUP was nearly flat over the last week. Values: TLT IEX daily close series: 60 [T166] points, from 2026 [T166]-08 [T166]-07 [T166] to 2026 [T166]-10 [T166]-30, [T166] last 81.85 [T166]; UUP IEX daily close series: 60 [T168] points, from 2026 [T168]-08 [T168]-07 [T168] to 2026 [T168]-10 [T168]-30, [T168] last 29.01 [T168]. Derived from: `TEC-1`.
- `TEC-4` *model_derived_estimate* (high): Twenty-session realised volatility and average true range for TLT, IEF, UUP and FXE; TLT shows the highest realised volatility of the four and UUP the lowest. Values: TLT 20 [T513]-session realised vol (daily log returns): 0.00665 [T513]; IEF 20 [T514]-session realised vol (daily log returns): 0.003453 [T514]; UUP 20 [T515]-session realised vol (daily log returns): 0.002682 [T515]; FXE 20 [T516]-session realised vol (daily log returns): 0.003807 [T516]; TLT 20 [T517]-session ATR (IEX high/low/close): USD 0.78 [T517]/share; UUP 20 [T518]-session ATR (IEX high/low/close): USD 0.10 [T518]/share.
- `TEC-5` *interpretation* (low): The sharp two-session drop in the equity index funds into 2026-10-30 is a short-term momentum break after a rebound, not an established downtrend; with only closes and no volume or breadth, its persistence cannot be judged. Values: SPY IEX daily close series: 60 [T164] points, from 2026 [T164]-08 [T164]-07 [T164] to 2026 [T164]-10 [T164]-30, [T164] last 755.72 [T164]; QQQ IEX daily close series: 60 [T162] points, from 2026 [T162]-08 [T162]-07 [T162] to 2026 [T162]-10 [T162]-30, [T162] last 690.54 [T162]. Derived from: `TEC-2`.
- `TEC-6` *unknown* (low): Price action for the session of 2026-11-02 and any intraday information are not in the validated packet, so the most recent move cannot be described from validated data. Sources: [E5]. Unknown because: IEX forward fill for the latest session did not complete before the cutoff; the packet stops at 2026-10-30.

#### Geopolitical Analyst — `ok`
- Produced by `grok-bot-host-session`, model `unreported`, at `2026-11-03T07:57:01+00:00`.
- `GEO-1` *model_derived_estimate* (high): The news packet holds only Benzinga metadata items (identifier, time, tagged symbols and a generic paraphrase); headlines and bodies are not stored, and no item is tagged with a geopolitical theme. Values: Benzinga metadata items in the packet: 29 [T173]. Sources: [E16].
- `GEO-2` *unknown* (low): Geopolitical and event risks for the universe and the macro snapshot cannot be assessed today: the metadata identify which tickers were mentioned, not what happened, so no event, conflict, sanction or policy shock can be stated. Sources: [E16]. Derived from: `GEO-1`. Unknown because: Metadata-only news evidence without content or a second licence-cleared event source.

#### News Verification — `ok`
- Produced by `grok-bot-host-session`, model `unreported`, at `2026-11-03T07:57:01+00:00`.
- `NWV-1` *model_derived_estimate* (high): All Benzinga metadata items in the packet are timestamped between the evening of 2026-11-02 and the morning of 2026-11-03, before the run cutoff. Values: Benzinga metadata items in the packet: 29 [T173]. Sources: [E16].
- `NWV-2` *interpretation* (high): Every item comes from a single provider and carries only symbols and a generic paraphrase, so none can be corroborated across independent sources or traced to a primary document from this packet. Sources: [E16]. Derived from: `NWV-1`.
- `NWV-3` *interpretation* (medium): Several items are tagged with tickers held in the paper account, including GRND, CART, MANH, MSCI, IBTA and NVR, and with screen companies such as GM, JPM, CVS, Amazon and Apple; this shows attention, not the direction or materiality of any news. Sources: [E16]. Derived from: `NWV-1`.
- `NWV-4` *unknown* (low): No news item can be marked verified today. Sources: [E16]. Derived from: `NWV-2`. Unknown because: Single-source metadata with no content, primary links or independent corroboration in the packet.

#### Portfolio Analyst — `ok`
- Produced by `grok-bot-host-session`, model `unreported`, at `2026-11-03T07:57:01+00:00`.
- `PRT-1` *model_derived_estimate* (high): The Alpaca paper account holds open positions and a cash balance as recorded in the packet; marks are not stored, so only quantities and average entry prices are known. Values: Open paper positions: 28 [T2]; Paper cash balance: USD 44,667.76 [T3]. Sources: [E17].
- `PRT-2` *model_derived_estimate* (medium): At cost, the two index funds SPY and QQQ dominate the invested book; each is far larger at cost than any single-stock line, which are small and of similar size, plus a residual ETHUSD dust position. Values: SPY paper quantity: 29.78137 [T519]; SPY average entry: USD 765.47 [T520]/share; QQQ paper quantity: 32.140156 [T521]; QQQ average entry: USD 708.45 [T522]/share; ADBE paper quantity: 1.605265 [T523]; ADBE average entry: USD 257.85 [T524]/share; ETHUSD paper quantity: 7 [T525]e-09 [T525]. Sources: [E17]. Derived from: `PRT-1`.
- `PRT-3` *interpretation* (medium): Concentration risk is mainly broad US large-cap equity beta through SPY and QQQ, which overlap heavily; the single-stock sleeve is diversified by count but tilted to software and technology names such as ADBE, APP, TEAM, DBX, PEGA, MANH and FICO. Values: SPY paper quantity: 29.78137 [T519]; QQQ paper quantity: 32.140156 [T521]. Sources: [E17]. Derived from: `PRT-2`.
- `PRT-4` *unknown* (low): Current market value, unrealised profit or loss, weights at market and any constraint breach cannot be computed from this packet. Sources: [E17] [E5]. Derived from: `PRT-1`. Unknown because: The holdings record states that live marks are not stored; no marks are joined to positions here.

#### Challenger — `ok`
- Produced by `grok-bot-host-session`, model `unreported`, at `2026-11-03T07:58:10+00:00`.
- `CHL-1` *interpretation* (medium): Reading 'no easing priced' from yields above the policy midpoint is too strong: bill and term yields embed term premium and a different day-count basis than EFFR, and the two-year fell clearly over the month while its spread to EFFR narrowed over five days, which is consistent with the market moving toward lower policy rates rather than away from them. Values: Change in two-year par yield over one month (to 2026 [T188]-11 [T188]-02, [T188] from 2026 [T188]-10 [T188]-02 [T188]): -24 [T188] bp; H.15 [T506] 2y-EFFR change over 5d: -13.0 [T506]; H.15 [T526] simple forward 1y2y minus target-range midpoint: 88.5 [T526]; H.15 [T502] 3m CMT minus target-range midpoint: 28.5 [T502]. Sources: [E3] [E2]. Derived from: `MAC-6`, `MAC-4`. **Contradicts:** `MAC-6`.
- `CHL-2` *interpretation* (medium): The weekly declines across tenors are small and similar in size from six-month to ten-year; singling out the five-year as largest leans on a difference that, without a measure of normal weekly variation, is not shown to be meaningful. Values: Change in six-month par yield over one week (to 2026 [T181]-11 [T181]-02, [T181] from 2026 [T181]-10 [T181]-26 [T181]): -10 [T181] bp; Change in one-year par yield over one week (to 2026 [T184]-11 [T184]-02, [T184] from 2026 [T184]-10 [T184]-26 [T184]): -9 [T184] bp; Change in two-year par yield over one week (to 2026 [T187]-11 [T187]-02, [T187] from 2026 [T187]-10 [T187]-26 [T187]): -9 [T187] bp; Change in five-year par yield over one week (to 2026 [T190]-11 [T190]-02, [T190] from 2026 [T190]-10 [T190]-26 [T190]): -14 [T190] bp; Change in ten-year par yield over one week (to 2026 [T193]-11 [T193]-02, [T193] from 2026 [T193]-10 [T193]-26 [T193]): -9 [T193] bp. Sources: [E1]. Derived from: `MAC-4`. **Contradicts:** `MAC-4`.
- `CHL-3` *interpretation* (medium): The robustness claimed for Meta Platforms and Alphabet is overstated: Meta has no share-count metric, so its composite is averaged over fewer metrics, and Alphabet's quality checks include a failure; their ranks may also depend on free-cash-flow growth rather than only on margins and returns on capital. Values: Meta Platforms, Inc.: three-year free-cash-flow growth rate, fiscal year ending 2025 [T527]-12 [T527]-31 [T527]: 33.7% [T527]; Alphabet Inc.: three-year free-cash-flow growth rate, fiscal year ending 2025 [T528]-12 [T528]-31 [T528]: 6.9% [T528]; Meta Platforms, Inc.: fundamental composite score (mean direction-aware percentile): 0.685 [T423]; Alphabet Inc.: fundamental composite score (mean direction-aware percentile): 0.594 [T429]. Sources: [E9] [E10]. Derived from: `QNT-4`. **Contradicts:** `QNT-4`.
- `CHL-4` *interpretation* (medium): Extreme ratios of free cash flow to net income are not unique to General Motors: CVS Health, Cardinal Health and Cencora also show very high values and Centene a negative one, so this metric mixes cash-generation quality with low or negative earnings and distorts ranks well beyond the leader. Values: GENERAL MOTORS COMPANY: free cash flow relative to net income, fiscal year ending 2025 [T508]-12 [T508]-31 [T508]: 651.2% [T508]; CVS HEALTH CORPORATION: free cash flow relative to net income, fiscal year ending 2025 [T529]-12 [T529]-31 [T529]: 441.6% [T529]; Cardinal Health, Inc.: free cash flow relative to net income, fiscal year ending 2026 [T530]-06 [T530]-30 [T530]: 264.0% [T530]; Cencora, Inc.: free cash flow relative to net income, fiscal year ending 2025 [T531]-09 [T531]-30 [T531]: 206.4% [T531]; Centene Corporation: free cash flow relative to net income, fiscal year ending 2025 [T532]-12 [T532]-31 [T532]: -64.7% [T532]. Sources: [E6]. Derived from: `QNT-2`, `QNT-3`.
- `CHL-5` *interpretation* (medium): Attributing the exclusions mainly to financials, conglomerates and energy is incomplete: they also include an automaker, a health insurer, two retailers and a foreign filer without usable annual facts. The conclusion that the ranking is not representative stands, but its stated cause is too narrow. Values: Companies excluded from the ranking: 8 [T6]. Sources: [E6] [E18]. Derived from: `QNT-6`. **Contradicts:** `QNT-6`.
- `CHL-6` *interpretation* (medium): Composite scores are computed over different subsets of metrics: Microsoft has the highest operating margin in the screen but no return-on-capital approximation, so neighbouring composites are not strictly comparable and small gaps between adjacent ranks are not meaningful. Values: MICROSOFT CORPORATION: operating margin, fiscal year ending 2026 [T458]-06 [T458]-30 [T458]: 46.8% [T458]; MICROSOFT CORPORATION: position in the fundamental ranking: rank 8 [T455]; Cencora, Inc.: fundamental composite score (mean direction-aware percentile): 0.539 [T451]; MICROSOFT CORPORATION: fundamental composite score (mean direction-aware percentile): 0.539 [T456]. Sources: [E14] [E6]. Derived from: `QNT-1`.
- `CHL-7` *unknown* (high): Why Walgreens Boots Alliance has no usable fiscal year after 2024-08-31 cannot be determined; including a stale year in a cross-sectional ranking may be a data artefact rather than a weak result. Values: WALGREENS BOOTS ALLIANCE, INC.: position in the fundamental ranking: rank 17 [T490]. Sources: [E11]. Derived from: `QNT-5`. Unknown because: no licence-cleared news or filing-status evidence explains the gap
- `CHL-8` *interpretation* (medium): The macro picture mixes dates: Treasury and ECB observations are for 2026-11-02 while NY Fed reference rates and Fed H series are for 2026-10-30, so spreads built across sources compare different days, and nothing after 2026-11-02 is observed for a report dated 2026-11-03. Values: US Treasury par yield, ten-year tenor (2026 [T192]-11 [T192]-02 [T192]): 4.91% [T192]; NY Fed EFFR (published rate): 3.88 [T496]; Fed H10 JRXWTFB: 121.6656 [T507]. Sources: [E1] [E2] [E3]. Derived from: `MAC-1`, `MAC-5`, `MAC-8`.

#### Risk Officer — `ok`
- Produced by `grok-bot-host-session`, model `unreported`, at `2026-11-03T07:58:10+00:00`.
- `RKO-1` *interpretation* (high): Price coverage risk: validated IEX closes exist for a limited symbol set and stop at the session of 2026-10-30 because the forward fill for the latest session failed, so any price-dependent conclusion is at least one session stale. Values: Symbols with an IEX validated close: 55 [T1]. Sources: [E5] [E19]. Derived from: `MAC-8`.
- `RKO-2` *unknown* (high): Event, geopolitical and news-driven risks and the causes of the rate and currency moves are not assessed; news evidence is metadata only. Sources: [E20]. Derived from: `MAC-9`. Unknown because: Licence terms keep headlines and bodies out of the packet; no second licence-cleared event source with content.
- `RKO-3` *unknown* (high): Valuation, expected returns and portfolio fit for the screened companies are not assessed: the fundamental screen is not joined to prices or to the paper holdings in this packet. Sources: [E5]. Unknown because: No valuation join and no marked holdings in the macro and quant packet.
- `RKO-4` *interpretation* (medium): Coverage risk: about a third of the universe is excluded from the ranking, across financials, a conglomerate, energy, autos, insurance, retail and a foreign filer, so the ranking is not representative of the universe and sector composition drives part of the ordering. Values: Companies in the screening universe: 25 [T4]; Companies ranked (enough screen metrics): 17 [T5]; Companies excluded from the ranking: 8 [T6]. Sources: [E6] [E8]. Derived from: `QNT-6`.
- `RKO-5` *interpretation* (high): Data-timing risk: fiscal year ends in the screen range from 2024-08-31 for Walgreens to 2026-08-30 for Costco, and universe membership uses frames that are not point-in-time, so cross-company comparisons mix different periods. Values: WALGREENS BOOTS ALLIANCE, INC.: position in the fundamental ranking: rank 17 [T490]. Sources: [E11] [E13] [E8]. Derived from: `QNT-5`, `QNT-7`.
- `RKO-6` *interpretation* (medium): Model risk: the composite gives equal weight to ratios with outliers and sign problems, so a single extreme or negative-denominator metric can move a company several places. Values: GENERAL MOTORS COMPANY: free cash flow relative to net income, fiscal year ending 2025 [T508]-12 [T508]-31 [T508]: 651.2% [T508]; Centene Corporation: free cash flow relative to net income, fiscal year ending 2025 [T532]-12 [T532]-31 [T532]: -64.7% [T532]. Sources: [E6]. Derived from: `QNT-2`, `QNT-3`.
- `RKO-7` *model_derived_estimate* (high): Provenance: Treasury, ECB, SEC, NY Fed and Fed Board sources are licence-cleared for AI use and no input fetch failures were recorded for these inputs; FRED is excluded by its terms and Yahoo and Stooq remain unvalidated. Values: Input fetch failures in this run: 0 [T7]. Sources: [E1] [E4] [E21] [E2] [E3] [E22] [E23] [E24]. Derived from: `MAC-1`, `MAC-5`.
- `RKO-8` *interpretation* (medium): Invalidation conditions: the macro description is superseded by Treasury or ECB publications after 2026-11-02 or NY Fed and Fed Board releases after 2026-10-30, and the screen conclusions by new or amended SEC filings, a change to `R/1` or `U/1`, or recovery of the missing metrics for excluded companies. Sources: [E6] [E8]. Derived from: `MAC-3`, `QNT-1`.

#### Forecast Auditor — `ok`
- Produced by `grok-bot-host-session`, model `unreported`, at `2026-11-03T07:59:35+00:00`.
- `AUD-1` *observed_fact* (high): The deterministic gate marks both proposals as registrable: question, outcome definition, horizon, evaluation date, baseline, benchmark, scoring method and a validated official outcome source are all defined before the outcome is known. Sources: [E25].
- `AUD-2` *interpretation* (medium): The ten-year proposal under `DF-RATES/1` is a Laplace-smoothed frequency of rises over overlapping windows; it extrapolates the longer-run upward tendency while the weekly and monthly changes described by the macro analyst are declines. Its effective sample is far smaller than the window count, so the probability is likely overconfident; it is acceptable only as a learning-loop exercise scored by Brier against the random-walk baseline. Sources: [E25]. Derived from: `MAC-4`, `MAC-6`.
- `AUD-3` *interpretation* (medium): The euro proposal under `DF-FX/1` is a zero-drift interval centred on the latest reference rate from short realised volatility, while its baseline is the min-max range of the pinned window, which sits mostly above the current rate; coverage scoring therefore compares methods that differ in centring as well as width, and this should be noted at evaluation. Sources: [E25]. Derived from: `MAC-7`.
- `AUD-4` *interpretation* (high): Neither proposal is a market view or evidence of skill; a single resolved case says nothing about either rule, and assessment needs many matured cases scored against their baselines with calibration, not hit rate alone. Sources: [E25]. Derived from: `AUD-1`.
- Forecast decision: **register**. both designs are measurable from validated official outcome sources; registered as learning-loop exercises with no skill claim.
  - `rates_10y_above`: **register**. measurable from the Treasury CSV; heuristic likely overconfident given recent declines, scored by Brier against the random-walk baseline
  - `fx_eurusd_interval80`: **register**. measurable from ECB reference rates; baseline band not centred on the reference value, noted for evaluation

#### Executive Synthesis — `ok`
- Produced by `grok-bot-host-session`, model `unreported`, at `2026-11-03T08:00:36+00:00`.
- `EXS-1` *interpretation* (high): Not actionable as a position view: validated prices stop at the session of 2026-10-30, news is metadata only and unverified, holdings carry no marks, and the screen is not joined to prices, so no valuation, expected return, timing or portfolio-fit statement is supported by this run. Values: Symbols with an IEX validated close: 55 [T1]. Sources: [E5] [E16] [E17]. Derived from: `RKO-1`, `RKO-2`, `RKO-3`, `TEC-6`, `PRT-4`, `NWV-4`.
- `EXS-2` *model_derived_estimate* (medium): Rates: on 2026-11-02 the Treasury par curve slopes upward across all tenors. Every tenor fell over the week, by similar small amounts from six-month to ten-year; over the month the belly and long end fell clearly while the bill end was roughly flat. Values: Curve spread, ten-year minus two-year (2026 [T198]-11 [T198]-02 [T198]): 0.32% [T198]; Curve spread, ten-year minus three-month (2026 [T199]-11 [T199]-02 [T199]): 0.70% [T199]; Change in five-year par yield over one week (to 2026 [T190]-11 [T190]-02, [T190] from 2026 [T190]-10 [T190]-26 [T190]): -14 [T190] bp; Change in ten-year par yield over one month (to 2026 [T194]-11 [T194]-02, [T194] from 2026 [T194]-10 [T194]-02 [T194]): -37 [T194] bp. Sources: [E1]. Derived from: `MAC-3`, `MAC-4`, `CHL-2`, `CHL-8`.
- `EXS-3` *interpretation* (medium): Policy: EFFR sits at the target-range midpoint and was unchanged over five days. Whether the curve prices easing is contested: the macro analyst reads term yields above the midpoint as no easing priced, while the challenger points to the monthly fall in the two-year and the narrowing two-year spread to EFFR as movement toward lower policy rates. Values: NY Fed EFFR (published rate): 3.88 [T496]; FOMC target range midpoint (NY Fed EFFR row): 3.875 [T497]; H.15 [T506] 2y-EFFR change over 5d: -13.0 [T506]. Sources: [E2] [E3]. Derived from: `MAC-5`, `MAC-6`, `CHL-1`.
- `EXS-4` *model_derived_estimate* (medium): Exchange rates: over the week to 2026-11-02 the euro rose against the dollar and yen and fell against sterling and the Swiss franc; over the month it fell most against sterling. These are endpoint changes with no measure of normal variation. Values: ECB euro reference rate, USD per EUR (2026 [T405]-11 [T405]-02 [T405]): 1.1216 [T405] USD per EUR; Relative change of USD per EUR over one week (to 2026 [T406]-11 [T406]-02 [T406]): +0.25% [T406]; Relative change of GBP per EUR over one month (to 2026 [T410]-11 [T410]-02 [T410]): -1.71% [T410]. Sources: [E4]. Derived from: `MAC-7`.
- `EXS-5` *interpretation* (medium): Prices: the equity index funds fell sharply over the two sessions to 2026-10-30 after a rebound, with QQQ weaker than SPY, while TLT edged up; this is a short-term momentum break, not an established trend, and the latest session is missing from validated data. Values: SPY IEX daily close series: 60 [T164] points, from 2026 [T164]-08 [T164]-07 [T164] to 2026 [T164]-10 [T164]-30, [T164] last 755.72 [T164]; QQQ IEX daily close series: 60 [T162] points, from 2026 [T162]-08 [T162]-07 [T162] to 2026 [T162]-10 [T162]-30, [T162] last 690.54 [T162]. Derived from: `TEC-2`, `TEC-5`, `TEC-3`.
- `EXS-6` *interpretation* (medium): Fundamentals: General Motors, Meta Platforms and Alphabet lead the ranking under `R/1` and Walgreens Boots Alliance trails it. The lead rests partly on cash-conversion outliers, the robustness of Meta and Alphabet is contested, composites use different metric subsets, and about a third of the universe is unranked across several sectors. Values: GENERAL MOTORS COMPANY: position in the fundamental ranking: rank 1 [T417]; Companies excluded from the ranking: 8 [T6]. Sources: [E6]. Derived from: `QNT-1`, `QNT-2`, `QNT-4`, `CHL-3`, `CHL-4`, `CHL-6`, `QNT-6`, `CHL-5`, `RKO-4`.
- `EXS-7` *interpretation* (medium): Paper portfolio: exposure at cost is dominated by SPY and QQQ, which overlap heavily, with a small software-tilted single-stock sleeve; at-market risk cannot be stated without marks. Values: Open paper positions: 28 [T2]; Paper cash balance: USD 44,667.76 [T3]. Sources: [E17]. Derived from: `PRT-2`, `PRT-3`.
- `EXS-8` *interpretation* (high): Forecasts: the gate and the auditor register a ten-year Treasury direction forecast and a euro-dollar interval forecast as learning-loop exercises with no skill claim; the direction heuristic assigns a high probability to a rise although recent changes are declines. Sources: [E25]. Derived from: `AUD-1`, `AUD-2`, `AUD-3`, `AUD-4`.
- `EXS-9` *interpretation* (medium): Research next steps, not position actions: repair the IEX forward fill so the latest session is validated; align macro dates across sources before building spreads; obtain a second licence-cleared news source with content for verification; join marks to holdings; and run a ranking sensitivity check with outlier-robust cash conversion. Sources: [E5]. Derived from: `RKO-1`, `CHL-8`, `NWV-4`, `CHL-4`.
- Conflict `CHL-1` vs `MAC-6`: **unresolved**. Term yields above the policy midpoint versus a falling two-year and a narrowing two-year spread to EFFR; whether easing is priced depends on term-premium assumptions not in the packet.
- Conflict `CHL-2` vs `MAC-4`: **both_partially**. Weekly declines are real but similar in size across the belly; the five-year being largest is not shown to be meaningful.
- Conflict `CHL-3` vs `QNT-4`: **unresolved**. Robustness of Meta and Alphabet is untested: Meta lacks a share-count metric and Alphabet has a quality-check failure; needs a sensitivity run.
- Conflict `CHL-5` vs `QNT-6`: **both_partially**. Exclusions span autos, insurance, retail and a foreign filer as well as financials, a conglomerate and energy; the non-representativeness conclusion stands.

### Conflicts (all recorded contradictions)

- `CHL-1` (challenger) contradicts `MAC-6`
- `CHL-2` (challenger) contradicts `MAC-4`
- `CHL-3` (challenger) contradicts `QNT-4`
- `CHL-5` (challenger) contradicts `QNT-6`

### Abstentions

- None.

### Forecast gate (deterministic)

- Decision: **per_proposal**.
- rates_10y_above: register
- fx_eurusd_interval80: register

### Evidence excluded from agents

- None.

### Dependencies and evidence correlation

- All agents draw on the same packet sources; agreement between agents is NOT independent confirmation. Only differing evidence bases add information.
- Data sources behind accepted claims: `source:alpaca_benzinga_meta`, `source:ecb_eurofxref`, `source:fed_ddp`, `source:iex_hist`, `source:internal`, `source:nyfed_markets`, `source:sec_edgar`, `source:us_treasury`.

| Agent pair | Shared evidence items | Overlap (Jaccard) |
|---|---|---|
| Macro Analyst / Quantitative Analyst | `0` | `0.0` |
| Macro Analyst / Technical Analyst | `1` | `0.011` |
| Macro Analyst / Geopolitical Analyst | `0` | `0.0` |
| Macro Analyst / News Verification | `0` | `0.0` |
| Macro Analyst / Portfolio Analyst | `1` | `0.012` |
| Macro Analyst / Challenger | `25` | `0.159` |
| Macro Analyst / Risk Officer | `5` | `0.05` |
| Macro Analyst / Forecast Auditor | `0` | `0.0` |
| Macro Analyst / Executive Synthesis | `33` | `0.371` |
| Quantitative Analyst / Technical Analyst | `1` | `0.008` |
| Quantitative Analyst / Geopolitical Analyst | `0` | `0.0` |
| Quantitative Analyst / News Verification | `0` | `0.0` |
| Quantitative Analyst / Portfolio Analyst | `1` | `0.008` |
| Quantitative Analyst / Challenger | `31` | `0.165` |
| Quantitative Analyst / Risk Officer | `15` | `0.117` |
| Quantitative Analyst / Forecast Auditor | `0` | `0.0` |
| Quantitative Analyst / Executive Synthesis | `5` | `0.032` |
| Technical Analyst / Geopolitical Analyst | `0` | `0.0` |
| Technical Analyst / News Verification | `0` | `0.0` |
| Technical Analyst / Portfolio Analyst | `2` | `0.065` |
| Technical Analyst / Challenger | `1` | `0.008` |
| Technical Analyst / Risk Officer | `2` | `0.039` |
| Technical Analyst / Forecast Auditor | `0` | `0.0` |
| Technical Analyst / Executive Synthesis | `5` | `0.078` |
| Geopolitical Analyst / News Verification | `3` | `1.0` |
| Geopolitical Analyst / Portfolio Analyst | `0` | `0.0` |
| Geopolitical Analyst / Challenger | `0` | `0.0` |
| Geopolitical Analyst / Risk Officer | `0` | `0.0` |
| Geopolitical Analyst / Forecast Auditor | `0` | `0.0` |
| Geopolitical Analyst / Executive Synthesis | `1` | `0.02` |
| News Verification / Portfolio Analyst | `0` | `0.0` |
| News Verification / Challenger | `0` | `0.0` |
| News Verification / Risk Officer | `0` | `0.0` |
| News Verification / Forecast Auditor | `0` | `0.0` |
| News Verification / Executive Synthesis | `1` | `0.02` |
| Portfolio Analyst / Challenger | `1` | `0.008` |
| Portfolio Analyst / Risk Officer | `2` | `0.048` |
| Portfolio Analyst / Forecast Auditor | `0` | `0.0` |
| Portfolio Analyst / Executive Synthesis | `5` | `0.091` |
| Challenger / Risk Officer | `18` | `0.148` |
| Challenger / Forecast Auditor | `0` | `0.0` |
| Challenger / Executive Synthesis | `21` | `0.156` |
| Risk Officer / Forecast Auditor | `0` | `0.0` |
| Risk Officer / Executive Synthesis | `10` | `0.143` |
| Forecast Auditor / Executive Synthesis | `1` | `0.021` |

## Forecasts (deterministic, pre-registered, no skill claimed)

- `rates_10y_above` (`DF-RATES/1`): Will the US Treasury ten-year par yield on the last published date on or before 2026-12-03 be above its 2026-11-02 value? Forecast: probability 0.728 [T533] vs baseline 0.500 [T533]. Evaluation date `2026-12-03`; scoring `brier`; outcome source `us_treasury`. **registered** as `FC:UST10Y:above_latest:2026-11-03:v1`.
- `fx_eurusd_interval80` (`DF-FX/1`): What central interval (eighty percent nominal coverage) contains the ECB EUR/USD reference rate on the last published date on or before 2026-12-03? Forecast: interval 1.1032 [T534] to 1.1404 [T534] USD per EUR vs baseline 1.1130 [T534] to 1.1699 [T534]. Evaluation date `2026-12-03`; scoring `interval_coverage`; outcome source `ecb_eurofxref`. **registered** as `FC:EURUSD:interval80:2026-11-03:v1`.
- These exist to exercise the learning loop on outcomes that official sources measure reliably. They are not market views.

- Day packet: `debate/2026-11-03/00_pacote.json` (calendar, IEX series, Treasury `T:rates:ust`, ECB `T:fx:ecb:eurusd`). A later resume of this date rewrites that file from the pinned inputs.

## Learning loop status

- `FC:EURUSD:interval80:2026-10-20:v1`: state `open`, action `none`
- `FC:EURUSD:interval80:2026-10-21:v1`: state `open`, action `none`
- `FC:EURUSD:interval80:2026-10-22:v1`: state `open`, action `none`
- `FC:EURUSD:interval80:2026-10-23:v1`: state `open`, action `none`
- `FC:EURUSD:interval80:2026-10-26:v1`: state `open`, action `none`
- `FC:EURUSD:interval80:2026-10-28:v1`: state `open`, action `none`
- `FC:EURUSD:interval80:2026-11-02:v1`: state `open`, action `none`
- `FC:EURUSD:interval80:2026-11-03:v1`: state `open`, action `none`
- `FC:UST10Y:above_latest:2026-10-20:v1`: state `open`, action `none`
- `FC:UST10Y:above_latest:2026-10-21:v1`: state `open`, action `none`
- `FC:UST10Y:above_latest:2026-10-22:v1`: state `open`, action `none`
- `FC:UST10Y:above_latest:2026-10-23:v1`: state `open`, action `none`
- `FC:UST10Y:above_latest:2026-10-26:v1`: state `open`, action `none`
- `FC:UST10Y:above_latest:2026-10-28:v1`: state `open`, action `none`
- `FC:UST10Y:above_latest:2026-11-02:v1`: state `open`, action `none`
- `FC:UST10Y:above_latest:2026-11-03:v1`: state `open`, action `none`
- No forecast has matured yet unless listed as evaluated above; there is no track record and no claim of learning or skill.

## Appendix A: references

- [T1] `T:dq:prices:symbols`: Symbols with an IEX validated close | inputs:  | sources: internal
- [T2] `T:portfolio:positions:count`: Open paper positions | inputs: E:portfolio:holdings | sources: internal
- [T3] `T:portfolio:cash`: Paper cash balance | inputs: E:portfolio:holdings | sources: internal
- [T4] `T:dq:universe:size`: Companies in the screening universe | inputs:  | sources: internal
- [T5] `T:dq:rank:ranked`: Companies ranked (enough screen metrics) | inputs:  | sources: internal
- [T6] `T:dq:rank:excluded`: Companies excluded from the ranking | inputs:  | sources: internal
- [T7] `T:dq:fetch:failures`: Input fetch failures in this run | inputs:  | sources: internal
- [T8] `T:price:validated:iex:AAPL:rel_diff`: AAPL absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:AAPL:2026-10-30 | sources: internal
- [T9] `T:price:validated:iex:AAPL:2026-10-30`: AAPL IEX session close | inputs:  | sources: iex_hist
- [T10] `T:price:validated:iex:ADBE:rel_diff`: ADBE absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:ADBE:2026-10-30 | sources: internal
- [T11] `T:price:validated:iex:ADBE:2026-10-30`: ADBE IEX session close | inputs:  | sources: iex_hist
- [T12] `T:price:validated:iex:AMZN:rel_diff`: AMZN absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:AMZN:2026-10-30 | sources: internal
- [T13] `T:price:validated:iex:AMZN:2026-10-30`: AMZN IEX session close | inputs:  | sources: iex_hist
- [T14] `T:price:validated:iex:APP:rel_diff`: APP absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:APP:2026-10-30 | sources: internal
- [T15] `T:price:validated:iex:APP:2026-10-30`: APP IEX session close | inputs:  | sources: iex_hist
- [T16] `T:price:validated:iex:BRK.B:rel_diff`: BRK.B absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:BRK.B:2026-10-30 | sources: internal
- [T17] `T:price:validated:iex:BRK.B:2026-10-30`: BRK.B IEX session close | inputs:  | sources: iex_hist
- [T18] `T:price:validated:iex:CAH:rel_diff`: CAH absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:CAH:2026-10-30 | sources: internal
- [T19] `T:price:validated:iex:CAH:2026-10-30`: CAH IEX session close | inputs:  | sources: iex_hist
- [T20] `T:price:validated:iex:CARG:rel_diff`: CARG absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:CARG:2026-10-30 | sources: internal
- [T21] `T:price:validated:iex:CARG:2026-10-30`: CARG IEX session close | inputs:  | sources: iex_hist
- [T22] `T:price:validated:iex:CART:rel_diff`: CART absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:CART:2026-10-30 | sources: internal
- [T23] `T:price:validated:iex:CART:2026-10-30`: CART IEX session close | inputs:  | sources: iex_hist
- [T24] `T:price:validated:iex:CHE:rel_diff`: CHE absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:CHE:2026-10-30 | sources: internal
- [T25] `T:price:validated:iex:CHE:2026-10-30`: CHE IEX session close | inputs:  | sources: iex_hist
- [T26] `T:price:validated:iex:CI:rel_diff`: CI absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:CI:2026-10-30 | sources: internal
- [T27] `T:price:validated:iex:CI:2026-10-30`: CI IEX session close | inputs:  | sources: iex_hist
- [T28] `T:price:validated:iex:CNC:rel_diff`: CNC absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:CNC:2026-10-30 | sources: internal
- [T29] `T:price:validated:iex:CNC:2026-10-30`: CNC IEX session close | inputs:  | sources: iex_hist
- [T30] `T:price:validated:iex:COKE:rel_diff`: COKE absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:COKE:2026-10-30 | sources: internal
- [T31] `T:price:validated:iex:COKE:2026-10-30`: COKE IEX session close | inputs:  | sources: iex_hist
- [T32] `T:price:validated:iex:COR:rel_diff`: COR absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:COR:2026-10-30 | sources: internal
- [T33] `T:price:validated:iex:COR:2026-10-30`: COR IEX session close | inputs:  | sources: iex_hist
- [T34] `T:price:validated:iex:COST:rel_diff`: COST absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:COST:2026-10-30 | sources: internal
- [T35] `T:price:validated:iex:COST:2026-10-30`: COST IEX session close | inputs:  | sources: iex_hist
- [T36] `T:price:validated:iex:CVS:rel_diff`: CVS absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:CVS:2026-10-30 | sources: internal
- [T37] `T:price:validated:iex:CVS:2026-10-30`: CVS IEX session close | inputs:  | sources: iex_hist
- [T38] `T:price:validated:iex:CVX:rel_diff`: CVX absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:CVX:2026-10-30 | sources: internal
- [T39] `T:price:validated:iex:CVX:2026-10-30`: CVX IEX session close | inputs:  | sources: iex_hist
- [T40] `T:price:validated:iex:DBX:rel_diff`: DBX absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:DBX:2026-10-30 | sources: internal
- [T41] `T:price:validated:iex:DBX:2026-10-30`: DBX IEX session close | inputs:  | sources: iex_hist
- [T42] `T:price:validated:iex:DECK:rel_diff`: DECK absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:DECK:2026-10-30 | sources: internal
- [T43] `T:price:validated:iex:DECK:2026-10-30`: DECK IEX session close | inputs:  | sources: iex_hist
- [T44] `T:price:validated:iex:DOCS:rel_diff`: DOCS absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:DOCS:2026-10-30 | sources: internal
- [T45] `T:price:validated:iex:DOCS:2026-10-30`: DOCS IEX session close | inputs:  | sources: iex_hist
- [T46] `T:price:validated:iex:ELV:rel_diff`: ELV absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:ELV:2026-10-30 | sources: internal
- [T47] `T:price:validated:iex:ELV:2026-10-30`: ELV IEX session close | inputs:  | sources: iex_hist
- [T48] `T:price:validated:iex:EXEL:rel_diff`: EXEL absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:EXEL:2026-10-30 | sources: internal
- [T49] `T:price:validated:iex:EXEL:2026-10-30`: EXEL IEX session close | inputs:  | sources: iex_hist
- [T50] `T:price:validated:iex:F:rel_diff`: F absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:F:2026-10-30 | sources: internal
- [T51] `T:price:validated:iex:F:2026-10-30`: F IEX session close | inputs:  | sources: iex_hist
- [T52] `T:price:validated:iex:FICO:rel_diff`: FICO absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:FICO:2026-10-30 | sources: internal
- [T53] `T:price:validated:iex:FICO:2026-10-30`: FICO IEX session close | inputs:  | sources: iex_hist
- [T54] `T:price:validated:iex:FXE:rel_diff`: FXE absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:FXE:2026-10-30 | sources: internal
- [T55] `T:price:validated:iex:FXE:2026-10-30`: FXE IEX session close | inputs:  | sources: iex_hist
- [T56] `T:price:validated:iex:GM:rel_diff`: GM absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:GM:2026-10-30 | sources: internal
- [T57] `T:price:validated:iex:GM:2026-10-30`: GM IEX session close | inputs:  | sources: iex_hist
- [T58] `T:price:validated:iex:GOOGL:rel_diff`: GOOGL absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:GOOGL:2026-10-30 | sources: internal
- [T59] `T:price:validated:iex:GOOGL:2026-10-30`: GOOGL IEX session close | inputs:  | sources: iex_hist
- [T60] `T:price:validated:iex:GRND:rel_diff`: GRND absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:GRND:2026-10-30 | sources: internal
- [T61] `T:price:validated:iex:GRND:2026-10-30`: GRND IEX session close | inputs:  | sources: iex_hist
- [T62] `T:price:validated:iex:HD:rel_diff`: HD absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:HD:2026-10-30 | sources: internal
- [T63] `T:price:validated:iex:HD:2026-10-30`: HD IEX session close | inputs:  | sources: iex_hist
- [T64] `T:price:validated:iex:IBTA:rel_diff`: IBTA absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:IBTA:2026-10-30 | sources: internal
- [T65] `T:price:validated:iex:IBTA:2026-10-30`: IBTA IEX session close | inputs:  | sources: iex_hist
- [T66] `T:price:validated:iex:IDXX:rel_diff`: IDXX absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:IDXX:2026-10-30 | sources: internal
- [T67] `T:price:validated:iex:IDXX:2026-10-30`: IDXX IEX session close | inputs:  | sources: iex_hist
- [T68] `T:price:validated:iex:IEF:rel_diff`: IEF absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:IEF:2026-10-30 | sources: internal
- [T69] `T:price:validated:iex:IEF:2026-10-30`: IEF IEX session close | inputs:  | sources: iex_hist
- [T70] `T:price:validated:iex:INTA:rel_diff`: INTA absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:INTA:2026-10-30 | sources: internal
- [T71] `T:price:validated:iex:INTA:2026-10-30`: INTA IEX session close | inputs:  | sources: iex_hist
- [T72] `T:price:validated:iex:JD:rel_diff`: JD absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:JD:2026-10-30 | sources: internal
- [T73] `T:price:validated:iex:JD:2026-10-30`: JD IEX session close | inputs:  | sources: iex_hist
- [T74] `T:price:validated:iex:JPM:rel_diff`: JPM absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:JPM:2026-10-30 | sources: internal
- [T75] `T:price:validated:iex:JPM:2026-10-30`: JPM IEX session close | inputs:  | sources: iex_hist
- [T76] `T:price:validated:iex:KR:rel_diff`: KR absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:KR:2026-10-30 | sources: internal
- [T77] `T:price:validated:iex:KR:2026-10-30`: KR IEX session close | inputs:  | sources: iex_hist
- [T78] `T:price:validated:iex:KROS:rel_diff`: KROS absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:KROS:2026-10-30 | sources: internal
- [T79] `T:price:validated:iex:KROS:2026-10-30`: KROS IEX session close | inputs:  | sources: iex_hist
- [T80] `T:price:validated:iex:MANH:rel_diff`: MANH absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:MANH:2026-10-30 | sources: internal
- [T81] `T:price:validated:iex:MANH:2026-10-30`: MANH IEX session close | inputs:  | sources: iex_hist
- [T82] `T:price:validated:iex:MCK:rel_diff`: MCK absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:MCK:2026-10-30 | sources: internal
- [T83] `T:price:validated:iex:MCK:2026-10-30`: MCK IEX session close | inputs:  | sources: iex_hist
- [T84] `T:price:validated:iex:MEDP:rel_diff`: MEDP absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:MEDP:2026-10-30 | sources: internal
- [T85] `T:price:validated:iex:MEDP:2026-10-30`: MEDP IEX session close | inputs:  | sources: iex_hist
- [T86] `T:price:validated:iex:META:rel_diff`: META absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:META:2026-10-30 | sources: internal
- [T87] `T:price:validated:iex:META:2026-10-30`: META IEX session close | inputs:  | sources: iex_hist
- [T88] `T:price:validated:iex:MSCI:rel_diff`: MSCI absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:MSCI:2026-10-30 | sources: internal
- [T89] `T:price:validated:iex:MSCI:2026-10-30`: MSCI IEX session close | inputs:  | sources: iex_hist
- [T90] `T:price:validated:iex:MSFT:rel_diff`: MSFT absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:MSFT:2026-10-30 | sources: internal
- [T91] `T:price:validated:iex:MSFT:2026-10-30`: MSFT IEX session close | inputs:  | sources: iex_hist
- [T92] `T:price:validated:iex:NVR:rel_diff`: NVR absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:NVR:2026-10-30 | sources: internal
- [T93] `T:price:validated:iex:NVR:2026-10-30`: NVR IEX session close | inputs:  | sources: iex_hist
- [T94] `T:price:validated:iex:PEGA:rel_diff`: PEGA absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:PEGA:2026-10-30 | sources: internal
- [T95] `T:price:validated:iex:PEGA:2026-10-30`: PEGA IEX session close | inputs:  | sources: iex_hist
- [T96] `T:price:validated:iex:QQQ:rel_diff`: QQQ absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:QQQ:2026-10-30 | sources: internal
- [T97] `T:price:validated:iex:QQQ:2026-10-30`: QQQ IEX session close | inputs:  | sources: iex_hist
- [T98] `T:price:validated:iex:RUM:rel_diff`: RUM absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:RUM:2026-10-30 | sources: internal
- [T99] `T:price:validated:iex:RUM:2026-10-30`: RUM IEX session close | inputs:  | sources: iex_hist
- [T100] `T:price:validated:iex:SPY:rel_diff`: SPY absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:SPY:2026-10-30 | sources: internal
- [T101] `T:price:validated:iex:SPY:2026-10-30`: SPY IEX session close | inputs:  | sources: iex_hist
- [T102] `T:price:validated:iex:TEAM:rel_diff`: TEAM absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:TEAM:2026-10-30 | sources: internal
- [T103] `T:price:validated:iex:TEAM:2026-10-30`: TEAM IEX session close | inputs:  | sources: iex_hist
- [T104] `T:price:validated:iex:TLT:rel_diff`: TLT absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:TLT:2026-10-30 | sources: internal
- [T105] `T:price:validated:iex:TLT:2026-10-30`: TLT IEX session close | inputs:  | sources: iex_hist
- [T106] `T:price:validated:iex:UNH:rel_diff`: UNH absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:UNH:2026-10-30 | sources: internal
- [T107] `T:price:validated:iex:UNH:2026-10-30`: UNH IEX session close | inputs:  | sources: iex_hist
- [T108] `T:price:validated:iex:UUP:rel_diff`: UUP absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:UUP:2026-10-30 | sources: internal
- [T109] `T:price:validated:iex:UUP:2026-10-30`: UUP IEX session close | inputs:  | sources: iex_hist
- [T110] `T:price:validated:iex:WING:rel_diff`: WING absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:WING:2026-10-30 | sources: internal
- [T111] `T:price:validated:iex:WING:2026-10-30`: WING IEX session close | inputs:  | sources: iex_hist
- [T112] `T:price:validated:iex:WMT:rel_diff`: WMT absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:WMT:2026-10-30 | sources: internal
- [T113] `T:price:validated:iex:WMT:2026-10-30`: WMT IEX session close | inputs:  | sources: iex_hist
- [T114] `T:price:validated:iex:XOM:rel_diff`: XOM absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:XOM:2026-10-30 | sources: internal
- [T115] `T:price:validated:iex:XOM:2026-10-30`: XOM IEX session close | inputs:  | sources: iex_hist
- [T116] `T:price:validated:iex:YELP:rel_diff`: YELP absolute relative difference of the in-memory SIP cross-check | inputs: T:price:validated:iex:YELP:2026-10-30 | sources: internal
- [T117] `T:price:validated:iex:YELP:2026-10-30`: YELP IEX session close | inputs:  | sources: iex_hist
- [T118] `T:price:series:iex:AAPL`: AAPL IEX daily close series | inputs:  | sources: iex_hist
- [T119] `T:price:series:iex:ADBE`: ADBE IEX daily close series | inputs:  | sources: iex_hist
- [T120] `T:price:series:iex:AMZN`: AMZN IEX daily close series | inputs:  | sources: iex_hist
- [T121] `T:price:series:iex:APP`: APP IEX daily close series | inputs:  | sources: iex_hist
- [T122] `T:price:series:iex:BRK.B`: BRK.B IEX daily close series | inputs:  | sources: iex_hist
- [T123] `T:price:series:iex:CAH`: CAH IEX daily close series | inputs:  | sources: iex_hist
- [T124] `T:price:series:iex:CARG`: CARG IEX daily close series | inputs:  | sources: iex_hist
- [T125] `T:price:series:iex:CART`: CART IEX daily close series | inputs:  | sources: iex_hist
- [T126] `T:price:series:iex:CHE`: CHE IEX daily close series | inputs:  | sources: iex_hist
- [T127] `T:price:series:iex:CI`: CI IEX daily close series | inputs:  | sources: iex_hist
- [T128] `T:price:series:iex:CNC`: CNC IEX daily close series | inputs:  | sources: iex_hist
- [T129] `T:price:series:iex:COKE`: COKE IEX daily close series | inputs:  | sources: iex_hist
- [T130] `T:price:series:iex:COR`: COR IEX daily close series | inputs:  | sources: iex_hist
- [T131] `T:price:series:iex:COST`: COST IEX daily close series | inputs:  | sources: iex_hist
- [T132] `T:price:series:iex:CVS`: CVS IEX daily close series | inputs:  | sources: iex_hist
- [T133] `T:price:series:iex:CVX`: CVX IEX daily close series | inputs:  | sources: iex_hist
- [T134] `T:price:series:iex:DBX`: DBX IEX daily close series | inputs:  | sources: iex_hist
- [T135] `T:price:series:iex:DECK`: DECK IEX daily close series | inputs:  | sources: iex_hist
- [T136] `T:price:series:iex:DOCS`: DOCS IEX daily close series | inputs:  | sources: iex_hist
- [T137] `T:price:series:iex:ELV`: ELV IEX daily close series | inputs:  | sources: iex_hist
- [T138] `T:price:series:iex:EXEL`: EXEL IEX daily close series | inputs:  | sources: iex_hist
- [T139] `T:price:series:iex:F`: F IEX daily close series | inputs:  | sources: iex_hist
- [T140] `T:price:series:iex:FICO`: FICO IEX daily close series | inputs:  | sources: iex_hist
- [T141] `T:price:series:iex:FXE`: FXE IEX daily close series | inputs:  | sources: iex_hist
- [T142] `T:price:series:iex:GM`: GM IEX daily close series | inputs:  | sources: iex_hist
- [T143] `T:price:series:iex:GOOGL`: GOOGL IEX daily close series | inputs:  | sources: iex_hist
- [T144] `T:price:series:iex:GRND`: GRND IEX daily close series | inputs:  | sources: iex_hist
- [T145] `T:price:series:iex:HD`: HD IEX daily close series | inputs:  | sources: iex_hist
- [T146] `T:price:series:iex:IBTA`: IBTA IEX daily close series | inputs:  | sources: iex_hist
- [T147] `T:price:series:iex:IDXX`: IDXX IEX daily close series | inputs:  | sources: iex_hist
- [T148] `T:price:series:iex:IEF`: IEF IEX daily close series | inputs:  | sources: iex_hist
- [T149] `T:price:series:iex:INTA`: INTA IEX daily close series | inputs:  | sources: iex_hist
- [T150] `T:price:series:iex:JD`: JD IEX daily close series | inputs:  | sources: iex_hist
- [T151] `T:price:series:iex:JPM`: JPM IEX daily close series | inputs:  | sources: iex_hist
- [T152] `T:price:series:iex:KR`: KR IEX daily close series | inputs:  | sources: iex_hist
- [T153] `T:price:series:iex:KROS`: KROS IEX daily close series | inputs:  | sources: iex_hist
- [T154] `T:price:series:iex:MANH`: MANH IEX daily close series | inputs:  | sources: iex_hist
- [T155] `T:price:series:iex:MCK`: MCK IEX daily close series | inputs:  | sources: iex_hist
- [T156] `T:price:series:iex:MEDP`: MEDP IEX daily close series | inputs:  | sources: iex_hist
- [T157] `T:price:series:iex:META`: META IEX daily close series | inputs:  | sources: iex_hist
- [T158] `T:price:series:iex:MSCI`: MSCI IEX daily close series | inputs:  | sources: iex_hist
- [T159] `T:price:series:iex:MSFT`: MSFT IEX daily close series | inputs:  | sources: iex_hist
- [T160] `T:price:series:iex:NVR`: NVR IEX daily close series | inputs:  | sources: iex_hist
- [T161] `T:price:series:iex:PEGA`: PEGA IEX daily close series | inputs:  | sources: iex_hist
- [T162] `T:price:series:iex:QQQ`: QQQ IEX daily close series | inputs:  | sources: iex_hist
- [T163] `T:price:series:iex:RUM`: RUM IEX daily close series | inputs:  | sources: iex_hist
- [T164] `T:price:series:iex:SPY`: SPY IEX daily close series | inputs:  | sources: iex_hist
- [T165] `T:price:series:iex:TEAM`: TEAM IEX daily close series | inputs:  | sources: iex_hist
- [T166] `T:price:series:iex:TLT`: TLT IEX daily close series | inputs:  | sources: iex_hist
- [T167] `T:price:series:iex:UNH`: UNH IEX daily close series | inputs:  | sources: iex_hist
- [T168] `T:price:series:iex:UUP`: UUP IEX daily close series | inputs:  | sources: iex_hist
- [T169] `T:price:series:iex:WING`: WING IEX daily close series | inputs:  | sources: iex_hist
- [T170] `T:price:series:iex:WMT`: WMT IEX daily close series | inputs:  | sources: iex_hist
- [T171] `T:price:series:iex:XOM`: XOM IEX daily close series | inputs:  | sources: iex_hist
- [T172] `T:price:series:iex:YELP`: YELP IEX daily close series | inputs:  | sources: iex_hist
- [T173] `T:news:items:benzinga`: Benzinga metadata items in the packet | inputs:  | sources: alpaca_benzinga_meta
- [T174] `T:rates:obs:1Mo:2026-11-02`: US Treasury par yield, one-month tenor (2026-11-02) | inputs: UST:PAR:1Mo@2026-11-02 | sources: us_treasury
- [T175] `T:rates:chg:1Mo:1w`: Change in one-month par yield over one week (to 2026-11-02, from 2026-10-26) | formula: yield_end - yield_start | inputs: UST:PAR:1Mo@2026-11-02, UST:PAR:1Mo@2026-10-26 | sources: us_treasury
- [T176] `T:rates:chg:1Mo:1m`: Change in one-month par yield over one month (to 2026-11-02, from 2026-10-02) | formula: yield_end - yield_start | inputs: UST:PAR:1Mo@2026-11-02, UST:PAR:1Mo@2026-10-02 | sources: us_treasury
- [T177] `T:rates:obs:3Mo:2026-11-02`: US Treasury par yield, three-month tenor (2026-11-02) | inputs: UST:PAR:3Mo@2026-11-02 | sources: us_treasury
- [T178] `T:rates:chg:3Mo:1w`: Change in three-month par yield over one week (to 2026-11-02, from 2026-10-26) | formula: yield_end - yield_start | inputs: UST:PAR:3Mo@2026-11-02, UST:PAR:3Mo@2026-10-26 | sources: us_treasury
- [T179] `T:rates:chg:3Mo:1m`: Change in three-month par yield over one month (to 2026-11-02, from 2026-10-02) | formula: yield_end - yield_start | inputs: UST:PAR:3Mo@2026-11-02, UST:PAR:3Mo@2026-10-02 | sources: us_treasury
- [T180] `T:rates:obs:6Mo:2026-11-02`: US Treasury par yield, six-month tenor (2026-11-02) | inputs: UST:PAR:6Mo@2026-11-02 | sources: us_treasury
- [T181] `T:rates:chg:6Mo:1w`: Change in six-month par yield over one week (to 2026-11-02, from 2026-10-26) | formula: yield_end - yield_start | inputs: UST:PAR:6Mo@2026-11-02, UST:PAR:6Mo@2026-10-26 | sources: us_treasury
- [T182] `T:rates:chg:6Mo:1m`: Change in six-month par yield over one month (to 2026-11-02, from 2026-10-02) | formula: yield_end - yield_start | inputs: UST:PAR:6Mo@2026-11-02, UST:PAR:6Mo@2026-10-02 | sources: us_treasury
- [T183] `T:rates:obs:1Yr:2026-11-02`: US Treasury par yield, one-year tenor (2026-11-02) | inputs: UST:PAR:1Yr@2026-11-02 | sources: us_treasury
- [T184] `T:rates:chg:1Yr:1w`: Change in one-year par yield over one week (to 2026-11-02, from 2026-10-26) | formula: yield_end - yield_start | inputs: UST:PAR:1Yr@2026-11-02, UST:PAR:1Yr@2026-10-26 | sources: us_treasury
- [T185] `T:rates:chg:1Yr:1m`: Change in one-year par yield over one month (to 2026-11-02, from 2026-10-02) | formula: yield_end - yield_start | inputs: UST:PAR:1Yr@2026-11-02, UST:PAR:1Yr@2026-10-02 | sources: us_treasury
- [T186] `T:rates:obs:2Yr:2026-11-02`: US Treasury par yield, two-year tenor (2026-11-02) | inputs: UST:PAR:2Yr@2026-11-02 | sources: us_treasury
- [T187] `T:rates:chg:2Yr:1w`: Change in two-year par yield over one week (to 2026-11-02, from 2026-10-26) | formula: yield_end - yield_start | inputs: UST:PAR:2Yr@2026-11-02, UST:PAR:2Yr@2026-10-26 | sources: us_treasury
- [T188] `T:rates:chg:2Yr:1m`: Change in two-year par yield over one month (to 2026-11-02, from 2026-10-02) | formula: yield_end - yield_start | inputs: UST:PAR:2Yr@2026-11-02, UST:PAR:2Yr@2026-10-02 | sources: us_treasury
- [T189] `T:rates:obs:5Yr:2026-11-02`: US Treasury par yield, five-year tenor (2026-11-02) | inputs: UST:PAR:5Yr@2026-11-02 | sources: us_treasury
- [T190] `T:rates:chg:5Yr:1w`: Change in five-year par yield over one week (to 2026-11-02, from 2026-10-26) | formula: yield_end - yield_start | inputs: UST:PAR:5Yr@2026-11-02, UST:PAR:5Yr@2026-10-26 | sources: us_treasury
- [T191] `T:rates:chg:5Yr:1m`: Change in five-year par yield over one month (to 2026-11-02, from 2026-10-02) | formula: yield_end - yield_start | inputs: UST:PAR:5Yr@2026-11-02, UST:PAR:5Yr@2026-10-02 | sources: us_treasury
- [T192] `T:rates:obs:10Yr:2026-11-02`: US Treasury par yield, ten-year tenor (2026-11-02) | inputs: UST:PAR:10Yr@2026-11-02 | sources: us_treasury
- [T193] `T:rates:chg:10Yr:1w`: Change in ten-year par yield over one week (to 2026-11-02, from 2026-10-26) | formula: yield_end - yield_start | inputs: UST:PAR:10Yr@2026-11-02, UST:PAR:10Yr@2026-10-26 | sources: us_treasury
- [T194] `T:rates:chg:10Yr:1m`: Change in ten-year par yield over one month (to 2026-11-02, from 2026-10-02) | formula: yield_end - yield_start | inputs: UST:PAR:10Yr@2026-11-02, UST:PAR:10Yr@2026-10-02 | sources: us_treasury
- [T195] `T:rates:obs:30Yr:2026-11-02`: US Treasury par yield, thirty-year tenor (2026-11-02) | inputs: UST:PAR:30Yr@2026-11-02 | sources: us_treasury
- [T196] `T:rates:chg:30Yr:1w`: Change in thirty-year par yield over one week (to 2026-11-02, from 2026-10-26) | formula: yield_end - yield_start | inputs: UST:PAR:30Yr@2026-11-02, UST:PAR:30Yr@2026-10-26 | sources: us_treasury
- [T197] `T:rates:chg:30Yr:1m`: Change in thirty-year par yield over one month (to 2026-11-02, from 2026-10-02) | formula: yield_end - yield_start | inputs: UST:PAR:30Yr@2026-11-02, UST:PAR:30Yr@2026-10-02 | sources: us_treasury
- [T198] `T:rates:spread:10y2y:2026-11-02`: Curve spread, ten-year minus two-year (2026-11-02) | formula: 10 Yr - 2 Yr | inputs: UST:PAR:10Yr@2026-11-02, UST:PAR:2Yr@2026-11-02 | sources: us_treasury
- [T199] `T:rates:spread:10y3m:2026-11-02`: Curve spread, ten-year minus three-month (2026-11-02) | formula: 10 Yr - 3 Mo | inputs: UST:PAR:10Yr@2026-11-02, UST:PAR:3Mo@2026-11-02 | sources: us_treasury
- [T200] `T:rates:fed_h15:RIFLGFCM01:2026-10-30`: Fed H15 RIFLGFCM01 | inputs:  | sources: fed_ddp
- [T201] `T:rates:fed_h15:RIFLGFCM03:2026-10-30`: Fed H15 RIFLGFCM03 | inputs:  | sources: fed_ddp
- [T202] `T:rates:fed_h15:RIFLGFCM06:2026-10-30`: Fed H15 RIFLGFCM06 | inputs:  | sources: fed_ddp
- [T203] `T:rates:fed_h15:RIFLGFCY01:2026-10-30`: Fed H15 RIFLGFCY01 | inputs:  | sources: fed_ddp
- [T204] `T:rates:fed_h15:RIFLGFCY02:2026-10-30`: Fed H15 RIFLGFCY02 | inputs:  | sources: fed_ddp
- [T205] `T:rates:fed_h15:RIFLGFCY03:2026-10-30`: Fed H15 RIFLGFCY03 | inputs:  | sources: fed_ddp
- [T206] `T:rates:fed_h15:RIFLGFCY05:2026-10-30`: Fed H15 RIFLGFCY05 | inputs:  | sources: fed_ddp
- [T207] `T:rates:fed_h15:RIFLGFCY07:2026-10-30`: Fed H15 RIFLGFCY07 | inputs:  | sources: fed_ddp
- [T208] `T:rates:fed_h15:RIFLGFCY10:2026-10-30`: Fed H15 RIFLGFCY10 | inputs:  | sources: fed_ddp
- [T209] `T:rates:fed_h15:RIFLGFCY20:2026-10-30`: Fed H15 RIFLGFCY20 | inputs:  | sources: fed_ddp
- [T210] `T:rates:fed_h15:RIFLGFCY30:2026-10-30`: Fed H15 RIFLGFCY30 | inputs:  | sources: fed_ddp
- [T211] `T:rates:fed_h15:RIFSPFF:2026-10-30`: Fed H15 RIFSPFF | inputs:  | sources: fed_ddp
- [T212] `T:rates:fed_h15:series:RIFLGFCM01`: Fed H15 RIFLGFCM01 series | inputs:  | sources: fed_ddp
- [T213] `T:rates:fed_h15:series:RIFLGFCM03`: Fed H15 RIFLGFCM03 series | inputs:  | sources: fed_ddp
- [T214] `T:rates:fed_h15:series:RIFLGFCM06`: Fed H15 RIFLGFCM06 series | inputs:  | sources: fed_ddp
- [T215] `T:rates:fed_h15:series:RIFLGFCY01`: Fed H15 RIFLGFCY01 series | inputs:  | sources: fed_ddp
- [T216] `T:rates:fed_h15:series:RIFLGFCY02`: Fed H15 RIFLGFCY02 series | inputs:  | sources: fed_ddp
- [T217] `T:rates:fed_h15:series:RIFLGFCY03`: Fed H15 RIFLGFCY03 series | inputs:  | sources: fed_ddp
- [T218] `T:rates:fed_h15:series:RIFLGFCY05`: Fed H15 RIFLGFCY05 series | inputs:  | sources: fed_ddp
- [T219] `T:rates:fed_h15:series:RIFLGFCY07`: Fed H15 RIFLGFCY07 series | inputs:  | sources: fed_ddp
- [T220] `T:rates:fed_h15:series:RIFLGFCY10`: Fed H15 RIFLGFCY10 series | inputs:  | sources: fed_ddp
- [T221] `T:rates:fed_h15:series:RIFLGFCY20`: Fed H15 RIFLGFCY20 series | inputs:  | sources: fed_ddp
- [T222] `T:rates:fed_h15:series:RIFLGFCY30`: Fed H15 RIFLGFCY30 series | inputs:  | sources: fed_ddp
- [T223] `T:rates:fed_h15:series:RIFSPFF`: Fed H15 RIFSPFF series | inputs:  | sources: fed_ddp
- [T224] `T:odds:polymarket:ecb:2026-12:cut25`: ECB Interest Rates: December 2026 25 bps decrease (Polymarket) | inputs:  | sources: polymarket
- [T225] `T:odds:polymarket:ecb:2026-12:cut50p`: ECB Interest Rates: December 2026 50+ bps decrease (Polymarket) | inputs:  | sources: polymarket
- [T226] `T:odds:polymarket:ecb:2026-12:expected_change_bp`: ECB Interest Rates: December 2026 expected_change_bp (Polymarket, derived) | inputs: T:odds:polymarket:ecb:2026-12:cut50p, T:odds:polymarket:ecb:2026-12:cut25, T:odds:polymarket:ecb:2026-12:hold, T:odds:polymarket:ecb:2026-12:hike25, T:odds:polymarket:ecb:2026-12:hike50p | sources: polymarket
- [T227] `T:odds:polymarket:ecb:2026-12:hike25`: ECB Interest Rates: December 2026 25 bps increase (Polymarket) | inputs:  | sources: polymarket
- [T228] `T:odds:polymarket:ecb:2026-12:hike50p`: ECB Interest Rates: December 2026 50+ bps increase (Polymarket) | inputs:  | sources: polymarket
- [T229] `T:odds:polymarket:ecb:2026-12:hold`: ECB Interest Rates: December 2026 No change (Polymarket) | inputs:  | sources: polymarket
- [T230] `T:odds:polymarket:ecb:2026-12:sum_of_mids`: ECB Interest Rates: December 2026 sum_of_mids (Polymarket, derived) | inputs: T:odds:polymarket:ecb:2026-12:cut50p, T:odds:polymarket:ecb:2026-12:cut25, T:odds:polymarket:ecb:2026-12:hold, T:odds:polymarket:ecb:2026-12:hike25, T:odds:polymarket:ecb:2026-12:hike50p, T:odds:polymarket:ecb:2026-12:expected_change_bp | sources: polymarket
- [T231] `T:odds:polymarket:ecb:2027-02:cut25`: ECB Interest Rates: February 2027 25 bps decrease (Polymarket) | inputs:  | sources: polymarket
- [T232] `T:odds:polymarket:ecb:2027-02:cut50p`: ECB Interest Rates: February 2027 50+ bps decrease (Polymarket) | inputs:  | sources: polymarket
- [T233] `T:odds:polymarket:ecb:2027-02:expected_change_bp`: ECB Interest Rates: February 2027 expected_change_bp (Polymarket, derived) | inputs: T:odds:polymarket:ecb:2027-02:cut50p, T:odds:polymarket:ecb:2027-02:cut25, T:odds:polymarket:ecb:2027-02:hold, T:odds:polymarket:ecb:2027-02:hike25, T:odds:polymarket:ecb:2027-02:hike50p | sources: polymarket
- [T234] `T:odds:polymarket:ecb:2027-02:hike25`: ECB Interest Rates: February 2027 25 bps increase (Polymarket) | inputs:  | sources: polymarket
- [T235] `T:odds:polymarket:ecb:2027-02:hike50p`: ECB Interest Rates: February 2027 50+ bps increase (Polymarket) | inputs:  | sources: polymarket
- [T236] `T:odds:polymarket:ecb:2027-02:hold`: ECB Interest Rates: February 2027 No Change (Polymarket) | inputs:  | sources: polymarket
- [T237] `T:odds:polymarket:ecb:2027-02:sum_of_mids`: ECB Interest Rates: February 2027 sum_of_mids (Polymarket, derived) | inputs: T:odds:polymarket:ecb:2027-02:cut50p, T:odds:polymarket:ecb:2027-02:cut25, T:odds:polymarket:ecb:2027-02:hold, T:odds:polymarket:ecb:2027-02:hike25, T:odds:polymarket:ecb:2027-02:hike50p, T:odds:polymarket:ecb:2027-02:expected_change_bp | sources: polymarket
- [T238] `T:odds:polymarket:ecb:2027-03:cut25`: ECB Interest Rates: March 2027 25 bps decrease (Polymarket) | inputs:  | sources: polymarket
- [T239] `T:odds:polymarket:ecb:2027-03:cut50p`: ECB Interest Rates: March 2027 50+ bps decrease (Polymarket) | inputs:  | sources: polymarket
- [T240] `T:odds:polymarket:ecb:2027-03:expected_change_bp`: ECB Interest Rates: March 2027 expected_change_bp (Polymarket, derived) | inputs: T:odds:polymarket:ecb:2027-03:cut50p, T:odds:polymarket:ecb:2027-03:cut25, T:odds:polymarket:ecb:2027-03:hold, T:odds:polymarket:ecb:2027-03:hike25, T:odds:polymarket:ecb:2027-03:hike50p | sources: polymarket
- [T241] `T:odds:polymarket:ecb:2027-03:hike25`: ECB Interest Rates: March 2027 25 bps increase (Polymarket) | inputs:  | sources: polymarket
- [T242] `T:odds:polymarket:ecb:2027-03:hike50p`: ECB Interest Rates: March 2027 50+ bps increase (Polymarket) | inputs:  | sources: polymarket
- [T243] `T:odds:polymarket:ecb:2027-03:hold`: ECB Interest Rates: March 2027 No Change (Polymarket) | inputs:  | sources: polymarket
- [T244] `T:odds:polymarket:ecb:2027-03:sum_of_mids`: ECB Interest Rates: March 2027 sum_of_mids (Polymarket, derived) | inputs: T:odds:polymarket:ecb:2027-03:cut50p, T:odds:polymarket:ecb:2027-03:cut25, T:odds:polymarket:ecb:2027-03:hold, T:odds:polymarket:ecb:2027-03:hike25, T:odds:polymarket:ecb:2027-03:hike50p, T:odds:polymarket:ecb:2027-03:expected_change_bp | sources: polymarket
- [T245] `T:odds:polymarket:fed:2026-12:cut25`: Fed Decision in December? 25 bps decrease (Polymarket) | inputs:  | sources: polymarket
- [T246] `T:odds:polymarket:fed:2026-12:cut50p`: Fed Decision in December? 50+ bps decrease (Polymarket) | inputs:  | sources: polymarket
- [T247] `T:odds:polymarket:fed:2026-12:expected_change_bp`: Fed Decision in December? expected_change_bp (Polymarket, derived) | inputs: T:odds:polymarket:fed:2026-12:cut50p, T:odds:polymarket:fed:2026-12:cut25, T:odds:polymarket:fed:2026-12:hold, T:odds:polymarket:fed:2026-12:hike25, T:odds:polymarket:fed:2026-12:hike50p | sources: polymarket
- [T248] `T:odds:polymarket:fed:2026-12:hike25`: Fed Decision in December? 25 bps increase (Polymarket) | inputs:  | sources: polymarket
- [T249] `T:odds:polymarket:fed:2026-12:hike50p`: Fed Decision in December? 50+ bps increase (Polymarket) | inputs:  | sources: polymarket
- [T250] `T:odds:polymarket:fed:2026-12:hold`: Fed Decision in December? No change (Polymarket) | inputs:  | sources: polymarket
- [T251] `T:odds:polymarket:fed:2026-12:sum_of_mids`: Fed Decision in December? sum_of_mids (Polymarket, derived) | inputs: T:odds:polymarket:fed:2026-12:cut50p, T:odds:polymarket:fed:2026-12:cut25, T:odds:polymarket:fed:2026-12:hold, T:odds:polymarket:fed:2026-12:hike25, T:odds:polymarket:fed:2026-12:hike50p, T:odds:polymarket:fed:2026-12:expected_change_bp | sources: polymarket
- [T252] `T:odds:polymarket:fed:2027-01:cut25`: Fed Decision in January? 25 bps decrease (Polymarket) | inputs:  | sources: polymarket
- [T253] `T:odds:polymarket:fed:2027-01:cut50p`: Fed Decision in January? 50+ bps decrease (Polymarket) | inputs:  | sources: polymarket
- [T254] `T:odds:polymarket:fed:2027-01:expected_change_bp`: Fed Decision in January? expected_change_bp (Polymarket, derived) | inputs: T:odds:polymarket:fed:2027-01:cut50p, T:odds:polymarket:fed:2027-01:cut25, T:odds:polymarket:fed:2027-01:hold, T:odds:polymarket:fed:2027-01:hike25, T:odds:polymarket:fed:2027-01:hike50p | sources: polymarket
- [T255] `T:odds:polymarket:fed:2027-01:hike25`: Fed Decision in January? 25 bps increase (Polymarket) | inputs:  | sources: polymarket
- [T256] `T:odds:polymarket:fed:2027-01:hike50p`: Fed Decision in January? 50+ bps increase (Polymarket) | inputs:  | sources: polymarket
- [T257] `T:odds:polymarket:fed:2027-01:hold`: Fed Decision in January? No change (Polymarket) | inputs:  | sources: polymarket
- [T258] `T:odds:polymarket:fed:2027-01:sum_of_mids`: Fed Decision in January? sum_of_mids (Polymarket, derived) | inputs: T:odds:polymarket:fed:2027-01:cut50p, T:odds:polymarket:fed:2027-01:cut25, T:odds:polymarket:fed:2027-01:hold, T:odds:polymarket:fed:2027-01:hike25, T:odds:polymarket:fed:2027-01:hike50p, T:odds:polymarket:fed:2027-01:expected_change_bp | sources: polymarket
- [T259] `T:odds:polymarket:fed:2027-03:cut25`: Fed Decision in March? 25 bps decrease (Polymarket) | inputs:  | sources: polymarket
- [T260] `T:odds:polymarket:fed:2027-03:cut50p`: Fed Decision in March? 50+ bps decrease (Polymarket) | inputs:  | sources: polymarket
- [T261] `T:odds:polymarket:fed:2027-03:expected_change_bp`: Fed Decision in March? expected_change_bp (Polymarket, derived) | inputs: T:odds:polymarket:fed:2027-03:cut50p, T:odds:polymarket:fed:2027-03:cut25, T:odds:polymarket:fed:2027-03:hold, T:odds:polymarket:fed:2027-03:hike25, T:odds:polymarket:fed:2027-03:hike50p | sources: polymarket
- [T262] `T:odds:polymarket:fed:2027-03:hike25`: Fed Decision in March? 25 bps increase (Polymarket) | inputs:  | sources: polymarket
- [T263] `T:odds:polymarket:fed:2027-03:hike50p`: Fed Decision in March? 50+ bps increase (Polymarket) | inputs:  | sources: polymarket
- [T264] `T:odds:polymarket:fed:2027-03:hold`: Fed Decision in March? No change (Polymarket) | inputs:  | sources: polymarket
- [T265] `T:odds:polymarket:fed:2027-03:sum_of_mids`: Fed Decision in March? sum_of_mids (Polymarket, derived) | inputs: T:odds:polymarket:fed:2027-03:cut50p, T:odds:polymarket:fed:2027-03:cut25, T:odds:polymarket:fed:2027-03:hold, T:odds:polymarket:fed:2027-03:hike25, T:odds:polymarket:fed:2027-03:hike50p, T:odds:polymarket:fed:2027-03:expected_change_bp | sources: polymarket
- [T266] `T:odds:polymarket:fed:2027-04:cut25`: Fed Decision in April? 25 bps decrease (Polymarket) | inputs:  | sources: polymarket
- [T267] `T:odds:polymarket:fed:2027-04:cut50p`: Fed Decision in April? 50+ bps decrease (Polymarket) | inputs:  | sources: polymarket
- [T268] `T:odds:polymarket:fed:2027-04:expected_change_bp`: Fed Decision in April? expected_change_bp (Polymarket, derived) | inputs: T:odds:polymarket:fed:2027-04:cut50p, T:odds:polymarket:fed:2027-04:cut25, T:odds:polymarket:fed:2027-04:hold, T:odds:polymarket:fed:2027-04:hike25, T:odds:polymarket:fed:2027-04:hike50p | sources: polymarket
- [T269] `T:odds:polymarket:fed:2027-04:hike25`: Fed Decision in April? 25 bps increase (Polymarket) | inputs:  | sources: polymarket
- [T270] `T:odds:polymarket:fed:2027-04:hike50p`: Fed Decision in April? 50+ bps increase (Polymarket) | inputs:  | sources: polymarket
- [T271] `T:odds:polymarket:fed:2027-04:hold`: Fed Decision in April? No change (Polymarket) | inputs:  | sources: polymarket
- [T272] `T:odds:polymarket:fed:2027-04:sum_of_mids`: Fed Decision in April? sum_of_mids (Polymarket, derived) | inputs: T:odds:polymarket:fed:2027-04:cut50p, T:odds:polymarket:fed:2027-04:cut25, T:odds:polymarket:fed:2027-04:hold, T:odds:polymarket:fed:2027-04:hike25, T:odds:polymarket:fed:2027-04:hike50p, T:odds:polymarket:fed:2027-04:expected_change_bp | sources: polymarket
- [T273] `T:positioning:cftc_tff:es:am_net:2026-10-27`: E-mini S&P 500 (CME) asset managers net (contracts) | inputs:  | sources: cftc_cot
- [T274] `T:positioning:cftc_tff:es:am_net_chg1w:2026-10-27`: E-mini S&P 500 (CME) asset managers net 1w change | inputs:  | sources: cftc_cot
- [T275] `T:positioning:cftc_tff:es:am_net_pct_oi:2026-10-27`: E-mini S&P 500 (CME) asset managers net % of OI | inputs:  | sources: cftc_cot
- [T276] `T:positioning:cftc_tff:es:am_net_z52w:2026-10-27`: E-mini S&P 500 (CME) asset managers net z vs trailing 52 reports | inputs:  | sources: cftc_cot
- [T277] `T:positioning:cftc_tff:es:dealer_net:2026-10-27`: E-mini S&P 500 (CME) dealers net (contracts) | inputs:  | sources: cftc_cot
- [T278] `T:positioning:cftc_tff:es:dealer_net_chg1w:2026-10-27`: E-mini S&P 500 (CME) dealers net 1w change | inputs:  | sources: cftc_cot
- [T279] `T:positioning:cftc_tff:es:dealer_net_pct_oi:2026-10-27`: E-mini S&P 500 (CME) dealers net % of OI | inputs:  | sources: cftc_cot
- [T280] `T:positioning:cftc_tff:es:dealer_net_z52w:2026-10-27`: E-mini S&P 500 (CME) dealers net z vs trailing 52 reports | inputs:  | sources: cftc_cot
- [T281] `T:positioning:cftc_tff:es:lev_net:2026-10-27`: E-mini S&P 500 (CME) leveraged funds net (contracts) | inputs:  | sources: cftc_cot
- [T282] `T:positioning:cftc_tff:es:lev_net_chg1w:2026-10-27`: E-mini S&P 500 (CME) leveraged funds net 1w change | inputs:  | sources: cftc_cot
- [T283] `T:positioning:cftc_tff:es:lev_net_pct_oi:2026-10-27`: E-mini S&P 500 (CME) leveraged funds net % of OI | inputs:  | sources: cftc_cot
- [T284] `T:positioning:cftc_tff:es:lev_net_z52w:2026-10-27`: E-mini S&P 500 (CME) leveraged funds net z vs trailing 52 reports | inputs:  | sources: cftc_cot
- [T285] `T:positioning:cftc_tff:euro_fx:am_net:2026-10-27`: Euro FX (CME) asset managers net (contracts) | inputs:  | sources: cftc_cot
- [T286] `T:positioning:cftc_tff:euro_fx:am_net_chg1w:2026-10-27`: Euro FX (CME) asset managers net 1w change | inputs:  | sources: cftc_cot
- [T287] `T:positioning:cftc_tff:euro_fx:am_net_pct_oi:2026-10-27`: Euro FX (CME) asset managers net % of OI | inputs:  | sources: cftc_cot
- [T288] `T:positioning:cftc_tff:euro_fx:am_net_z52w:2026-10-27`: Euro FX (CME) asset managers net z vs trailing 52 reports | inputs:  | sources: cftc_cot
- [T289] `T:positioning:cftc_tff:euro_fx:dealer_net:2026-10-27`: Euro FX (CME) dealers net (contracts) | inputs:  | sources: cftc_cot
- [T290] `T:positioning:cftc_tff:euro_fx:dealer_net_chg1w:2026-10-27`: Euro FX (CME) dealers net 1w change | inputs:  | sources: cftc_cot
- [T291] `T:positioning:cftc_tff:euro_fx:dealer_net_pct_oi:2026-10-27`: Euro FX (CME) dealers net % of OI | inputs:  | sources: cftc_cot
- [T292] `T:positioning:cftc_tff:euro_fx:dealer_net_z52w:2026-10-27`: Euro FX (CME) dealers net z vs trailing 52 reports | inputs:  | sources: cftc_cot
- [T293] `T:positioning:cftc_tff:euro_fx:lev_net:2026-10-27`: Euro FX (CME) leveraged funds net (contracts) | inputs:  | sources: cftc_cot
- [T294] `T:positioning:cftc_tff:euro_fx:lev_net_chg1w:2026-10-27`: Euro FX (CME) leveraged funds net 1w change | inputs:  | sources: cftc_cot
- [T295] `T:positioning:cftc_tff:euro_fx:lev_net_pct_oi:2026-10-27`: Euro FX (CME) leveraged funds net % of OI | inputs:  | sources: cftc_cot
- [T296] `T:positioning:cftc_tff:euro_fx:lev_net_z52w:2026-10-27`: Euro FX (CME) leveraged funds net z vs trailing 52 reports | inputs:  | sources: cftc_cot
- [T297] `T:positioning:cftc_tff:fed_funds:am_net:2026-10-27`: 30-day Fed funds (CBOT) asset managers net (contracts) | inputs:  | sources: cftc_cot
- [T298] `T:positioning:cftc_tff:fed_funds:am_net_chg1w:2026-10-27`: 30-day Fed funds (CBOT) asset managers net 1w change | inputs:  | sources: cftc_cot
- [T299] `T:positioning:cftc_tff:fed_funds:am_net_pct_oi:2026-10-27`: 30-day Fed funds (CBOT) asset managers net % of OI | inputs:  | sources: cftc_cot
- [T300] `T:positioning:cftc_tff:fed_funds:am_net_z52w:2026-10-27`: 30-day Fed funds (CBOT) asset managers net z vs trailing 52 reports | inputs:  | sources: cftc_cot
- [T301] `T:positioning:cftc_tff:fed_funds:dealer_net:2026-10-27`: 30-day Fed funds (CBOT) dealers net (contracts) | inputs:  | sources: cftc_cot
- [T302] `T:positioning:cftc_tff:fed_funds:dealer_net_chg1w:2026-10-27`: 30-day Fed funds (CBOT) dealers net 1w change | inputs:  | sources: cftc_cot
- [T303] `T:positioning:cftc_tff:fed_funds:dealer_net_pct_oi:2026-10-27`: 30-day Fed funds (CBOT) dealers net % of OI | inputs:  | sources: cftc_cot
- [T304] `T:positioning:cftc_tff:fed_funds:dealer_net_z52w:2026-10-27`: 30-day Fed funds (CBOT) dealers net z vs trailing 52 reports | inputs:  | sources: cftc_cot
- [T305] `T:positioning:cftc_tff:fed_funds:lev_net:2026-10-27`: 30-day Fed funds (CBOT) leveraged funds net (contracts) | inputs:  | sources: cftc_cot
- [T306] `T:positioning:cftc_tff:fed_funds:lev_net_chg1w:2026-10-27`: 30-day Fed funds (CBOT) leveraged funds net 1w change | inputs:  | sources: cftc_cot
- [T307] `T:positioning:cftc_tff:fed_funds:lev_net_pct_oi:2026-10-27`: 30-day Fed funds (CBOT) leveraged funds net % of OI | inputs:  | sources: cftc_cot
- [T308] `T:positioning:cftc_tff:fed_funds:lev_net_z52w:2026-10-27`: 30-day Fed funds (CBOT) leveraged funds net z vs trailing 52 reports | inputs:  | sources: cftc_cot
- [T309] `T:positioning:cftc_tff:nq:am_net:2026-10-27`: Nasdaq mini (CME) asset managers net (contracts) | inputs:  | sources: cftc_cot
- [T310] `T:positioning:cftc_tff:nq:am_net_chg1w:2026-10-27`: Nasdaq mini (CME) asset managers net 1w change | inputs:  | sources: cftc_cot
- [T311] `T:positioning:cftc_tff:nq:am_net_pct_oi:2026-10-27`: Nasdaq mini (CME) asset managers net % of OI | inputs:  | sources: cftc_cot
- [T312] `T:positioning:cftc_tff:nq:am_net_z52w:2026-10-27`: Nasdaq mini (CME) asset managers net z vs trailing 52 reports | inputs:  | sources: cftc_cot
- [T313] `T:positioning:cftc_tff:nq:dealer_net:2026-10-27`: Nasdaq mini (CME) dealers net (contracts) | inputs:  | sources: cftc_cot
- [T314] `T:positioning:cftc_tff:nq:dealer_net_chg1w:2026-10-27`: Nasdaq mini (CME) dealers net 1w change | inputs:  | sources: cftc_cot
- [T315] `T:positioning:cftc_tff:nq:dealer_net_pct_oi:2026-10-27`: Nasdaq mini (CME) dealers net % of OI | inputs:  | sources: cftc_cot
- [T316] `T:positioning:cftc_tff:nq:dealer_net_z52w:2026-10-27`: Nasdaq mini (CME) dealers net z vs trailing 52 reports | inputs:  | sources: cftc_cot
- [T317] `T:positioning:cftc_tff:nq:lev_net:2026-10-27`: Nasdaq mini (CME) leveraged funds net (contracts) | inputs:  | sources: cftc_cot
- [T318] `T:positioning:cftc_tff:nq:lev_net_chg1w:2026-10-27`: Nasdaq mini (CME) leveraged funds net 1w change | inputs:  | sources: cftc_cot
- [T319] `T:positioning:cftc_tff:nq:lev_net_pct_oi:2026-10-27`: Nasdaq mini (CME) leveraged funds net % of OI | inputs:  | sources: cftc_cot
- [T320] `T:positioning:cftc_tff:nq:lev_net_z52w:2026-10-27`: Nasdaq mini (CME) leveraged funds net z vs trailing 52 reports | inputs:  | sources: cftc_cot
- [T321] `T:positioning:cftc_tff:sofr_3m:am_net:2026-10-27`: SOFR-3M (CME) asset managers net (contracts) | inputs:  | sources: cftc_cot
- [T322] `T:positioning:cftc_tff:sofr_3m:am_net_chg1w:2026-10-27`: SOFR-3M (CME) asset managers net 1w change | inputs:  | sources: cftc_cot
- [T323] `T:positioning:cftc_tff:sofr_3m:am_net_pct_oi:2026-10-27`: SOFR-3M (CME) asset managers net % of OI | inputs:  | sources: cftc_cot
- [T324] `T:positioning:cftc_tff:sofr_3m:am_net_z52w:2026-10-27`: SOFR-3M (CME) asset managers net z vs trailing 52 reports | inputs:  | sources: cftc_cot
- [T325] `T:positioning:cftc_tff:sofr_3m:dealer_net:2026-10-27`: SOFR-3M (CME) dealers net (contracts) | inputs:  | sources: cftc_cot
- [T326] `T:positioning:cftc_tff:sofr_3m:dealer_net_chg1w:2026-10-27`: SOFR-3M (CME) dealers net 1w change | inputs:  | sources: cftc_cot
- [T327] `T:positioning:cftc_tff:sofr_3m:dealer_net_pct_oi:2026-10-27`: SOFR-3M (CME) dealers net % of OI | inputs:  | sources: cftc_cot
- [T328] `T:positioning:cftc_tff:sofr_3m:dealer_net_z52w:2026-10-27`: SOFR-3M (CME) dealers net z vs trailing 52 reports | inputs:  | sources: cftc_cot
- [T329] `T:positioning:cftc_tff:sofr_3m:lev_net:2026-10-27`: SOFR-3M (CME) leveraged funds net (contracts) | inputs:  | sources: cftc_cot
- [T330] `T:positioning:cftc_tff:sofr_3m:lev_net_chg1w:2026-10-27`: SOFR-3M (CME) leveraged funds net 1w change | inputs:  | sources: cftc_cot
- [T331] `T:positioning:cftc_tff:sofr_3m:lev_net_pct_oi:2026-10-27`: SOFR-3M (CME) leveraged funds net % of OI | inputs:  | sources: cftc_cot
- [T332] `T:positioning:cftc_tff:sofr_3m:lev_net_z52w:2026-10-27`: SOFR-3M (CME) leveraged funds net z vs trailing 52 reports | inputs:  | sources: cftc_cot
- [T333] `T:positioning:cftc_tff:usd_index:am_net:2026-10-27`: USD index (ICE US) asset managers net (contracts) | inputs:  | sources: cftc_cot
- [T334] `T:positioning:cftc_tff:usd_index:am_net_chg1w:2026-10-27`: USD index (ICE US) asset managers net 1w change | inputs:  | sources: cftc_cot
- [T335] `T:positioning:cftc_tff:usd_index:am_net_pct_oi:2026-10-27`: USD index (ICE US) asset managers net % of OI | inputs:  | sources: cftc_cot
- [T336] `T:positioning:cftc_tff:usd_index:am_net_z52w:2026-10-27`: USD index (ICE US) asset managers net z vs trailing 52 reports | inputs:  | sources: cftc_cot
- [T337] `T:positioning:cftc_tff:usd_index:dealer_net:2026-10-27`: USD index (ICE US) dealers net (contracts) | inputs:  | sources: cftc_cot
- [T338] `T:positioning:cftc_tff:usd_index:dealer_net_chg1w:2026-10-27`: USD index (ICE US) dealers net 1w change | inputs:  | sources: cftc_cot
- [T339] `T:positioning:cftc_tff:usd_index:dealer_net_pct_oi:2026-10-27`: USD index (ICE US) dealers net % of OI | inputs:  | sources: cftc_cot
- [T340] `T:positioning:cftc_tff:usd_index:dealer_net_z52w:2026-10-27`: USD index (ICE US) dealers net z vs trailing 52 reports | inputs:  | sources: cftc_cot
- [T341] `T:positioning:cftc_tff:usd_index:lev_net:2026-10-27`: USD index (ICE US) leveraged funds net (contracts) | inputs:  | sources: cftc_cot
- [T342] `T:positioning:cftc_tff:usd_index:lev_net_chg1w:2026-10-27`: USD index (ICE US) leveraged funds net 1w change | inputs:  | sources: cftc_cot
- [T343] `T:positioning:cftc_tff:usd_index:lev_net_pct_oi:2026-10-27`: USD index (ICE US) leveraged funds net % of OI | inputs:  | sources: cftc_cot
- [T344] `T:positioning:cftc_tff:usd_index:lev_net_z52w:2026-10-27`: USD index (ICE US) leveraged funds net z vs trailing 52 reports | inputs:  | sources: cftc_cot
- [T345] `T:positioning:cftc_tff:ust_10y:am_net:2026-10-27`: UST 10y note (CBOT) asset managers net (contracts) | inputs:  | sources: cftc_cot
- [T346] `T:positioning:cftc_tff:ust_10y:am_net_chg1w:2026-10-27`: UST 10y note (CBOT) asset managers net 1w change | inputs:  | sources: cftc_cot
- [T347] `T:positioning:cftc_tff:ust_10y:am_net_pct_oi:2026-10-27`: UST 10y note (CBOT) asset managers net % of OI | inputs:  | sources: cftc_cot
- [T348] `T:positioning:cftc_tff:ust_10y:am_net_z52w:2026-10-27`: UST 10y note (CBOT) asset managers net z vs trailing 52 reports | inputs:  | sources: cftc_cot
- [T349] `T:positioning:cftc_tff:ust_10y:dealer_net:2026-10-27`: UST 10y note (CBOT) dealers net (contracts) | inputs:  | sources: cftc_cot
- [T350] `T:positioning:cftc_tff:ust_10y:dealer_net_chg1w:2026-10-27`: UST 10y note (CBOT) dealers net 1w change | inputs:  | sources: cftc_cot
- [T351] `T:positioning:cftc_tff:ust_10y:dealer_net_pct_oi:2026-10-27`: UST 10y note (CBOT) dealers net % of OI | inputs:  | sources: cftc_cot
- [T352] `T:positioning:cftc_tff:ust_10y:dealer_net_z52w:2026-10-27`: UST 10y note (CBOT) dealers net z vs trailing 52 reports | inputs:  | sources: cftc_cot
- [T353] `T:positioning:cftc_tff:ust_10y:lev_net:2026-10-27`: UST 10y note (CBOT) leveraged funds net (contracts) | inputs:  | sources: cftc_cot
- [T354] `T:positioning:cftc_tff:ust_10y:lev_net_chg1w:2026-10-27`: UST 10y note (CBOT) leveraged funds net 1w change | inputs:  | sources: cftc_cot
- [T355] `T:positioning:cftc_tff:ust_10y:lev_net_pct_oi:2026-10-27`: UST 10y note (CBOT) leveraged funds net % of OI | inputs:  | sources: cftc_cot
- [T356] `T:positioning:cftc_tff:ust_10y:lev_net_z52w:2026-10-27`: UST 10y note (CBOT) leveraged funds net z vs trailing 52 reports | inputs:  | sources: cftc_cot
- [T357] `T:positioning:cftc_tff:ust_2y:am_net:2026-10-27`: UST 2y note (CBOT) asset managers net (contracts) | inputs:  | sources: cftc_cot
- [T358] `T:positioning:cftc_tff:ust_2y:am_net_chg1w:2026-10-27`: UST 2y note (CBOT) asset managers net 1w change | inputs:  | sources: cftc_cot
- [T359] `T:positioning:cftc_tff:ust_2y:am_net_pct_oi:2026-10-27`: UST 2y note (CBOT) asset managers net % of OI | inputs:  | sources: cftc_cot
- [T360] `T:positioning:cftc_tff:ust_2y:am_net_z52w:2026-10-27`: UST 2y note (CBOT) asset managers net z vs trailing 52 reports | inputs:  | sources: cftc_cot
- [T361] `T:positioning:cftc_tff:ust_2y:dealer_net:2026-10-27`: UST 2y note (CBOT) dealers net (contracts) | inputs:  | sources: cftc_cot
- [T362] `T:positioning:cftc_tff:ust_2y:dealer_net_chg1w:2026-10-27`: UST 2y note (CBOT) dealers net 1w change | inputs:  | sources: cftc_cot
- [T363] `T:positioning:cftc_tff:ust_2y:dealer_net_pct_oi:2026-10-27`: UST 2y note (CBOT) dealers net % of OI | inputs:  | sources: cftc_cot
- [T364] `T:positioning:cftc_tff:ust_2y:dealer_net_z52w:2026-10-27`: UST 2y note (CBOT) dealers net z vs trailing 52 reports | inputs:  | sources: cftc_cot
- [T365] `T:positioning:cftc_tff:ust_2y:lev_net:2026-10-27`: UST 2y note (CBOT) leveraged funds net (contracts) | inputs:  | sources: cftc_cot
- [T366] `T:positioning:cftc_tff:ust_2y:lev_net_chg1w:2026-10-27`: UST 2y note (CBOT) leveraged funds net 1w change | inputs:  | sources: cftc_cot
- [T367] `T:positioning:cftc_tff:ust_2y:lev_net_pct_oi:2026-10-27`: UST 2y note (CBOT) leveraged funds net % of OI | inputs:  | sources: cftc_cot
- [T368] `T:positioning:cftc_tff:ust_2y:lev_net_z52w:2026-10-27`: UST 2y note (CBOT) leveraged funds net z vs trailing 52 reports | inputs:  | sources: cftc_cot
- [T369] `T:positioning:cftc_tff:ust_5y:am_net:2026-10-27`: UST 5y note (CBOT) asset managers net (contracts) | inputs:  | sources: cftc_cot
- [T370] `T:positioning:cftc_tff:ust_5y:am_net_chg1w:2026-10-27`: UST 5y note (CBOT) asset managers net 1w change | inputs:  | sources: cftc_cot
- [T371] `T:positioning:cftc_tff:ust_5y:am_net_pct_oi:2026-10-27`: UST 5y note (CBOT) asset managers net % of OI | inputs:  | sources: cftc_cot
- [T372] `T:positioning:cftc_tff:ust_5y:am_net_z52w:2026-10-27`: UST 5y note (CBOT) asset managers net z vs trailing 52 reports | inputs:  | sources: cftc_cot
- [T373] `T:positioning:cftc_tff:ust_5y:dealer_net:2026-10-27`: UST 5y note (CBOT) dealers net (contracts) | inputs:  | sources: cftc_cot
- [T374] `T:positioning:cftc_tff:ust_5y:dealer_net_chg1w:2026-10-27`: UST 5y note (CBOT) dealers net 1w change | inputs:  | sources: cftc_cot
- [T375] `T:positioning:cftc_tff:ust_5y:dealer_net_pct_oi:2026-10-27`: UST 5y note (CBOT) dealers net % of OI | inputs:  | sources: cftc_cot
- [T376] `T:positioning:cftc_tff:ust_5y:dealer_net_z52w:2026-10-27`: UST 5y note (CBOT) dealers net z vs trailing 52 reports | inputs:  | sources: cftc_cot
- [T377] `T:positioning:cftc_tff:ust_5y:lev_net:2026-10-27`: UST 5y note (CBOT) leveraged funds net (contracts) | inputs:  | sources: cftc_cot
- [T378] `T:positioning:cftc_tff:ust_5y:lev_net_chg1w:2026-10-27`: UST 5y note (CBOT) leveraged funds net 1w change | inputs:  | sources: cftc_cot
- [T379] `T:positioning:cftc_tff:ust_5y:lev_net_pct_oi:2026-10-27`: UST 5y note (CBOT) leveraged funds net % of OI | inputs:  | sources: cftc_cot
- [T380] `T:positioning:cftc_tff:ust_5y:lev_net_z52w:2026-10-27`: UST 5y note (CBOT) leveraged funds net z vs trailing 52 reports | inputs:  | sources: cftc_cot
- [T381] `T:positioning:cftc_tff:ust_bond:am_net:2026-10-27`: UST bond (CBOT) asset managers net (contracts) | inputs:  | sources: cftc_cot
- [T382] `T:positioning:cftc_tff:ust_bond:am_net_chg1w:2026-10-27`: UST bond (CBOT) asset managers net 1w change | inputs:  | sources: cftc_cot
- [T383] `T:positioning:cftc_tff:ust_bond:am_net_pct_oi:2026-10-27`: UST bond (CBOT) asset managers net % of OI | inputs:  | sources: cftc_cot
- [T384] `T:positioning:cftc_tff:ust_bond:am_net_z52w:2026-10-27`: UST bond (CBOT) asset managers net z vs trailing 52 reports | inputs:  | sources: cftc_cot
- [T385] `T:positioning:cftc_tff:ust_bond:dealer_net:2026-10-27`: UST bond (CBOT) dealers net (contracts) | inputs:  | sources: cftc_cot
- [T386] `T:positioning:cftc_tff:ust_bond:dealer_net_chg1w:2026-10-27`: UST bond (CBOT) dealers net 1w change | inputs:  | sources: cftc_cot
- [T387] `T:positioning:cftc_tff:ust_bond:dealer_net_pct_oi:2026-10-27`: UST bond (CBOT) dealers net % of OI | inputs:  | sources: cftc_cot
- [T388] `T:positioning:cftc_tff:ust_bond:dealer_net_z52w:2026-10-27`: UST bond (CBOT) dealers net z vs trailing 52 reports | inputs:  | sources: cftc_cot
- [T389] `T:positioning:cftc_tff:ust_bond:lev_net:2026-10-27`: UST bond (CBOT) leveraged funds net (contracts) | inputs:  | sources: cftc_cot
- [T390] `T:positioning:cftc_tff:ust_bond:lev_net_chg1w:2026-10-27`: UST bond (CBOT) leveraged funds net 1w change | inputs:  | sources: cftc_cot
- [T391] `T:positioning:cftc_tff:ust_bond:lev_net_pct_oi:2026-10-27`: UST bond (CBOT) leveraged funds net % of OI | inputs:  | sources: cftc_cot
- [T392] `T:positioning:cftc_tff:ust_bond:lev_net_z52w:2026-10-27`: UST bond (CBOT) leveraged funds net z vs trailing 52 reports | inputs:  | sources: cftc_cot
- [T393] `T:positioning:cftc_tff:ust_ultra_bond:am_net:2026-10-27`: Ultra UST bond (CBOT) asset managers net (contracts) | inputs:  | sources: cftc_cot
- [T394] `T:positioning:cftc_tff:ust_ultra_bond:am_net_chg1w:2026-10-27`: Ultra UST bond (CBOT) asset managers net 1w change | inputs:  | sources: cftc_cot
- [T395] `T:positioning:cftc_tff:ust_ultra_bond:am_net_pct_oi:2026-10-27`: Ultra UST bond (CBOT) asset managers net % of OI | inputs:  | sources: cftc_cot
- [T396] `T:positioning:cftc_tff:ust_ultra_bond:am_net_z52w:2026-10-27`: Ultra UST bond (CBOT) asset managers net z vs trailing 52 reports | inputs:  | sources: cftc_cot
- [T397] `T:positioning:cftc_tff:ust_ultra_bond:dealer_net:2026-10-27`: Ultra UST bond (CBOT) dealers net (contracts) | inputs:  | sources: cftc_cot
- [T398] `T:positioning:cftc_tff:ust_ultra_bond:dealer_net_chg1w:2026-10-27`: Ultra UST bond (CBOT) dealers net 1w change | inputs:  | sources: cftc_cot
- [T399] `T:positioning:cftc_tff:ust_ultra_bond:dealer_net_pct_oi:2026-10-27`: Ultra UST bond (CBOT) dealers net % of OI | inputs:  | sources: cftc_cot
- [T400] `T:positioning:cftc_tff:ust_ultra_bond:dealer_net_z52w:2026-10-27`: Ultra UST bond (CBOT) dealers net z vs trailing 52 reports | inputs:  | sources: cftc_cot
- [T401] `T:positioning:cftc_tff:ust_ultra_bond:lev_net:2026-10-27`: Ultra UST bond (CBOT) leveraged funds net (contracts) | inputs:  | sources: cftc_cot
- [T402] `T:positioning:cftc_tff:ust_ultra_bond:lev_net_chg1w:2026-10-27`: Ultra UST bond (CBOT) leveraged funds net 1w change | inputs:  | sources: cftc_cot
- [T403] `T:positioning:cftc_tff:ust_ultra_bond:lev_net_pct_oi:2026-10-27`: Ultra UST bond (CBOT) leveraged funds net % of OI | inputs:  | sources: cftc_cot
- [T404] `T:positioning:cftc_tff:ust_ultra_bond:lev_net_z52w:2026-10-27`: Ultra UST bond (CBOT) leveraged funds net z vs trailing 52 reports | inputs:  | sources: cftc_cot
- [T405] `T:fx:obs:USD:2026-11-02`: ECB euro reference rate, USD per EUR (2026-11-02) | inputs: FX:EURUSD@2026-11-02 | sources: ecb_eurofxref
- [T406] `T:fx:chg:USD:1w`: Relative change of USD per EUR over one week (to 2026-11-02) | formula: rate_end / rate_start - 1 | inputs: FX:EURUSD@2026-11-02, FX:EURUSD@2026-10-26 | sources: ecb_eurofxref
- [T407] `T:fx:chg:USD:1m`: Relative change of USD per EUR over one month (to 2026-11-02) | formula: rate_end / rate_start - 1 | inputs: FX:EURUSD@2026-11-02, FX:EURUSD@2026-10-02 | sources: ecb_eurofxref
- [T408] `T:fx:obs:GBP:2026-11-02`: ECB euro reference rate, GBP per EUR (2026-11-02) | inputs: FX:EURGBP@2026-11-02 | sources: ecb_eurofxref
- [T409] `T:fx:chg:GBP:1w`: Relative change of GBP per EUR over one week (to 2026-11-02) | formula: rate_end / rate_start - 1 | inputs: FX:EURGBP@2026-11-02, FX:EURGBP@2026-10-26 | sources: ecb_eurofxref
- [T410] `T:fx:chg:GBP:1m`: Relative change of GBP per EUR over one month (to 2026-11-02) | formula: rate_end / rate_start - 1 | inputs: FX:EURGBP@2026-11-02, FX:EURGBP@2026-10-02 | sources: ecb_eurofxref
- [T411] `T:fx:obs:JPY:2026-11-02`: ECB euro reference rate, JPY per EUR (2026-11-02) | inputs: FX:EURJPY@2026-11-02 | sources: ecb_eurofxref
- [T412] `T:fx:chg:JPY:1w`: Relative change of JPY per EUR over one week (to 2026-11-02) | formula: rate_end / rate_start - 1 | inputs: FX:EURJPY@2026-11-02, FX:EURJPY@2026-10-26 | sources: ecb_eurofxref
- [T413] `T:fx:chg:JPY:1m`: Relative change of JPY per EUR over one month (to 2026-11-02) | formula: rate_end / rate_start - 1 | inputs: FX:EURJPY@2026-11-02, FX:EURJPY@2026-10-02 | sources: ecb_eurofxref
- [T414] `T:fx:obs:CHF:2026-11-02`: ECB euro reference rate, CHF per EUR (2026-11-02) | inputs: FX:EURCHF@2026-11-02 | sources: ecb_eurofxref
- [T415] `T:fx:chg:CHF:1w`: Relative change of CHF per EUR over one week (to 2026-11-02) | formula: rate_end / rate_start - 1 | inputs: FX:EURCHF@2026-11-02, FX:EURCHF@2026-10-26 | sources: ecb_eurofxref
- [T416] `T:fx:chg:CHF:1m`: Relative change of CHF per EUR over one month (to 2026-11-02) | formula: rate_end / rate_start - 1 | inputs: FX:EURCHF@2026-11-02, FX:EURCHF@2026-10-02 | sources: ecb_eurofxref
- [T417] `T:rank:1467858:position`: GENERAL MOTORS COMPANY: position in the fundamental ranking | inputs: T:rank:1467858:composite | sources: sec_edgar
- [T418] `T:rank:1467858:composite`: GENERAL MOTORS COMPANY: fundamental composite score (mean direction-aware percentile) | inputs: T:screen:1467858:fcf_margin, T:screen:1467858:operating_margin, T:screen:1467858:revenue_cagr_3y, T:screen:1467858:fcf_cagr_3y, T:screen:1467858:fcf_conversion, T:screen:1467858:share_change_yoy, T:screen:1467858:sbc_to_revenue | sources: sec_edgar
- [T419] `T:screen:1467858:fcf_margin`: GENERAL MOTORS COMPANY: free-cash-flow margin, fiscal year ending 2025-12-31 | formula: fcf / revenue | inputs: F:CIK1467858:operating_cash_flow:2025-12-31, F:CIK1467858:capex:2025-12-31, F:CIK1467858:revenue:2025-12-31 | sources: sec_edgar
- [T420] `T:screen:1467858:operating_margin`: GENERAL MOTORS COMPANY: operating margin, fiscal year ending 2025-12-31 | formula: operating_income / revenue | inputs: F:CIK1467858:operating_income:2025-12-31, F:CIK1467858:revenue:2025-12-31 | sources: sec_edgar
- [T421] `T:screen:1467858:revenue_cagr_3y`: GENERAL MOTORS COMPANY: three-year revenue growth rate, fiscal year ending 2025-12-31 | formula: (revenue_end/revenue_start)^(1/3)-1 | inputs: F:CIK1467858:revenue:2022-12-31, F:CIK1467858:revenue:2025-12-31 | sources: sec_edgar
- [T422] `T:rank:1326801:position`: Meta Platforms, Inc.: position in the fundamental ranking | inputs: T:rank:1326801:composite | sources: sec_edgar
- [T423] `T:rank:1326801:composite`: Meta Platforms, Inc.: fundamental composite score (mean direction-aware percentile) | inputs: T:screen:1326801:fcf_margin, T:screen:1326801:operating_margin, T:screen:1326801:roic_approx, T:screen:1326801:revenue_cagr_3y, T:screen:1326801:fcf_cagr_3y, T:screen:1326801:fcf_conversion, T:screen:1326801:sbc_to_revenue | sources: sec_edgar
- [T424] `T:screen:1326801:fcf_margin`: Meta Platforms, Inc.: free-cash-flow margin, fiscal year ending 2025-12-31 | formula: fcf / revenue | inputs: F:CIK1326801:operating_cash_flow:2025-12-31, F:CIK1326801:capex:2025-12-31, F:CIK1326801:revenue:2025-12-31 | sources: sec_edgar
- [T425] `T:screen:1326801:operating_margin`: Meta Platforms, Inc.: operating margin, fiscal year ending 2025-12-31 | formula: operating_income / revenue | inputs: F:CIK1326801:operating_income:2025-12-31, F:CIK1326801:revenue:2025-12-31 | sources: sec_edgar
- [T426] `T:screen:1326801:roic_approx`: Meta Platforms, Inc.: return on invested capital (approximation), fiscal year ending 2025-12-31 | formula: operating_income*(1-effective_tax_rate) / avg(invested_capital); IC = equity + total_debt - cash - securities_current | inputs: F:CIK1326801:operating_income:2025-12-31, F:CIK1326801:income_tax:2025-12-31, F:CIK1326801:pretax_income:2025-12-31, F:CIK1326801:lt_debt_total:2024-12-31, F:CIK1326801:equity:2024-12-31, F:CIK1326801:cash:2024-12-31, F:CIK1326801:securities_current:2024-12-31, F:CIK1326801:lt_debt_total:2025-12-31, F:CIK1326801:equity:2025-12-31, F:CIK1326801:cash:2025-12-31, F:CIK1326801:securities_current:2025-12-31 | sources: sec_edgar
- [T427] `T:screen:1326801:revenue_cagr_3y`: Meta Platforms, Inc.: three-year revenue growth rate, fiscal year ending 2025-12-31 | formula: (revenue_end/revenue_start)^(1/3)-1 | inputs: F:CIK1326801:revenue:2022-12-31, F:CIK1326801:revenue:2025-12-31 | sources: sec_edgar
- [T428] `T:rank:1652044:position`: Alphabet Inc.: position in the fundamental ranking | inputs: T:rank:1652044:composite | sources: sec_edgar
- [T429] `T:rank:1652044:composite`: Alphabet Inc.: fundamental composite score (mean direction-aware percentile) | inputs: T:screen:1652044:fcf_margin, T:screen:1652044:operating_margin, T:screen:1652044:roic_approx, T:screen:1652044:revenue_cagr_3y, T:screen:1652044:fcf_cagr_3y, T:screen:1652044:fcf_conversion, T:screen:1652044:share_change_yoy, T:screen:1652044:sbc_to_revenue | sources: sec_edgar
- [T430] `T:screen:1652044:fcf_margin`: Alphabet Inc.: free-cash-flow margin, fiscal year ending 2025-12-31 | formula: fcf / revenue | inputs: F:CIK1652044:operating_cash_flow:2025-12-31, F:CIK1652044:capex:2025-12-31, F:CIK1652044:revenue:2025-12-31 | sources: sec_edgar
- [T431] `T:screen:1652044:operating_margin`: Alphabet Inc.: operating margin, fiscal year ending 2025-12-31 | formula: operating_income / revenue | inputs: F:CIK1652044:operating_income:2025-12-31, F:CIK1652044:revenue:2025-12-31 | sources: sec_edgar
- [T432] `T:screen:1652044:roic_approx`: Alphabet Inc.: return on invested capital (approximation), fiscal year ending 2025-12-31 | formula: operating_income*(1-effective_tax_rate) / avg(invested_capital); IC = equity + total_debt - cash - securities_current | inputs: F:CIK1652044:operating_income:2025-12-31, F:CIK1652044:income_tax:2025-12-31, F:CIK1652044:pretax_income:2025-12-31, F:CIK1652044:lt_debt_total:2024-12-31, F:CIK1652044:commercial_paper:2024-12-31, F:CIK1652044:equity:2024-12-31, F:CIK1652044:cash:2024-12-31, F:CIK1652044:securities_current:2024-12-31, F:CIK1652044:lt_debt_total:2025-12-31, F:CIK1652044:commercial_paper:2025-12-31, F:CIK1652044:equity:2025-12-31, F:CIK1652044:cash:2025-12-31, F:CIK1652044:securities_current:2025-12-31 | sources: sec_edgar
- [T433] `T:screen:1652044:revenue_cagr_3y`: Alphabet Inc.: three-year revenue growth rate, fiscal year ending 2025-12-31 | formula: (revenue_end/revenue_start)^(1/3)-1 | inputs: F:CIK1652044:revenue:2022-12-31, F:CIK1652044:revenue:2025-12-31 | sources: sec_edgar
- [T434] `T:rank:320193:position`: Apple Inc.: position in the fundamental ranking | inputs: T:rank:320193:composite | sources: sec_edgar
- [T435] `T:rank:320193:composite`: Apple Inc.: fundamental composite score (mean direction-aware percentile) | inputs: T:screen:320193:fcf_margin, T:screen:320193:operating_margin, T:screen:320193:roic_approx, T:screen:320193:revenue_cagr_3y, T:screen:320193:fcf_cagr_3y, T:screen:320193:fcf_conversion, T:screen:320193:share_change_yoy, T:screen:320193:sbc_to_revenue | sources: sec_edgar
- [T436] `T:screen:320193:fcf_margin`: Apple Inc.: free-cash-flow margin, fiscal year ending 2025-09-27 | formula: fcf / revenue | inputs: F:CIK320193:operating_cash_flow:2025-09-27, F:CIK320193:capex:2025-09-27, F:CIK320193:revenue:2025-09-27 | sources: sec_edgar
- [T437] `T:screen:320193:operating_margin`: Apple Inc.: operating margin, fiscal year ending 2025-09-27 | formula: operating_income / revenue | inputs: F:CIK320193:operating_income:2025-09-27, F:CIK320193:revenue:2025-09-27 | sources: sec_edgar
- [T438] `T:screen:320193:roic_approx`: Apple Inc.: return on invested capital (approximation), fiscal year ending 2025-09-27 | formula: operating_income*(1-effective_tax_rate) / avg(invested_capital); IC = equity + total_debt - cash - securities_current | inputs: F:CIK320193:operating_income:2025-09-27, F:CIK320193:income_tax:2025-09-27, F:CIK320193:pretax_income:2025-09-27, F:CIK320193:lt_debt_total:2024-09-28, F:CIK320193:commercial_paper:2024-09-28, F:CIK320193:equity:2024-09-28, F:CIK320193:cash:2024-09-28, F:CIK320193:securities_current:2024-09-28, F:CIK320193:lt_debt_total:2025-09-27, F:CIK320193:commercial_paper:2025-09-27, F:CIK320193:equity:2025-09-27, F:CIK320193:cash:2025-09-27, F:CIK320193:securities_current:2025-09-27 | sources: sec_edgar
- [T439] `T:screen:320193:revenue_cagr_3y`: Apple Inc.: three-year revenue growth rate, fiscal year ending 2025-09-27 | formula: (revenue_end/revenue_start)^(1/3)-1 | inputs: F:CIK320193:revenue:2022-09-24, F:CIK320193:revenue:2025-09-27 | sources: sec_edgar
- [T440] `T:rank:927653:position`: McKESSON CORPORATION: position in the fundamental ranking | inputs: T:rank:927653:composite | sources: sec_edgar
- [T441] `T:rank:927653:composite`: McKESSON CORPORATION: fundamental composite score (mean direction-aware percentile) | inputs: T:screen:927653:fcf_margin, T:screen:927653:operating_margin, T:screen:927653:revenue_cagr_3y, T:screen:927653:fcf_cagr_3y, T:screen:927653:fcf_conversion, T:screen:927653:sbc_to_revenue | sources: sec_edgar
- [T442] `T:screen:927653:fcf_margin`: McKESSON CORPORATION: free-cash-flow margin, fiscal year ending 2026-03-31 | formula: fcf / revenue | inputs: F:CIK927653:operating_cash_flow:2026-03-31, F:CIK927653:capex:2026-03-31, F:CIK927653:revenue:2026-03-31 | sources: sec_edgar
- [T443] `T:screen:927653:operating_margin`: McKESSON CORPORATION: operating margin, fiscal year ending 2026-03-31 | formula: operating_income / revenue | inputs: F:CIK927653:operating_income:2026-03-31, F:CIK927653:revenue:2026-03-31 | sources: sec_edgar
- [T444] `T:screen:927653:revenue_cagr_3y`: McKESSON CORPORATION: three-year revenue growth rate, fiscal year ending 2026-03-31 | formula: (revenue_end/revenue_start)^(1/3)-1 | inputs: F:CIK927653:revenue:2023-03-31, F:CIK927653:revenue:2026-03-31 | sources: sec_edgar
- [T445] `T:rank:731766:position`: UnitedHealth Group Incorporated: position in the fundamental ranking | inputs: T:rank:731766:composite | sources: sec_edgar
- [T446] `T:rank:731766:composite`: UnitedHealth Group Incorporated: fundamental composite score (mean direction-aware percentile) | inputs: T:screen:731766:fcf_margin, T:screen:731766:operating_margin, T:screen:731766:revenue_cagr_3y, T:screen:731766:fcf_cagr_3y, T:screen:731766:fcf_conversion, T:screen:731766:share_change_yoy, T:screen:731766:sbc_to_revenue | sources: sec_edgar
- [T447] `T:screen:731766:fcf_margin`: UnitedHealth Group Incorporated: free-cash-flow margin, fiscal year ending 2025-12-31 | formula: fcf / revenue | inputs: F:CIK731766:operating_cash_flow:2025-12-31, F:CIK731766:capex:2025-12-31, F:CIK731766:revenue:2025-12-31 | sources: sec_edgar
- [T448] `T:screen:731766:operating_margin`: UnitedHealth Group Incorporated: operating margin, fiscal year ending 2025-12-31 | formula: operating_income / revenue | inputs: F:CIK731766:operating_income:2025-12-31, F:CIK731766:revenue:2025-12-31 | sources: sec_edgar
- [T449] `T:screen:731766:revenue_cagr_3y`: UnitedHealth Group Incorporated: three-year revenue growth rate, fiscal year ending 2025-12-31 | formula: (revenue_end/revenue_start)^(1/3)-1 | inputs: F:CIK731766:revenue:2022-12-31, F:CIK731766:revenue:2025-12-31 | sources: sec_edgar
- [T450] `T:rank:1140859:position`: Cencora, Inc.: position in the fundamental ranking | inputs: T:rank:1140859:composite | sources: sec_edgar
- [T451] `T:rank:1140859:composite`: Cencora, Inc.: fundamental composite score (mean direction-aware percentile) | inputs: T:screen:1140859:fcf_margin, T:screen:1140859:operating_margin, T:screen:1140859:revenue_cagr_3y, T:screen:1140859:fcf_cagr_3y, T:screen:1140859:fcf_conversion, T:screen:1140859:share_change_yoy, T:screen:1140859:sbc_to_revenue | sources: sec_edgar
- [T452] `T:screen:1140859:fcf_margin`: Cencora, Inc.: free-cash-flow margin, fiscal year ending 2025-09-30 | formula: fcf / revenue | inputs: F:CIK1140859:operating_cash_flow:2025-09-30, F:CIK1140859:capex:2025-09-30, F:CIK1140859:revenue:2025-09-30 | sources: sec_edgar
- [T453] `T:screen:1140859:operating_margin`: Cencora, Inc.: operating margin, fiscal year ending 2025-09-30 | formula: operating_income / revenue | inputs: F:CIK1140859:operating_income:2025-09-30, F:CIK1140859:revenue:2025-09-30 | sources: sec_edgar
- [T454] `T:screen:1140859:revenue_cagr_3y`: Cencora, Inc.: three-year revenue growth rate, fiscal year ending 2025-09-30 | formula: (revenue_end/revenue_start)^(1/3)-1 | inputs: F:CIK1140859:revenue:2022-09-30, F:CIK1140859:revenue:2025-09-30 | sources: sec_edgar
- [T455] `T:rank:789019:position`: MICROSOFT CORPORATION: position in the fundamental ranking | inputs: T:rank:789019:composite | sources: sec_edgar
- [T456] `T:rank:789019:composite`: MICROSOFT CORPORATION: fundamental composite score (mean direction-aware percentile) | inputs: T:screen:789019:fcf_margin, T:screen:789019:operating_margin, T:screen:789019:revenue_cagr_3y, T:screen:789019:fcf_cagr_3y, T:screen:789019:fcf_conversion, T:screen:789019:share_change_yoy, T:screen:789019:sbc_to_revenue | sources: sec_edgar
- [T457] `T:screen:789019:fcf_margin`: MICROSOFT CORPORATION: free-cash-flow margin, fiscal year ending 2026-06-30 | formula: fcf / revenue | inputs: F:CIK789019:operating_cash_flow:2026-06-30, F:CIK789019:capex:2026-06-30, F:CIK789019:revenue:2026-06-30 | sources: sec_edgar
- [T458] `T:screen:789019:operating_margin`: MICROSOFT CORPORATION: operating margin, fiscal year ending 2026-06-30 | formula: operating_income / revenue | inputs: F:CIK789019:operating_income:2026-06-30, F:CIK789019:revenue:2026-06-30 | sources: sec_edgar
- [T459] `T:screen:789019:revenue_cagr_3y`: MICROSOFT CORPORATION: three-year revenue growth rate, fiscal year ending 2026-06-30 | formula: (revenue_end/revenue_start)^(1/3)-1 | inputs: F:CIK789019:revenue:2023-06-30, F:CIK789019:revenue:2026-06-30 | sources: sec_edgar
- [T460] `T:rank:721371:position`: Cardinal Health, Inc.: position in the fundamental ranking | inputs: T:rank:721371:composite | sources: sec_edgar
- [T461] `T:rank:721371:composite`: Cardinal Health, Inc.: fundamental composite score (mean direction-aware percentile) | inputs: T:screen:721371:fcf_margin, T:screen:721371:operating_margin, T:screen:721371:revenue_cagr_3y, T:screen:721371:fcf_cagr_3y, T:screen:721371:fcf_conversion, T:screen:721371:sbc_to_revenue | sources: sec_edgar
- [T462] `T:screen:721371:fcf_margin`: Cardinal Health, Inc.: free-cash-flow margin, fiscal year ending 2026-06-30 | formula: fcf / revenue | inputs: F:CIK721371:operating_cash_flow:2026-06-30, F:CIK721371:capex:2026-06-30, F:CIK721371:revenue:2026-06-30 | sources: sec_edgar
- [T463] `T:screen:721371:operating_margin`: Cardinal Health, Inc.: operating margin, fiscal year ending 2026-06-30 | formula: operating_income / revenue | inputs: F:CIK721371:operating_income:2026-06-30, F:CIK721371:revenue:2026-06-30 | sources: sec_edgar
- [T464] `T:screen:721371:revenue_cagr_3y`: Cardinal Health, Inc.: three-year revenue growth rate, fiscal year ending 2026-06-30 | formula: (revenue_end/revenue_start)^(1/3)-1 | inputs: F:CIK721371:revenue:2023-06-30, F:CIK721371:revenue:2026-06-30 | sources: sec_edgar
- [T465] `T:rank:909832:position`: COSTCO WHOLESALE CORP /NEW: position in the fundamental ranking | inputs: T:rank:909832:composite | sources: sec_edgar
- [T466] `T:rank:909832:composite`: COSTCO WHOLESALE CORP /NEW: fundamental composite score (mean direction-aware percentile) | inputs: T:screen:909832:fcf_margin, T:screen:909832:operating_margin, T:screen:909832:revenue_cagr_3y, T:screen:909832:fcf_cagr_3y, T:screen:909832:fcf_conversion, T:screen:909832:share_change_yoy, T:screen:909832:sbc_to_revenue | sources: sec_edgar
- [T467] `T:screen:909832:fcf_margin`: COSTCO WHOLESALE CORP /NEW: free-cash-flow margin, fiscal year ending 2026-08-30 | formula: fcf / revenue | inputs: F:CIK909832:operating_cash_flow:2026-08-30, F:CIK909832:capex:2026-08-30, F:CIK909832:revenue:2026-08-30 | sources: sec_edgar
- [T468] `T:screen:909832:operating_margin`: COSTCO WHOLESALE CORP /NEW: operating margin, fiscal year ending 2026-08-30 | formula: operating_income / revenue | inputs: F:CIK909832:operating_income:2026-08-30, F:CIK909832:revenue:2026-08-30 | sources: sec_edgar
- [T469] `T:screen:909832:revenue_cagr_3y`: COSTCO WHOLESALE CORP /NEW: three-year revenue growth rate, fiscal year ending 2026-08-30 | formula: (revenue_end/revenue_start)^(1/3)-1 | inputs: F:CIK909832:revenue:2023-09-03, F:CIK909832:revenue:2026-08-30 | sources: sec_edgar
- [T470] `T:rank:64803:position`: CVS HEALTH CORPORATION: position in the fundamental ranking | inputs: T:rank:64803:composite | sources: sec_edgar
- [T471] `T:rank:64803:composite`: CVS HEALTH CORPORATION: fundamental composite score (mean direction-aware percentile) | inputs: T:screen:64803:fcf_margin, T:screen:64803:operating_margin, T:screen:64803:revenue_cagr_3y, T:screen:64803:fcf_cagr_3y, T:screen:64803:fcf_conversion, T:screen:64803:share_change_yoy, T:screen:64803:sbc_to_revenue | sources: sec_edgar
- [T472] `T:screen:64803:fcf_margin`: CVS HEALTH CORPORATION: free-cash-flow margin, fiscal year ending 2025-12-31 | formula: fcf / revenue | inputs: F:CIK64803:operating_cash_flow:2025-12-31, F:CIK64803:capex:2025-12-31, F:CIK64803:revenue:2025-12-31 | sources: sec_edgar
- [T473] `T:screen:64803:operating_margin`: CVS HEALTH CORPORATION: operating margin, fiscal year ending 2025-12-31 | formula: operating_income / revenue | inputs: F:CIK64803:operating_income:2025-12-31, F:CIK64803:revenue:2025-12-31 | sources: sec_edgar
- [T474] `T:screen:64803:revenue_cagr_3y`: CVS HEALTH CORPORATION: three-year revenue growth rate, fiscal year ending 2025-12-31 | formula: (revenue_end/revenue_start)^(1/3)-1 | inputs: F:CIK64803:revenue:2022-12-31, F:CIK64803:revenue:2025-12-31 | sources: sec_edgar
- [T475] `T:rank:34088:position`: Exxon Mobil Corporation: position in the fundamental ranking | inputs: T:rank:34088:composite | sources: sec_edgar
- [T476] `T:rank:34088:composite`: Exxon Mobil Corporation: fundamental composite score (mean direction-aware percentile) | inputs: T:screen:34088:fcf_margin, T:screen:34088:revenue_cagr_3y, T:screen:34088:fcf_cagr_3y, T:screen:34088:fcf_conversion, T:screen:34088:share_change_yoy | sources: sec_edgar
- [T477] `T:screen:34088:fcf_margin`: Exxon Mobil Corporation: free-cash-flow margin, fiscal year ending 2025-12-31 | formula: fcf / revenue | inputs: F:CIK34088:operating_cash_flow:2025-12-31, F:CIK34088:capex:2025-12-31, F:CIK34088:revenue:2025-12-31 | sources: sec_edgar
- [T478] `T:screen:34088:revenue_cagr_3y`: Exxon Mobil Corporation: three-year revenue growth rate, fiscal year ending 2025-12-31 | formula: (revenue_end/revenue_start)^(1/3)-1 | inputs: F:CIK34088:revenue:2022-12-31, F:CIK34088:revenue:2025-12-31 | sources: sec_edgar
- [T479] `T:rank:1156039:position`: ELEVANCE HEALTH, INC.: position in the fundamental ranking | inputs: T:rank:1156039:composite | sources: sec_edgar
- [T480] `T:rank:1156039:composite`: ELEVANCE HEALTH, INC.: fundamental composite score (mean direction-aware percentile) | inputs: T:screen:1156039:fcf_margin, T:screen:1156039:operating_margin, T:screen:1156039:roic_approx, T:screen:1156039:revenue_cagr_3y, T:screen:1156039:fcf_cagr_3y, T:screen:1156039:fcf_conversion, T:screen:1156039:share_change_yoy, T:screen:1156039:sbc_to_revenue | sources: sec_edgar
- [T481] `T:screen:1156039:fcf_margin`: ELEVANCE HEALTH, INC.: free-cash-flow margin, fiscal year ending 2025-12-31 | formula: fcf / revenue | inputs: F:CIK1156039:operating_cash_flow:2025-12-31, F:CIK1156039:capex:2025-12-31, F:CIK1156039:revenue:2025-12-31 | sources: sec_edgar
- [T482] `T:screen:1156039:operating_margin`: ELEVANCE HEALTH, INC.: operating margin, fiscal year ending 2025-12-31 | formula: operating_income / revenue | inputs: F:CIK1156039:operating_income:2025-12-31, F:CIK1156039:revenue:2025-12-31 | sources: sec_edgar
- [T483] `T:screen:1156039:roic_approx`: ELEVANCE HEALTH, INC.: return on invested capital (approximation), fiscal year ending 2025-12-31 | formula: operating_income*(1-effective_tax_rate) / avg(invested_capital); IC = equity + total_debt - cash - securities_current | inputs: F:CIK1156039:operating_income:2025-12-31, F:CIK1156039:income_tax:2025-12-31, F:CIK1156039:pretax_income:2025-12-31, F:CIK1156039:lt_debt_total:2024-12-31, F:CIK1156039:short_term_borrowings:2024-12-31, F:CIK1156039:equity:2024-12-31, F:CIK1156039:cash:2024-12-31, F:CIK1156039:securities_current:2024-12-31, F:CIK1156039:lt_debt_total:2025-12-31, F:CIK1156039:short_term_borrowings:2025-12-31, F:CIK1156039:equity:2025-12-31, F:CIK1156039:cash:2025-12-31, F:CIK1156039:securities_current:2025-12-31 | sources: sec_edgar
- [T484] `T:screen:1156039:revenue_cagr_3y`: ELEVANCE HEALTH, INC.: three-year revenue growth rate, fiscal year ending 2025-12-31 | formula: (revenue_end/revenue_start)^(1/3)-1 | inputs: F:CIK1156039:revenue:2022-12-31, F:CIK1156039:revenue:2025-12-31 | sources: sec_edgar
- [T485] `T:rank:1071739:position`: Centene Corporation: position in the fundamental ranking | inputs: T:rank:1071739:composite | sources: sec_edgar
- [T486] `T:rank:1071739:composite`: Centene Corporation: fundamental composite score (mean direction-aware percentile) | inputs: T:screen:1071739:fcf_margin, T:screen:1071739:operating_margin, T:screen:1071739:revenue_cagr_3y, T:screen:1071739:fcf_cagr_3y, T:screen:1071739:fcf_conversion, T:screen:1071739:share_change_yoy, T:screen:1071739:sbc_to_revenue | sources: sec_edgar
- [T487] `T:screen:1071739:fcf_margin`: Centene Corporation: free-cash-flow margin, fiscal year ending 2025-12-31 | formula: fcf / revenue | inputs: F:CIK1071739:operating_cash_flow:2025-12-31, F:CIK1071739:capex:2025-12-31, F:CIK1071739:revenue:2025-12-31 | sources: sec_edgar
- [T488] `T:screen:1071739:operating_margin`: Centene Corporation: operating margin, fiscal year ending 2025-12-31 | formula: operating_income / revenue | inputs: F:CIK1071739:operating_income:2025-12-31, F:CIK1071739:revenue:2025-12-31 | sources: sec_edgar
- [T489] `T:screen:1071739:revenue_cagr_3y`: Centene Corporation: three-year revenue growth rate, fiscal year ending 2025-12-31 | formula: (revenue_end/revenue_start)^(1/3)-1 | inputs: F:CIK1071739:revenue:2022-12-31, F:CIK1071739:revenue:2025-12-31 | sources: sec_edgar
- [T490] `T:rank:1618921:position`: WALGREENS BOOTS ALLIANCE, INC.: position in the fundamental ranking | inputs: T:rank:1618921:composite | sources: sec_edgar
- [T491] `T:rank:1618921:composite`: WALGREENS BOOTS ALLIANCE, INC.: fundamental composite score (mean direction-aware percentile) | inputs: T:screen:1618921:fcf_margin, T:screen:1618921:operating_margin, T:screen:1618921:roic_approx, T:screen:1618921:revenue_cagr_3y, T:screen:1618921:fcf_conversion, T:screen:1618921:sbc_to_revenue | sources: sec_edgar
- [T492] `T:screen:1618921:fcf_margin`: WALGREENS BOOTS ALLIANCE, INC.: free-cash-flow margin, fiscal year ending 2024-08-31 | formula: fcf / revenue | inputs: F:CIK1618921:operating_cash_flow:2024-08-31, F:CIK1618921:capex:2024-08-31, F:CIK1618921:revenue:2024-08-31 | sources: sec_edgar
- [T493] `T:screen:1618921:operating_margin`: WALGREENS BOOTS ALLIANCE, INC.: operating margin, fiscal year ending 2024-08-31 | formula: operating_income / revenue | inputs: F:CIK1618921:operating_income:2024-08-31, F:CIK1618921:revenue:2024-08-31 | sources: sec_edgar
- [T494] `T:screen:1618921:roic_approx`: WALGREENS BOOTS ALLIANCE, INC.: return on invested capital (approximation), fiscal year ending 2024-08-31 | formula: operating_income*(1-effective_tax_rate) / avg(invested_capital); IC = equity + total_debt - cash - securities_current | inputs: F:CIK1618921:operating_income:2024-08-31, F:CIK1618921:income_tax:2024-08-31, F:CIK1618921:pretax_income:2024-08-31, F:CIK1618921:lt_debt_total:2023-08-31, F:CIK1618921:short_term_borrowings:2023-08-31, F:CIK1618921:equity:2023-08-31, F:CIK1618921:cash:2023-08-31, F:CIK1618921:securities_current:2023-08-31, F:CIK1618921:lt_debt_total:2024-08-31, F:CIK1618921:short_term_borrowings:2024-08-31, F:CIK1618921:equity:2024-08-31, F:CIK1618921:cash:2024-08-31, F:CIK1618921:securities_current:2024-08-31 | sources: sec_edgar
- [T495] `T:screen:1618921:revenue_cagr_3y`: WALGREENS BOOTS ALLIANCE, INC.: three-year revenue growth rate, fiscal year ending 2024-08-31 | formula: (revenue_end/revenue_start)^(1/3)-1 | inputs: F:CIK1618921:revenue:2021-08-31, F:CIK1618921:revenue:2024-08-31 | sources: sec_edgar
- [E1] `E:source_status:us_treasury`: E:source_status:us_treasury
- [T496] `T:rates:nyfed:effr:2026-10-30`: NY Fed EFFR (published rate) | inputs:  | sources: nyfed_markets
- [T497] `T:rates:nyfed:target_range:2026-10-30`: FOMC target range midpoint (NY Fed EFFR row) | inputs: T:rates:nyfed:effr:2026-10-30 | sources: nyfed_markets
- [T498] `T:rates:nyfed:chg5d:effr:2026-10-30`: EFFR change over 5d | inputs: T:rates:nyfed:series:effr | sources: nyfed_markets
- [T499] `T:rates:nyfed:sofr:2026-10-30`: NY Fed SOFR (published rate) | inputs:  | sources: nyfed_markets
- [T500] `T:rates:nyfed:spread:sofr_effr:2026-10-30`: SOFR minus EFFR (secured vs unsecured overnight) | inputs: T:rates:nyfed:sofr:2026-10-30, T:rates:nyfed:effr:2026-10-30 | sources: nyfed_markets
- [T501] `T:rates:nyfed:effr_minus_floor:2026-10-30`: EFFR minus target-range floor | inputs: T:rates:nyfed:effr:2026-10-30 | sources: nyfed_markets
- [E2] `E:source_status:nyfed_markets`: E:source_status:nyfed_markets
- [T502] `T:fed:implied:nyfed_h15:spread:3m_mid:2026-10-30`: H.15 3m CMT minus target-range midpoint | inputs: T:rates:fed_h15:series:RIFLGFCM03, T:rates:fed_h15:series:RIFLGFCM06, T:rates:fed_h15:series:RIFLGFCY01, T:rates:nyfed:series:target_range | sources: nyfed_markets, fed_ddp
- [T503] `T:fed:implied:nyfed_h15:fwd_minus_mid:3m6m:2026-10-30`: H.15 simple forward 3m6m minus target-range midpoint | inputs: T:rates:fed_h15:series:RIFLGFCM03, T:rates:fed_h15:series:RIFLGFCM06, T:rates:fed_h15:series:RIFLGFCY01, T:rates:nyfed:series:target_range | sources: nyfed_markets, fed_ddp
- [T504] `T:fed:implied:nyfed_h15:fwd_minus_mid:6m12m:2026-10-30`: H.15 simple forward 6m12m minus target-range midpoint | inputs: T:rates:fed_h15:series:RIFLGFCM03, T:rates:fed_h15:series:RIFLGFCM06, T:rates:fed_h15:series:RIFLGFCY01, T:rates:nyfed:series:target_range | sources: nyfed_markets, fed_ddp
- [T505] `T:fed:implied:h15:chg5d:1y_effr:2026-10-30`: H.15 1y-EFFR change over 5d | inputs: T:rates:fed_h15:series:RIFSPFF, T:rates:fed_h15:series:RIFLGFCM03, T:rates:fed_h15:series:RIFLGFCM06, T:rates:fed_h15:series:RIFLGFCY01 | sources: fed_ddp
- [T506] `T:fed:implied:h15:chg5d:2y_effr:2026-10-30`: H.15 2y-EFFR change over 5d | inputs: T:rates:fed_h15:series:RIFSPFF, T:rates:fed_h15:series:RIFLGFCM03, T:rates:fed_h15:series:RIFLGFCM06, T:rates:fed_h15:series:RIFLGFCY01 | sources: fed_ddp
- [E3] `E:source_status:fed_ddp`: E:source_status:fed_ddp
- [E4] `E:source_status:ecb_eurofxref`: E:source_status:ecb_eurofxref
- [T507] `T:fx:fed_h10:JRXWTFB:2026-10-30`: Fed H10 JRXWTFB | inputs:  | sources: fed_ddp
- [E5] `E:missing:nulls`: E:missing:nulls
- [E6] `E:ranking:rule`: E:ranking:rule
- [T508] `T:screen:1467858:fcf_conversion`: GENERAL MOTORS COMPANY: free cash flow relative to net income, fiscal year ending 2025-12-31 | formula: fcf / net_income | inputs: F:CIK1467858:operating_cash_flow:2025-12-31, F:CIK1467858:capex:2025-12-31, F:CIK1467858:net_income:2025-12-31 | sources: sec_edgar
- [T509] `T:screen:1467858:fcf_cagr_3y`: GENERAL MOTORS COMPANY: three-year free-cash-flow growth rate, fiscal year ending 2025-12-31 | formula: (fcf_end/fcf_start)^(1/3)-1 | inputs: F:CIK1467858:operating_cash_flow:2022-12-31, F:CIK1467858:capex:2022-12-31, F:CIK1467858:operating_cash_flow:2025-12-31, F:CIK1467858:capex:2025-12-31 | sources: sec_edgar
- [T510] `T:screen:1467858:share_change_yoy`: GENERAL MOTORS COMPANY: year-on-year change in share count (lower = less dilution), fiscal year ending 2025-12-31 | formula: shares_t / shares_{t-1} - 1 | inputs: F:CIK1467858:shares_outstanding:2024-12-31, F:CIK1467858:shares_outstanding:2025-12-31 | sources: sec_edgar
- [E7] `E:company:1467858`: E:company:1467858
- [E8] `E:universe:rule`: E:universe:rule
- [T511] `T:screen:1326801:sbc_to_revenue`: Meta Platforms, Inc.: share-based compensation relative to revenue, fiscal year ending 2025-12-31 | formula: sbc / revenue | inputs: F:CIK1326801:sbc:2025-12-31, F:CIK1326801:revenue:2025-12-31 | sources: sec_edgar
- [T512] `T:screen:1652044:sbc_to_revenue`: Alphabet Inc.: share-based compensation relative to revenue, fiscal year ending 2025-12-31 | formula: sbc / revenue | inputs: F:CIK1652044:sbc:2025-12-31, F:CIK1652044:revenue:2025-12-31 | sources: sec_edgar
- [E9] `E:company:1326801`: E:company:1326801
- [E10] `E:company:1652044`: E:company:1652044
- [E11] `E:company:1618921`: E:company:1618921
- [E12] `E:company:104169`: E:company:104169
- [E13] `E:company:909832`: E:company:909832
- [E14] `E:company:789019`: E:company:789019
- [E15] `E:company:927653`: E:company:927653
- [T513] `T:price:rvol20:iex:TLT`: TLT 20-session realised vol (daily log returns) | inputs: T:price:series:iex:TLT | sources: iex_hist
- [T514] `T:price:rvol20:iex:IEF`: IEF 20-session realised vol (daily log returns) | inputs: T:price:series:iex:IEF | sources: iex_hist
- [T515] `T:price:rvol20:iex:UUP`: UUP 20-session realised vol (daily log returns) | inputs: T:price:series:iex:UUP | sources: iex_hist
- [T516] `T:price:rvol20:iex:FXE`: FXE 20-session realised vol (daily log returns) | inputs: T:price:series:iex:FXE | sources: iex_hist
- [T517] `T:price:atr20:iex:TLT`: TLT 20-session ATR (IEX high/low/close) | inputs: T:price:series:iex:TLT | sources: iex_hist
- [T518] `T:price:atr20:iex:UUP`: UUP 20-session ATR (IEX high/low/close) | inputs: T:price:series:iex:UUP | sources: iex_hist
- [E16] `E:news:benzinga:batch`: E:news:benzinga:batch
- [E17] `E:portfolio:holdings`: E:portfolio:holdings
- [T519] `T:portfolio:qty:SPY`: SPY paper quantity | inputs: E:portfolio:holdings | sources: internal
- [T520] `T:portfolio:avg_cost:SPY`: SPY average entry | inputs: E:portfolio:holdings | sources: internal
- [T521] `T:portfolio:qty:QQQ`: QQQ paper quantity | inputs: E:portfolio:holdings | sources: internal
- [T522] `T:portfolio:avg_cost:QQQ`: QQQ average entry | inputs: E:portfolio:holdings | sources: internal
- [T523] `T:portfolio:qty:ADBE`: ADBE paper quantity | inputs: E:portfolio:holdings | sources: internal
- [T524] `T:portfolio:avg_cost:ADBE`: ADBE average entry | inputs: E:portfolio:holdings | sources: internal
- [T525] `T:portfolio:qty:ETHUSD`: ETHUSD paper quantity | inputs: E:portfolio:holdings | sources: internal
- [T526] `T:fed:implied:nyfed_h15:fwd_minus_mid:1y2y:2026-10-30`: H.15 simple forward 1y2y minus target-range midpoint | inputs: T:rates:fed_h15:series:RIFLGFCM03, T:rates:fed_h15:series:RIFLGFCM06, T:rates:fed_h15:series:RIFLGFCY01, T:rates:nyfed:series:target_range | sources: nyfed_markets, fed_ddp
- [T527] `T:screen:1326801:fcf_cagr_3y`: Meta Platforms, Inc.: three-year free-cash-flow growth rate, fiscal year ending 2025-12-31 | formula: (fcf_end/fcf_start)^(1/3)-1 | inputs: F:CIK1326801:operating_cash_flow:2022-12-31, F:CIK1326801:capex:2022-12-31, F:CIK1326801:operating_cash_flow:2025-12-31, F:CIK1326801:capex:2025-12-31 | sources: sec_edgar
- [T528] `T:screen:1652044:fcf_cagr_3y`: Alphabet Inc.: three-year free-cash-flow growth rate, fiscal year ending 2025-12-31 | formula: (fcf_end/fcf_start)^(1/3)-1 | inputs: F:CIK1652044:operating_cash_flow:2022-12-31, F:CIK1652044:capex:2022-12-31, F:CIK1652044:operating_cash_flow:2025-12-31, F:CIK1652044:capex:2025-12-31 | sources: sec_edgar
- [T529] `T:screen:64803:fcf_conversion`: CVS HEALTH CORPORATION: free cash flow relative to net income, fiscal year ending 2025-12-31 | formula: fcf / net_income | inputs: F:CIK64803:operating_cash_flow:2025-12-31, F:CIK64803:capex:2025-12-31, F:CIK64803:net_income:2025-12-31 | sources: sec_edgar
- [T530] `T:screen:721371:fcf_conversion`: Cardinal Health, Inc.: free cash flow relative to net income, fiscal year ending 2026-06-30 | formula: fcf / net_income | inputs: F:CIK721371:operating_cash_flow:2026-06-30, F:CIK721371:capex:2026-06-30, F:CIK721371:net_income:2026-06-30 | sources: sec_edgar
- [T531] `T:screen:1140859:fcf_conversion`: Cencora, Inc.: free cash flow relative to net income, fiscal year ending 2025-09-30 | formula: fcf / net_income | inputs: F:CIK1140859:operating_cash_flow:2025-09-30, F:CIK1140859:capex:2025-09-30, F:CIK1140859:net_income:2025-09-30 | sources: sec_edgar
- [T532] `T:screen:1071739:fcf_conversion`: Centene Corporation: free cash flow relative to net income, fiscal year ending 2025-12-31 | formula: fcf / net_income | inputs: F:CIK1071739:operating_cash_flow:2025-12-31, F:CIK1071739:capex:2025-12-31, F:CIK1071739:net_income:2025-12-31 | sources: sec_edgar
- [E18] `E:company:1549802`: E:company:1549802
- [E19] `E:source_status:iex_hist`: E:source_status:iex_hist
- [E20] `E:source_status:alpaca_benzinga_meta`: E:source_status:alpaca_benzinga_meta
- [E21] `E:source_status:sec_edgar`: E:source_status:sec_edgar
- [E22] `E:source_status:fred`: E:source_status:fred
- [E23] `E:source_status:yahoo_chart`: E:source_status:yahoo_chart
- [E24] `E:source_status:stooq`: E:source_status:stooq
- [E25] `E:gate:forecast`: E:gate:forecast
- [T533] `forecast:rates_10y_above`: DF-RATES/1 forecast; registry record FC:UST10Y:above_latest:2026-11-03:v1; baseline random walk: p = 0.5; method {'positive_changes': 138, 'windows': 189, 'horizon_rows': 21, 'smoothing': 'Laplace (k+1)/(n+2)', 'caveat': 'overlapping windows; heuristic with no evidence of skill; exercises the learning loop'}
- [T534] `forecast:fx_eurusd_interval80`: DF-FX/1 forecast; registry record FC:EURUSD:interval80:2026-11-03:v1; baseline min-max range of the pinned 90-day ECB window; method {'daily_log_change_stdev': 0.002823635348179471, 'observations': 64, 'horizon_rows': 21, 'z': 1.2815515655446004, 'caveat': 'zero-drift lognormal from short realised volatility; no evidence of skill'}

## Appendix B: claim types

- `observed_fact`: Directly reported by a primary source (e.g. a 10-K fact). Needs source_refs to fact/observation evidence.
- `source_reported_estimate`: An estimate published by a source (e.g. management guidance). Needs source_refs.
- `model_derived_estimate`: Output of a deterministic model run by our tools (e.g. DCF). Needs value_refs to tool outputs.
- `assumption`: A chosen input, not a fact (e.g. equity risk premium). Needs source_refs to an assumption evidence item.
- `interpretation`: Analyst reasoning over evidence. Needs source_refs or derived_from; never presented as fact.
- `recommendation`: Research-process recommendation only (Coordinator). Never a trade instruction; the owner decides.
- `unknown`: Explicitly not known / not determinable from the evidence. Needs unknown_reason.
