"""Render a research run as a source-linked Markdown report. Numbers appear only
as rendered tool-output values, each followed by a [T#] reference; evidence is
cited as [E#]. The body passes agent.citations.lint (tested)."""
from ..citations import lint
from .claims import CLAIM_TYPES
from .tools import ToolRegistry

ROLE_TITLES = {"fundamental_analyst": "Fundamental Analyst", "red_team": "Red Team", "risk_manager": "Risk Manager",
               "forecast_auditor": "Forecast Auditor", "coordinator": "Coordinator", "macro_analyst": "Macro Analyst",
               "quant_analyst": "Quantitative Analyst", "technical_analyst": "Technical Analyst",
               "geopolitical_analyst": "Geopolitical Analyst", "news_verifier": "News Verification",
               "portfolio_analyst": "Portfolio Analyst", "executive_synthesis": "Executive Synthesis",
               "challenger": "Challenger", "risk_officer": "Risk Officer"}


def _series_rows(value):
    if isinstance(value, list) and value and all(isinstance(r, dict) for r in value):
        return value
    return None


def fmt_series(value) -> str | None:
    """One line for a path of session points. The full path is not printed."""
    rows = _series_rows(value)
    if rows is None:
        return None

    def sess(row):
        return str(row.get("session") or row.get("date") or "")[:10]

    def num(row):
        for key in ("close", "value", "level"):
            raw = row.get(key)
            if isinstance(raw, (int, float)) and not isinstance(raw, bool):
                return raw
        return None

    first = next((sess(r) for r in rows if sess(r)), "")
    last = rows[-1]
    last_s = sess(last)
    last_n = num(last)
    parts = [f"{len(rows)} points"]
    if first and last_s:
        parts.append(f"from {first} to {last_s}")
    if last_n is not None:
        parts.append(f"last {last_n:g}")
    return ", ".join(parts)


def fmt(o) -> str:
    v, u = o.value, o.unit
    series = fmt_series(v)
    if series is not None:
        return series
    if v is None:
        return "n/a"
    if u.endswith("_per_EUR"):
        return f"{v:.4f} {u.split('_')[0]} per EUR"
    if u == "USD" or u.startswith("USD") and "share" not in u:
        return f"USD {v / 1e9:,.2f}bn" if abs(v) >= 1e8 else f"USD {v:,.2f}"
    if "/share" in u:
        return f"{u.split('/')[0]} {v:,.2f}/share"
    if u == "shares":
        return f"{v / 1e9:,.3f}bn shares" if v >= 1e8 else f"{v:,.0f} shares"
    if u in ("decimal_pa",):
        return f"{v * 100:.2f}%"
    if u == "ratio":
        return f"{v:.1f}x" if o.output_id.split(":")[-1] in ("pe", "pe_hist_median", "p_fcf", "p_fcf_hist_median") else f"{v * 100:.1f}%"
    if u == "count":
        return f"{int(v)}"
    if u == "decimal_pa_change":
        return f"{v * 10000:+.0f} bp"
    if u == "ratio_change":
        return f"{v * 100:+.2f}%"
    if u.endswith("_per_EUR"):
        return f"{v:.4f} {u.split('_')[0]} per EUR"
    if u == "rank":
        return f"rank {int(v)}"
    if u == "score":
        return f"{v:.3f}"
    return f"{v}"


class RefState:
    """Shared reference allocator so several report sections can cite the same [T#]/[E#] numbering."""

    def __init__(self):
        self.refs, self.by = {}, {}

    def ref(self, kind, oid, desc):
        if oid in self.by:
            return self.by[oid]
        p = "T" if kind == "tool" else "E"
        n = sum(1 for k in self.refs if k.startswith(f"[{p}")) + 1
        lab = f"[{p}{n}]"
        self.refs[lab] = {"id": oid, "description": desc}
        self.by[oid] = lab
        return lab

    def tool(self, t):
        return self.ref("tool", t.output_id, t.label + (' | formula: ' + str(t.meta.get('formula')) if t.meta.get('formula') else '')
                        + ' | inputs: ' + ', '.join(map(str, t.inputs)) + ' | sources: ' + ', '.join(t.sources))


def cited(o, st: RefState) -> str:
    """Label and value with a reference after every number that the lint would see.

    A series is the summary from `fmt`, not the session list. Horizon tokens such as
    5d and 3m stay in the label; H.15 is cited.
    """
    from ..citations import cite_numbers
    ref = st.tool(o)
    body = cite_numbers(f"{o.label}: {fmt(o)}", ref)
    if ref not in body:
        body = f"{body} {ref}"
    return body


