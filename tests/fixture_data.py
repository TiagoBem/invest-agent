"""SYNTHETIC test company 'TST' (CIK 0000000001). All numbers are invented for
tests, chosen so results can be checked by hand. They are NOT market data.

Filings: K21 (FY2021, filed 2022-02-15), K22 (FY2022, filed 2023-02-15),
K23 (FY2023, filed 2024-02-15), K24 (FY2024, filed 2025-02-15).
A 2:1 split happens on 2023-06-01 (between K22 and K23); K23 restates FY2022
share-based figures. K24 restates FY2023 net income 18.15 -> 18.0.
Revenue grows exactly 10 %/yr: 100, 110, 121, 133.1 (3y CAGR = 10 %).
FY2021 revenue uses the old tag SalesRevenueNet; K22 also reports FY2022
under SalesRevenueNet with a different value (109) to exercise tag priority.
Capex for FY2021 is deliberately missing. K24 contains a quarterly revenue
fact inside the 10-K that must be ignored.
"""
import json

ACC = {"K21": ("0000000001-22-000001", "2022-02-15", 2021), "K22": ("0000000001-23-000001", "2023-02-15", 2022),
       "K23": ("0000000001-24-000001", "2024-02-15", 2023), "K24": ("0000000001-25-000001", "2025-02-15", 2024)}
FY = {2021: ("2021-01-01", "2021-12-31"), 2022: ("2022-01-01", "2022-12-31"),
      2023: ("2023-01-01", "2023-12-31"), 2024: ("2024-01-01", "2024-12-31")}


def _row(filing, year, val, instant=False):
    accn, filed, fy = ACC[filing]
    r = {"end": FY[year][1], "val": val, "accn": accn, "fy": fy, "fp": "FY", "form": "10-K", "filed": filed}
    if not instant:
        r["start"] = FY[year][0]
    return r


def _series(values: dict, instant=False, restated=None):
    """values: {year: val}; each value reported in its own 10-K and as comparative in the next one."""
    rows = []
    order = ["K21", "K22", "K23", "K24"]
    for y, v in values.items():
        own = f"K{str(y)[2:]}"
        rows.append(_row(own, y, v, instant))
        nxt = order.index(own) + 1
        if nxt < len(order):
            rv = (restated or {}).get(y, v)
            rows.append(_row(order[nxt], y, rv, instant))
    return rows


def build_companyfacts() -> dict:
    g = {}
    def put(tag, unit, rows):
        g.setdefault(tag, {"units": {}})["units"].setdefault(unit, []).extend(rows)
    put("SalesRevenueNet", "USD", _series({2021: 100.0}) + [_row("K22", 2022, 109.0)])
    rev_rows = _series({2022: 110.0, 2023: 121.0, 2024: 133.1})
    q4 = {"start": "2024-10-01", "end": "2024-12-31", "val": 35.0, "accn": ACC["K24"][0], "fy": 2024, "fp": "FY", "form": "10-K", "filed": ACC["K24"][1]}
    put("RevenueFromContractWithCustomerExcludingAssessedTax", "USD", rev_rows + [q4])
    put("CostOfGoodsAndServicesSold", "USD", _series({2021: 60.0, 2022: 66.0, 2023: 72.6, 2024: 79.86}))
    put("GrossProfit", "USD", _series({2021: 40.0, 2022: 44.0, 2023: 48.4, 2024: 53.24}))
    put("OperatingIncomeLoss", "USD", _series({2021: 20.0, 2022: 22.0, 2023: 24.2, 2024: 26.62}))
    put("IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest", "USD",
        _series({2021: 20.0, 2022: 22.0, 2023: 24.2, 2024: 26.62}))
    put("IncomeTaxExpenseBenefit", "USD", _series({2021: 5.0, 2022: 5.5, 2023: 6.05, 2024: 6.655}))
    put("NetIncomeLoss", "USD", _series({2021: 15.0, 2022: 16.5, 2023: 18.15, 2024: 19.965}, restated={2023: 18.0}))
    put("NetCashProvidedByUsedInOperatingActivities", "USD", _series({2021: 25.0, 2022: 27.0, 2023: 30.0, 2024: 33.0}))
    put("PaymentsToAcquirePropertyPlantAndEquipment", "USD", _series({2022: 5.0, 2023: 6.0, 2024: 7.0}))
    put("ShareBasedCompensation", "USD", _series({2021: 1.0, 2022: 1.0, 2023: 1.0, 2024: 1.0}))
    put("PaymentsOfDividends", "USD", _series({2021: 3.0, 2022: 3.0, 2023: 3.0, 2024: 3.0}))
    put("PaymentsForRepurchaseOfCommonStock", "USD", _series({2021: 4.0, 2022: 4.0, 2023: 4.0, 2024: 4.0}))
    put("EarningsPerShareDiluted", "USD/shares", _series({2021: 1.5, 2022: 1.65, 2023: 0.9075, 2024: 0.99825}, restated={2022: 0.825}))
    put("WeightedAverageNumberOfDilutedSharesOutstanding", "shares", _series({2021: 10.0, 2022: 10.0, 2023: 20.0, 2024: 20.0}, restated={2022: 20.0}))
    put("CommonStockSharesOutstanding", "shares", _series({2021: 10.0, 2022: 10.0, 2023: 20.0, 2024: 20.0}, instant=True, restated={2022: 20.0}))
    put("CashAndCashEquivalentsAtCarryingValue", "USD", _series({2021: 10.0, 2022: 12.0, 2023: 14.0, 2024: 16.0}, instant=True))
    put("MarketableSecuritiesCurrent", "USD", _series({2021: 5.0, 2022: 5.0, 2023: 5.0, 2024: 5.0}, instant=True))
    put("MarketableSecuritiesNoncurrent", "USD", _series({2021: 20.0, 2022: 20.0, 2023: 20.0, 2024: 20.0}, instant=True))
    put("LongTermDebt", "USD", _series({2022: 30.0, 2023: 25.0, 2024: 25.0}, instant=True))
    put("LongTermDebtCurrent", "USD", _series({2021: 5.0, 2022: 5.0, 2023: 5.0, 2024: 5.0}, instant=True))
    put("LongTermDebtNoncurrent", "USD", _series({2021: 25.0, 2022: 25.0, 2023: 20.0, 2024: 20.0}, instant=True))
    put("CommercialPaper", "USD", _series({2021: 2.0, 2022: 2.0, 2023: 2.0, 2024: 2.0}, instant=True))
    put("StockholdersEquity", "USD", _series({2021: 50.0, 2022: 55.0, 2023: 60.0, 2024: 65.0}, instant=True))
    put("Assets", "USD", _series({2021: 120.0, 2022: 130.0, 2023: 140.0, 2024: 150.0}, instant=True))
    put("Liabilities", "USD", _series({2021: 70.0, 2022: 75.0, 2023: 80.0, 2024: 85.0}, instant=True))
    put("LiabilitiesAndStockholdersEquity", "USD", _series({2021: 120.0, 2022: 130.0, 2023: 140.0, 2024: 150.0}, instant=True))
    dei = {"EntityCommonStockSharesOutstanding": {"units": {"shares": [
        {"end": "2025-02-01", "val": 20.0, "accn": ACC["K24"][0], "fy": 2024, "fp": "FY", "form": "10-K", "filed": ACC["K24"][1]}]}}}
    return {"cik": 1, "entityName": "Test Corp (synthetic)", "facts": {"us-gaap": g, "dei": dei}}


