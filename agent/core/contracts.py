"""Data-source contracts with licence controls enforced in code.

Each source the system may touch has a SourceContract. Permission fields are
tri-state: True (terms read and permit), False (terms read and forbid), None
(terms not read / not addressed -> treated as NOT permitted unless a caller
explicitly accepts the risk with a recorded reason, see `require`).

Enforcement points (tested):
  * SnapshotStore.fetch_and_store refuses to write bytes for a source whose
    allowed_storage is not True (None needs an explicit override reason which
    is written to the manifest entry).
  * The publication exporter excludes raw data of any source whose
    allowed_redistribution is not True.
  * `require(source_id, "ai_use")` is called before data enters any LLM step
    (no LLM step exists yet; the gate exists so one cannot be added silently).
Contract values are documentation of terms as READ ON A DATE, not legal advice.
"""
from dataclasses import dataclass, field, asdict


class LicenceError(Exception):
    pass


PERMISSIONS = ("allowed_storage", "allowed_redistribution", "allowed_ai_use")


@dataclass(frozen=True)
class SourceContract:
    source_id: str
    name: str
    asset_classes: tuple
    terms_url: str | None
    terms_status: str              # read | partially_read | not_read
    terms_checked_on: str | None   # ISO date (Europe/Lisbon)
    allowed_storage: bool | None
    allowed_redistribution: bool | None
    allowed_ai_use: bool | None
    attribution: str | None = None
    notes: str = ""
    fields: dict = field(default_factory=dict)   # field -> {unit, currency, frequency}
    timestamps: dict = field(default_factory=dict)  # how observation/publication/effective times are derived

    def to_dict(self):
        return asdict(self)


CONTRACTS: dict[str, SourceContract] = {}


def register(c: SourceContract) -> SourceContract:
    if c.source_id in CONTRACTS:
        raise ValueError(f"duplicate contract {c.source_id}")
    CONTRACTS[c.source_id] = c
    return c


def get(source_id: str) -> SourceContract:
    try:
        return CONTRACTS[source_id]
    except KeyError:
        raise LicenceError(f"no contract for source {source_id!r}: unknown sources are refused") from None


def require(source_id: str, permission: str, override_reason: str | None = None) -> dict:
    """Return a decision record or raise LicenceError.
    True -> allowed. False -> always refused. None -> refused unless override_reason."""
    if permission not in ("storage", "redistribution", "ai_use"):
        raise ValueError(permission)
    c = get(source_id)
    v = getattr(c, f"allowed_{permission}")
    if v is True:
        return {"source_id": source_id, "permission": permission, "decision": "allowed", "basis": c.terms_status}
    if v is False:
        raise LicenceError(f"{source_id}: {permission} forbidden by terms ({c.terms_url}, checked {c.terms_checked_on})")
    if override_reason:
        return {"source_id": source_id, "permission": permission, "decision": "allowed_terms_unverified",
                "override_reason": override_reason, "basis": c.terms_status}
    raise LicenceError(f"{source_id}: {permission} not verified (terms {c.terms_status}); refused without explicit override")


def source_id_for_key(source_key: str) -> str:
    """Map a snapshot source_key (e.g. 'sec_companyfacts:CIK…', 'fred:DGS10') to a contract id."""
    prefix = source_key.split(":", 1)[0]
    return {"sec_companyfacts": "sec_edgar", "sec_submissions": "sec_edgar", "sec_tickers": "sec_edgar",
            "fred": "fred", "yahoo_chart": "yahoo_chart", "stooq": "stooq", "nasdaq": "nasdaq",
            "us_treasury_par_yield": "us_treasury", "ecb_eurofxref": "ecb_eurofxref",
            "filings_xbrl_org": "filings_xbrl_org"}.get(prefix, prefix)