def render(run: dict, bundle: dict, state: "RefState | None" = None, appendix: bool = True, level: int = 1) -> tuple[str, dict]:
    from .context import tools_for
    reg = tools_for(bundle)
    st = state or RefState()
    refs, by = st.refs, st.by

    def ref(kind, oid, desc):
        return st.ref(kind, oid, desc)

    L = [f"# Agent research run: {run['ticker']}", "",
         f"**Question:** {run['question']}", "",
         f"- As of `{run['as_of']}`; information cutoff `{run['information_cutoff']}`; provider `{run['provider']}`; status `{run['status']}`.",
         "- **Not investment advice.** Research aid only; the owner makes every decision. Agent statements are labelled by claim type; "
         "interpretations are not facts.", ""]
    L += ["## Agent outputs", ""]
    for o in run["outputs"]:
        L.append(f"### {ROLE_TITLES.get(o['role'], o['role'])} — `{o['status']}`")
        pv = o.get("provenance") or {}
        if pv:
            L.append(f"- Produced by `{pv.get('provider')}`, model `{pv.get('model')}`, at `{pv.get('produced_at_lisbon', pv.get('produced_at', 'n/a'))}`.")
        if o["status"] == "abstain":
            L.append(f"- **Abstained:** `{o.get('abstention_reason')}`. Detail: `{(o.get('abstention_detail') or '').replace('`', "'")}`")
        for c in o.get("claims", []):
            vals = []
            for v in c["value_refs"]:
                t = reg.outputs[v]
                vals.append(cited(t, st))
            srcs = [ref("evidence" if s.startswith("E:") else "tool", s, s) for s in c["source_refs"]]
            line = f"- `{c['claim_id']}` *{c['claim_type']}* ({c['confidence']}): {c['statement']}"
            if vals:
                line += " Values: " + "; ".join(vals) + "."
            if srcs:
                line += " Sources: " + " ".join(srcs) + "."
            if c["derived_from"]:
                line += " Derived from: " + ", ".join(f"`{d}`" for d in c["derived_from"]) + "."
            if c.get("contradicts"):
                line += " **Contradicts:** " + ", ".join(f"`{d}`" for d in c["contradicts"]) + "."
            if c.get("unknown_reason"):
                line += f" Unknown because: {c['unknown_reason']}"
            L.append(line)
        for x in o.get("conflicts_surfaced", []) or []:
            L.append(f"- Conflict `{x['claim_a']}` vs `{x['claim_b']}`: **{x['resolution']}**. {x.get('note', '')}")
        if o.get("forecast_decision"):
            fd = o["forecast_decision"]
            L.append(f"- Forecast decision: **{fd.get('decision')}**. " + "; ".join(fd.get("reasons", [])) + ".")
            for it in fd.get("items", []) or []:
                L.append(f"  - `{it.get('key')}`: **{it.get('decision')}**. " + "; ".join(it.get("reasons", []) or []))
        L.append("")
    L += ["## Conflicts (all recorded contradictions)", ""]
    L += [f"- `{c['claim']}` ({c['role']}) contradicts `{c['contradicts']}`" for c in run["conflicts"]] or ["- None recorded."]
    L += ["", "## Abstentions", ""]
    L += [f"- {ROLE_TITLES.get(a['role'], a['role'])}: `{a['reason']}`. Detail: `{(a['detail'] or '').replace('`', "'")}`" for a in run["abstentions"]] or ["- None."]
    g = run["forecast_gate"]
    L += ["", "## Forecast gate (deterministic)", "", f"- Decision: **{g['decision']}**."]
    L += [f"- {r}" for r in g["reasons"]]
    L += ["", "## Evidence excluded from agents", ""]
    exc = {}
    for s in run["steps"]:
        for x in s["excluded"]:
            exc.setdefault((x["id"], x["reason"], x.get("source_id")), set()).add(s["role"])
    L += [f"- `{k[0]}`: `{k[1]}`{' (' + k[2] + ')' if k[2] else ''}, for {', '.join(sorted(v))}" for k, v in sorted(exc.items())] or ["- None."]
    d = run.get("dependencies") or {}
    if d:
        L += ["", "## Dependencies and evidence correlation", "", f"- {d['independence_note']}",
              f"- Data sources behind accepted claims: {', '.join(f'`{s}`' for s in d['distinct_data_sources'])}.", "",
              "| Agent pair | Shared evidence items | Overlap (Jaccard) |", "|---|---|---|"]
        for p in d["pairwise_overlap"]:
            L.append(f"| {ROLE_TITLES.get(p['a'], p['a'])} / {ROLE_TITLES.get(p['b'], p['b'])} | `{p['shared']}` | `{p['jaccard']}` |")
    if appendix:
        L += appendix_lines(st)
    if level > 1:
        L = [("#" * (level - 1) + x) if x.startswith("#") else x for x in L]
    md = "\n".join(L) + "\n"
    return md, refs


def appendix_lines(st: "RefState") -> list:
    L = ["", "## Appendix A: references", ""]
    for k, v in st.refs.items():
        L.append(f"- {k} `{v['id']}`: {v['description']}")
    L += ["", "## Appendix B: claim types", ""] + [f"- `{k}`: {v}" for k, v in CLAIM_TYPES.items()]
    return L


def check(md: str, refs: dict) -> list[str]:
    return lint(md, refs)
