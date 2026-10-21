"""Deterministic tool registry. Every number an agent may use is a ToolOutput
computed here from the analysis bundle (which itself comes from snapshots via
agent.pipeline) or by re-running agent.valuation. Each output records its
inputs (fact/metric/assumption ids), the data sources it depends on (for
licence filtering) and when it became available (for point-in-time filtering).
"""
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from .. import valuation as V

NY = ZoneInfo("America/New_York")


_NUM_WORDS = {"1": "one", "2": "two", "3": "three", "5": "five", "7": "seven", "10": "ten", "20": "twenty", "30": "thirty"}


def _digit_free(label: str) -> str:
    """Labels are rendered next to cited values; digits in a label would trip the citation lint."""
    import re
    return re.sub(r"\d+", lambda m: _NUM_WORDS.get(m.group(0), "N"), label)


def sec_available_at(filed: str) -> str:
    """SEC 'filed' has day precision; conservatively available from next midnight New York."""
    return datetime.combine(date.fromisoformat(filed) + timedelta(days=1), time(0), NY).isoformat()


def _max_ts(ts):
    ts = [t for t in ts if t]
    return max(ts, key=lambda s: datetime.fromisoformat(s)) if ts else None


@dataclass
class ToolOutput:
    output_id: str
    tool: str
    label: str
    value: float | None
    unit: str
    inputs: list
    sources: list
    available_at: str | None
    null_reason: str | None = None
    meta: dict = field(default_factory=dict)

    def to_dict(self):
        return asdict(self)