# ------------------------------------------------------------------ registry
register(SourceContract(
    "sec_edgar", "SEC EDGAR (data.sec.gov companyfacts/submissions)", ("equity",),
    "https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data", "read", "2026-10-19",
    True, True, True, attribution="Source: U.S. SEC EDGAR",
    notes="US-government data; declared User-Agent required; <=10 requests/s.",
    fields={"xbrl_fact": {"unit": "per fact (USD, shares, USD/shares)", "currency": "per fact", "frequency": "per filing"}},
    timestamps={"observation": "fact period end", "publication": "filing 'filed' date", "effective": "period end"}))
register(SourceContract(
    "us_treasury", "US Treasury daily par yield curve rates (CSV)", ("govt_bond", "cash"),
    "https://catalog.data.gov/dataset/interest-rate-statistics-daily-treasury-yield-curve-rates", "read", "2026-10-19",
    True, True, True, attribution="Source: U.S. Department of the Treasury (no endorsement implied)",
    notes="data.gov catalogue lists licence CC0 / public domain. Treasury names/marks must not imply endorsement.",
    fields={"par_yield": {"unit": "percent per annum (bond-equivalent)", "currency": "USD", "frequency": "daily (US business days)"}},
    timestamps={"observation": "row date (market close)", "publication": "not stated per row; conservatively the next calendar day 00:00 New York",
                "effective": "row date"}))
register(SourceContract(
    "ecb_eurofxref", "ECB euro foreign exchange reference rates (eurofxref XML)", ("fx",),
    "https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html",
    "partially_read", "2026-10-19",
    True, True, None, attribution="Source: European Central Bank",
    notes="ECB pages state reproduction is permitted with source acknowledged; rates are for information only, "
          "use for transactions strongly discouraged. AI use not addressed -> None.",
    fields={"fx_reference": {"unit": "quote currency per 1 EUR", "currency": "quote", "frequency": "daily (TARGET days)"}},
    timestamps={"observation": "rate date, concertation ~14:10 CET", "publication": "rate date ~16:00 CET", "effective": "rate date"}))
register(SourceContract(
    "filings_xbrl_org", "filings.xbrl.org (ESEF/UKSEF index, xBRL-JSON)", ("equity",),
    "https://filings.xbrl.org/about", "read", "2026-10-19", True, True, True,
    notes="Site states no restrictions on use at present; underlying filings belong to issuers. Coverage incomplete."))
register(SourceContract(
    "fred", "FRED (St. Louis Fed)", ("govt_bond", "macro"),
    "https://fred.stlouisfed.org/legal/", "read", "2026-10-19", False, False, False,
    notes="Terms forbid storing/caching/archiving FRED content and use in connection with AI/ML systems. "
          "Legacy snapshots from 2026-10-19 remain in local git history pending Tiago's decision (ADR-0001). "
          "No new code path fetches FRED."))
register(SourceContract(
    "yahoo_chart", "Yahoo Finance chart endpoint (unofficial)", ("equity", "etf", "index", "fx", "commodity", "crypto"),
    "https://legal.yahoo.com/us/en/yahoo/terms/otos/index.html", "not_read", None, None, False, None,
    notes="Undocumented endpoint, unvalidated. Redistribution set False conservatively (consumer terms typically "
          "forbid it; not read). Storage needs explicit override reason."))
register(SourceContract("stooq", "Stooq CSV", ("equity", "index", "fx", "commodity"), None, "not_read", None, None, False, None,
                        notes="Serves a JavaScript bot challenge; not circumvented."))
register(SourceContract("nasdaq", "Nasdaq api.nasdaq.com", ("equity",), None, "not_read", None, None, False, None,
                        notes="Timed out with an honest User-Agent."))
register(SourceContract("kraken_public", "Kraken public REST market data", ("crypto",),
                        "https://www.kraken.com/legal/global-terms", "not_read", None, None, None, None,
                        notes="Public unauthenticated endpoints documented; no data licence found in search; terms not read. "
                              "No adapter fetches it."))
register(SourceContract("synthetic", "Synthetic data generated in tests", ("equity", "etf", "index", "govt_bond", "corp_bond", "fx",
                                                                          "commodity", "crypto", "cash"),
                        None, "read", None, True, True, True, notes="Generated locally; no third-party rights."))