def build_submissions() -> dict:
    forms, dates, accns, rdates, docs = [], [], [], [], []
    for k, (a, f, fy) in ACC.items():
        forms.append("10-K"); dates.append(f); accns.append(a); rdates.append(f"{fy}-12-31"); docs.append(f"tst-{fy}1231.htm")
    return {"cik": "1", "name": "Test Corp (synthetic)", "sic": "9999", "sicDescription": "Synthetic test industry",
            "tickers": ["TST"], "exchanges": ["TEST"], "fiscalYearEnd": "1231", "stateOfIncorporation": "XX", "category": "test",
            "filings": {"recent": {"form": forms, "filingDate": dates, "accessionNumber": accns, "reportDate": rdates, "primaryDocument": docs}}}


def build_yahoo_chart(price=30.0) -> dict:
    """Daily closes on a few dates (epoch seconds at 16:00 New York), split 2:1 on 2023-06-01."""
    import datetime
    from zoneinfo import ZoneInfo
    ny = ZoneInfo("America/New_York")
    days = ["2022-02-15", "2023-02-15", "2024-02-15", "2025-02-14", "2025-06-02"]
    closes = [10.0, 12.0, 14.0, 20.0, price]
    ts = [int(datetime.datetime.fromisoformat(d + "T16:00:00").replace(tzinfo=ny).timestamp()) for d in days]
    split_ts = int(datetime.datetime.fromisoformat("2023-06-01T09:30:00").replace(tzinfo=ny).timestamp())
    return {"chart": {"result": [{"meta": {"currency": "USD", "symbol": "TST", "exchangeName": "TST", "fullExchangeName": "Test Exchange",
                                           "exchangeTimezoneName": "America/New_York", "regularMarketPrice": price, "regularMarketTime": ts[-1]},
                                  "timestamp": ts, "events": {"splits": {str(split_ts): {"date": split_ts, "numerator": 2.0, "denominator": 1.0, "splitRatio": "2:1"}}},
                                  "indicators": {"quote": [{"close": closes}]}}], "error": None}}


FRED_CSV = b"observation_date,DGS10\n2025-05-29,4.00\n2025-05-30,\n"


def as_bytes(obj) -> bytes:
    return json.dumps(obj).encode()

# Synthetic US Treasury par-yield CSV (same header as the real file); 10 Yr = 4.00 on 2025-05-29,
# a later row (2025-06-02) that must NOT be used for as_of 2025-06-01, and a blank cell.
_TSY_HDR = 'Date,"1 Mo","1.5 Month","2 Mo","3 Mo","4 Mo","6 Mo","1 Yr","2 Yr","3 Yr","5 Yr","7 Yr","10 Yr","20 Yr","30 Yr"\n'
TREASURY_CSV = (_TSY_HDR
                + "06/02/2025,4.30,4.30,4.30,4.30,4.30,4.30,4.10,3.90,3.85,3.95,4.10,4.45,4.90,4.95\n"
                + "05/30/2025,4.30,,4.30,4.30,4.30,4.30,4.10,3.90,3.85,3.95,4.10,,4.90,4.95\n"
                + "05/29/2025,4.30,4.30,4.30,4.30,4.30,4.30,4.10,3.90,3.85,3.95,4.10,4.00,4.90,4.95\n").encode()