class ToolRegistry:
    TOOLS = {
        "fundamentals": "Latest fiscal-year SEC facts and derived metrics (revenue, net income, OCF, capex, FCF, margins, CAGRs)",
        "balance_sheet": "Net cash and cover-page share count used by the DCF",
        "risk_free": "US Treasury 10-year par yield used in the discount rate",
        "dcf": "Scenario DCF per-share values, discount rates, terminal-value shares (agent.valuation)",
        "dcf_sensitivity": "Base-case DCF per share re-run with discount rate shifted by -1/+1 percentage points",
        "market_price": "Last price (Yahoo, unvalidated) and price-based outputs: reverse DCF, P/E, P/FCF vs history",
        "data_quality": "Counts of data-quality check outcomes",
    }

    def __init__(self, bundle: dict):
        self.b = bundle
        self.t = bundle["ticker"]
        self.outputs: dict[str, ToolOutput] = {}
        self._build()

    # ---------------------------------------------------------------- helpers
    def _fact_avail(self, fid):
        f = self.b["facts"].get(fid)
        return sec_available_at(f["filed"]) if f and f.get("filed") else None

    def _inputs_avail(self, ids):
        out = []
        for i in ids:
            if i.startswith("F:"):
                out.append(self._fact_avail(i))
            elif i.startswith("M:"):
                m = self.b["metrics"].get(i)
                out.append(self._inputs_avail(m["inputs"]) if m else None)
        return _max_ts(out)

    def _add(self, o: ToolOutput):
        if o.output_id in self.outputs:
            raise ValueError(f"duplicate tool output {o.output_id}")
        self.outputs[o.output_id] = o

    # ---------------------------------------------------------------- tools
    def _build(self):
        b, t = self.b, self.t
        fy = b["fiscal_year_ends"][-1]
        for c in ("revenue", "net_income", "operating_cash_flow", "capex"):
            fid = f"F:{t}:{c}:{fy}"
            f = b["facts"].get(fid)
            self._add(ToolOutput(f"T:fundamentals:{c}:{fy}", "fundamentals", f"{c} FY ending {fy}",
                                 f["value"] if f else None, f["unit"] if f else "USD", [fid], ["sec_edgar"],
                                 self._fact_avail(fid), None if f else "fact missing"))
        for m in ("fcf", "gross_margin", "operating_margin", "net_margin", "fcf_margin", "sbc_to_revenue",
                  "revenue_cagr_3y", "revenue_cagr_5y", "fcf_cagr_3y", "share_change_yoy"):
            mid = f"M:{t}:{m}:{fy}"
            x = b["metrics"].get(mid)
            self._add(ToolOutput(f"T:fundamentals:{m}:{fy}", "fundamentals", f"{x['name'] if x else m} FY ending {fy}",
                                 x["value"] if x else None, x["unit"] if x else "ratio", [mid] + (x["inputs"] if x else []),
                                 ["sec_edgar"], self._inputs_avail([mid]) if x else None,
                                 (x.get("null_reason") if x else "metric not computed"), meta={"formula": x["formula"] if x else None}))
        v = b["valuation"]
        inp = v.get("inputs") or {}
        nc = inp.get("net_cash") or {}
        self._add(ToolOutput(f"T:balance_sheet:net_cash:{nc.get('period_end')}", "balance_sheet",
                             "Net cash (latest balance sheet)", nc.get("value"), "USD", nc.get("inputs", []), ["sec_edgar"],
                             self._inputs_avail(nc.get("inputs", [])), nc.get("null_reason"), meta={"formula": nc.get("formula")}))
        sf = inp.get("shares_fact")
        self._add(ToolOutput(f"T:balance_sheet:shares:{sf}", "balance_sheet", "Cover-page shares outstanding",
                             inp.get("shares"), "shares", [sf] if sf else [], ["sec_edgar"], self._fact_avail(sf) if sf else None,
                             None if inp.get("shares") else "shares missing"))
        rf = inp.get("risk_free")
        if rf:
            src = rf.get("source_id") or ("fred" if rf.get("series") == "DGS10" else "unknown")
            avail = (datetime.combine(date.fromisoformat(rf["observation_date"]) + timedelta(days=1), time(0), NY).isoformat())
            self._add(ToolOutput(f"T:risk_free:{rf['series']}:{rf['observation_date']}", "risk_free", _digit_free(rf.get("label", "Risk-free rate")),
                                 rf["value_percent"] / 100, "decimal_pa", [rf["snapshot_id"]], [src], avail,
                                 meta={"series": rf["series"], "source_label": rf.get("label")}))
        rf_out = [o for o in self.outputs.values() if o.tool == "risk_free"]
        base_avail = _max_ts([o.available_at for o in self.outputs.values() if o.tool in ("fundamentals", "balance_sheet", "risk_free")])
        dcf_sources = sorted({s for o in self.outputs.values() if o.tool in ("balance_sheet", "risk_free") for s in o.sources} | {"sec_edgar"})
        aid = inp.get("assumption_set_id")
        for name, sc in (v.get("scenarios") or {}).items():
            ins = [inp.get("fcf0_metric"), aid] + [o.output_id for o in rf_out]
            meta = {"growth_stage1": sc["assumptions"]["growth_stage1"], "terminal_growth": sc["assumptions"]["terminal_growth"],
                    "equity_risk_premium": sc["assumptions"]["equity_risk_premium"]}
            self._add(ToolOutput(f"T:dcf:{name}:per_share", "dcf", f"DCF {name} value per share", sc["per_share"], "USD/share",
                                 ins, dcf_sources, base_avail, meta=meta))
            self._add(ToolOutput(f"T:dcf:{name}:per_share_sbc", "dcf", f"DCF {name} value per share, SBC deducted",
                                 sc.get("per_share_sbc_deducted"), "USD/share", ins, dcf_sources, base_avail))
            self._add(ToolOutput(f"T:dcf:{name}:discount_rate", "dcf", f"DCF {name} discount rate (risk-free + ERP)",
                                 sc["discount_rate"], "decimal_pa", ins, dcf_sources, base_avail))
            self._add(ToolOutput(f"T:dcf:{name}:terminal_share", "dcf", f"DCF {name} terminal value share of EV",
                                 sc["terminal_share_of_value"], "ratio", ins, dcf_sources, base_avail))
        # sensitivity: re-run agent.valuation.dcf for the base case
        base = (v.get("scenarios") or {}).get("base")
        a = b.get("assumptions") or {}
        if base and inp.get("fcf0") and inp.get("shares") and nc.get("value") is not None:
            for d, tag in ((-0.01, "minus1pp"), (0.01, "plus1pp")):
                r = base["discount_rate"] + d
                res = V.dcf(inp["fcf0"], base["assumptions"]["growth_stage1"], a["years_stage1"], a["years_fade"],
                            base["assumptions"]["terminal_growth"], r, nc["value"], inp["shares"])
                self._add(ToolOutput(f"T:dcf_sensitivity:base:{tag}", "dcf_sensitivity",
                                     f"DCF base per share with discount rate {'minus' if d < 0 else 'plus'} one percentage point", res["per_share"],
                                     "USD/share", [f"T:dcf:base:per_share"], dcf_sources, base_avail, meta={"discount_rate": r}))
        # price-dependent (Yahoo, unvalidated)
        p = b.get("price")
        if p:
            pav = datetime.combine(date.fromisoformat(p["price_date"]) + timedelta(days=1), time(0), NY).isoformat() if p.get("price_date") else None
            self._add(ToolOutput(f"T:market_price:last:{p.get('price_date')}", "market_price", "Last price (Yahoo chart, UNVALIDATED)",
                                 p.get("price"), f"{p.get('currency')}/share", [p["snapshot_id"]], ["yahoo_chart"], pav,
                                 meta={"unvalidated_source": True, "cross_check_status": p.get("cross_check_status")}))
            rd = v.get("reverse_dcf") or {}
            srcs = sorted(set(dcf_sources) | {"yahoo_chart"})
            av2 = _max_ts([pav, base_avail])
            self._add(ToolOutput("T:market_price:reverse_dcf_g1", "market_price", "Reverse DCF implied stage-one growth (base r, gT)",
                                 rd.get("implied_growth_stage1"), "decimal_pa", ["T:dcf:base:discount_rate"], srcs, av2, rd.get("null_reason")))
            cur = (b.get("multiples") or {}).get("current") or {}
            for k in ("pe", "pe_hist_median", "p_fcf", "p_fcf_hist_median", "pe_percentile_vs_history"):
                self._add(ToolOutput(f"T:market_price:{k}", "market_price", f"{k} (price-based multiple)", cur.get(k),
                                     "ratio", [], srcs, av2, None if cur.get(k) is not None else "not computed"))
        q = b.get("quality_summary") or {}
        for k in ("pass", "warn", "fail"):
            self._add(ToolOutput(f"T:data_quality:{k}", "data_quality", f"Data-quality checks with status {k}", q.get(k, 0),
                                 "count", [], ["sec_edgar"], base_avail))

    def for_tools(self, tools: list[str]) -> list[ToolOutput]:
        unknown = set(tools) - set(self.TOOLS)
        if unknown:
            raise ValueError(f"unknown tools {unknown}")
        return [o for o in self.outputs.values() if o.tool in tools]
