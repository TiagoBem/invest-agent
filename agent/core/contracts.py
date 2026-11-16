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
from dataclasses import dataclass, field, asdict, replace
from datetime import datetime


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
    # Per-source/per-series terms record (owner decision 2, 20 Oct): licence, attribution, origin, publication and
    # observation dates, revisions/vintages, permitted use incl. AI use (with basis), storage policy, series scope.
    terms_detail: dict = field(default_factory=dict)
    # Dated permission changes: ({"effective_from": ISO-with-tz, "before": {field: old value, ...}, "basis": str}, ...).
    # `view(source_id, at)` restores the "before" values for any cutoff earlier than effective_from, so packets built
    # for an earlier cutoff (replays) see exactly the terms that applied then.
    changes: tuple = ()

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


def view(source_id: str, at: str | None = None) -> SourceContract:
    """The contract as it applied at `at` (ISO timestamp with tz). None -> current terms."""
    c = get(source_id)
    if at is None:
        return c
    t = datetime.fromisoformat(at)
    for ch in sorted(c.changes, key=lambda x: x["effective_from"], reverse=True):
        if t < datetime.fromisoformat(ch["effective_from"]):
            c = replace(c, **ch["before"])
    return c


def require(source_id: str, permission: str, override_reason: str | None = None, at: str | None = None) -> dict:
    """Return a decision record or raise LicenceError.
    True -> allowed. False -> always refused. None -> refused unless override_reason.
    `at`: evaluate the terms that applied at that cutoff (see `view`)."""
    if permission not in ("storage", "redistribution", "ai_use"):
        raise ValueError(permission)
    c = view(source_id, at)
    v = getattr(c, f"allowed_{permission}")
    if v is True:
        return {"source_id": source_id, "permission": permission, "decision": "allowed", "basis": c.terms_status}
    if v is False:
        raise LicenceError(f"{source_id}: {permission} forbidden by terms ({c.terms_url}, checked {c.terms_checked_on})")
    if override_reason:
        return {"source_id": source_id, "permission": permission, "decision": "allowed_terms_unverified",
                "override_reason": override_reason, "basis": c.terms_status}
    raise LicenceError(f"{source_id}: {permission} not verified (terms {c.terms_status}); refused without explicit override")


# Sources whose values may be used as forecast OUTCOMES: terms allow storage AND the data were checked
# against an independent reference or are the official primary publisher. Yahoo/Stooq/Nasdaq are not.
VALIDATED_OUTCOME_SOURCES = {"sec_edgar", "us_treasury", "ecb_eurofxref", "synthetic"}


def outcome_source_ok(source_id: str | None) -> bool:
    if not source_id or source_id not in VALIDATED_OUTCOME_SOURCES:
        return False
    try:
        return get(source_id).allowed_storage is True
    except LicenceError:
        return False


def source_id_for_key(source_key: str) -> str:
    """Map a snapshot source_key (e.g. 'sec_companyfacts:CIK…', 'fred:DGS10') to a contract id."""
    prefix = source_key.split(":", 1)[0]
    return {"sec_companyfacts": "sec_edgar", "sec_submissions": "sec_edgar", "sec_tickers": "sec_edgar", "sec_frames": "sec_edgar",
            "fred": "fred", "yahoo_chart": "yahoo_chart", "stooq": "stooq", "nasdaq": "nasdaq",
            "us_treasury_par_yield": "us_treasury", "ecb_eurofxref": "ecb_eurofxref",
            "filings_xbrl_org": "filings_xbrl_org", "sec_efts": "sec_edgar", "gdelt_doc": "gdelt",
            "alpha_vantage": "alpha_vantage", "nyfed_markets": "nyfed_markets"}.get(prefix, prefix)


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
    "https://www.ecb.europa.eu/stats/ecb_statistics/governance_and_quality_framework/html/usage_policy.en.html",
    "read", "2026-10-20",
    True, True, True, attribution="Source: ECB statistics (European Central Bank)",
    notes="ESCB statistics reuse policy: 'All publicly available ESCB statistics may be reused free of charge on the "
          "condition that the source is quoted ... and that the statistics (including metadata) are not modified', "
          "'irrespective of any subsequent commercial or non-commercial use'; not for third-party data. Reference rates "
          "are for information only. AI processing is a reuse without purpose restriction -> allowed (decision 20 Oct, "
          "t10u owner decision 2); published figures are shown unmodified and derived values are labelled as derived.",
    fields={"fx_reference": {"unit": "quote currency per 1 EUR", "currency": "quote", "frequency": "daily (TARGET days)"}},
    timestamps={"observation": "rate date, concertation ~14:10 CET", "publication": "rate date ~16:00 CET", "effective": "rate date"},
    terms_detail={
        "licence": "ESCB policy on the reuse of ESCB statistics (free reuse, any purpose)",
        "attribution": "quote the source, e.g. 'Source: ECB statistics.'",
        "origin": "ECB daily concertation of central banks; eurofxref-hist.xml / eurofxref-hist-90d.xml",
        "publication_date": "rate date around 16:00 CET (stored retrieved_at is the conservative availability time)",
        "observation_date": "rate date",
        "revisions_vintages": "reference rates are not revised; each fetch is pinned as a content-addressed snapshot",
        "permitted_use": "storage, private research, AI-model inference, historical evaluation: allowed (no purpose restriction)",
        "ai_use_basis": "policy text read 2026-10-20 ~20:40 Lisbon; AI use not named explicitly but reuse is unrestricted by purpose",
        "storage_policy": "pinned snapshots kept indefinitely; figures not modified",
        "series_scope": "EXR daily reference rates of the ~30 eurofxref currencies; no third-party series",
    },
    changes=({"effective_from": "2026-10-20T20:45:00+01:00", "basis": "ESCB reuse policy read; owner decision 2 (t10u)",
              "before": {"allowed_ai_use": None, "terms_status": "partially_read", "attribution": "Source: European Central Bank",
                         "terms_url": "https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html",
                         "notes": "ECB pages state reproduction is permitted with source acknowledged; rates are for information only, "
                                  "use for transactions strongly discouraged. AI use not addressed -> None."}},)))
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
                        "https://docs.kraken.com/exchange/guides/general/historical-data", "partially_read", "2026-10-20", None, None, None,
                        notes="Public unauthenticated OHLC/Ticker endpoints documented (reachable 2026-10-20, HTTP 200). No data "
                              "licence for storage, redistribution or AI use found. No adapter fetches it."))
# ---- Macro / official sources. Terms re-checked 20 Oct ~20:40 Lisbon under owner decision 2 (t10u): integrate only
# after verifying terms per source AND per series; licence incompatible or materially uncertain -> not used.
# No adapter fetches eurostat, world_bank, bis, oecd or imf yet (contracts and decisions only).
_TD_KEYS = ("licence", "attribution", "origin", "publication_date", "observation_date", "revisions_vintages",
            "permitted_use", "ai_use_basis", "storage_policy", "series_scope", "decision")
register(SourceContract("eurostat", "Eurostat dissemination API", ("macro",),
                        "https://ec.europa.eu/eurostat/help/copyright-notice", "read", "2026-10-20", True, True, True,
                        attribution="Source: Eurostat",
                        notes="Reuse of statistical data and metadata for commercial or non-commercial purposes is authorised "
                              "provided the source is acknowledged and modifications are stated (Decision 2011/833/EU). "
                              "Exceptions: data on non-EU/EFTA/candidate countries (no commercial reuse; non-commercial OK), "
                              "some CH/LI/AT trade data, third-party data. Page text read via search index (direct fetch timed out).",
                        terms_detail={
                            "licence": "Eurostat copyright notice / Commission Decision 2011/833/EU (editorial content CC BY 4.0)",
                            "attribution": "'Source: Eurostat' + dataset code; state any modification",
                            "origin": "Eurostat dissemination API (JSON-stat / SDMX)",
                            "publication_date": "dataset 'updated' timestamp; release calendar for euro-indicators",
                            "observation_date": "time period of the observation (month/quarter)",
                            "revisions_vintages": "series are revised; every fetch must be pinned as a vintage (snapshot) and "
                                                  "point-in-time use must use the vintage available at the cutoff",
                            "permitted_use": "storage, private research, AI inference, historical evaluation: allowed (no purpose restriction)",
                            "ai_use_basis": "reuse authorised for any purpose; AI not named but not restricted",
                            "storage_policy": "pinned vintages kept; no redistribution of non-EU-country data in any commercial product",
                            "series_scope": "EU/EA aggregates and EU/EFTA/candidate member-state series produced by Eurostat; "
                                            "exclude series flagged as third-party",
                            "decision": "ALLOWED per series within scope; adapter agent/adapters/eurostat.py with per-series allowlist (SERIES); studies path only, not wired into daily"}))
register(SourceContract("world_bank", "World Bank Indicators API v2", ("macro",),
                        "https://www.worldbank.org/en/about/legal/terms-of-use-for-datasets", "partially_read", "2026-10-20",
                        None, None, None,
                        attribution="The World Bank: <dataset name>: <data source>",
                        notes="The datasets-terms URL now resolves to the general WBG Terms and Conditions (amended 2025-07-25): "
                              "materials without dataset-specific terms are non-commercial and no derivative works; dataset-specific "
                              "terms 'available on the pages through which the relevant Materials are accessible'. The WDI catalog "
                              "page fetched 20 Oct showed no licence field. Downgraded from the 19 Oct reading -> not used.",
                        terms_detail={"licence": "unconfirmed for WDI (catalog page shows no licence; general T&C restrictive)",
                                      "decision": "BLOCKED: materially uncertain (derivative works); re-check the WDI licence field",
                                      "permitted_use": "unknown", "storage_policy": "none stored"}))
register(SourceContract("bis", "BIS Data Portal / stats API", ("macro", "govt_bond", "fx"),
                        "https://data.bis.org/help/legal", "read", "2026-10-20", True, True, True,
                        attribution="Source: BIS",
                        notes="'The use of the statistics is unrestricted, provided that' the BIS is cited as source, translations "
                              "are marked unofficial, no implied endorsement, no extra charge in commercial products, no warranty, "
                              "not investment advice. API terms: as-is, may be limited/suspended, use latest API version.",
                        terms_detail={
                            "licence": "Terms of permitted use of BIS statistics (data.bis.org/help/legal)",
                            "attribution": "'Source: BIS' with dataset (e.g. WS_CBPOL policy rates)",
                            "origin": "stats.bis.org SDMX REST API v2",
                            "publication_date": "release calendar of BIS statistics; dataset last-update in SDMX header",
                            "observation_date": "time period of the observation",
                            "revisions_vintages": "revised; pin each fetch as a vintage",
                            "permitted_use": "storage, private research, AI inference, historical evaluation: allowed",
                            "ai_use_basis": "use 'unrestricted' subject to the listed conditions",
                            "storage_policy": "pinned vintages kept; cite BIS",
                            "series_scope": "BIS-compiled datasets (policy rates WS_CBPOL, effective exchange rates WS_EER, "
                                            "credit gaps); national data as published by BIS",
                            "decision": "ALLOWED; adapter agent/adapters/bis.py (WS_CBPOL allowlist); studies path only, not wired into daily"}))
register(SourceContract("bls", "US Bureau of Labor Statistics Public Data API v1 (unregistered)", ("macro",),
                        "https://www.bls.gov/bls/linksite.htm", "read", "2026-10-20", True, True, True,
                        attribution="Source: U.S. Bureau of Labor Statistics",
                        notes="'everything that we publish ... is in the public domain, except for previously copyrighted "
                              "photographs and illustrations'; citation requested; BLS emblem is a trademark (not used). "
                              "v1: 25 queries/day, 25 series, 10 years per query, no key.",
                        terms_detail={
                            "licence": "US federal public domain (bls.gov/bls/linksite.htm)",
                            "attribution": "'Source: U.S. Bureau of Labor Statistics'",
                            "origin": "api.bls.gov/publicAPI/v1 (POST signature for year ranges)",
                            "publication_date": "release calendar (not in API); vintage = retrieval time",
                            "observation_date": "reference month",
                            "revisions_vintages": "CPI NSA not revised; SA CPI 5y seasonal revisions; payrolls revised + annual benchmark (latest vintage only)",
                            "permitted_use": "storage, private research, AI inference, historical evaluation: allowed",
                            "ai_use_basis": "public domain",
                            "storage_policy": "pinned vintages in studies/; cite BLS",
                            "series_scope": "allowlist in agent/adapters/bls.py (CPI-U NSA/SA/core, nonfarm payrolls, unemployment rate)",
                            "decision": "ALLOWED; adapter agent/adapters/bls.py; studies path only, not wired into daily"}))
# --- from the licensing review /workspace/research-notes/data_sources_review_2026-10-20.md (separate worker, 20 Oct 2026); studies path only
register(SourceContract("jkp_factors", "JKP Global Factor Data (factor, theme, market returns; 93 countries)", ("equity_factor", "equity_index"),
                        "https://jkpfactors.com/data", "read", "2026-10-20", True, False, True,
                        attribution="Jensen, Kelly and Pedersen (2023), 'Is There a Replication Crisis in Finance?', Journal of Finance; data jkpfactors.com (CC BY-NC 4.0)",
                        notes="'Data is licensed under CC BY-NC 4.0' (site footer; github bkelly-lab/jkp-data DATA_LICENSE). Private "
                              "non-commercial research: storage/AI/backtests allowed with attribution; no redistribution beyond NC terms. "
                              "History is revised between releases -> keep dated vintages (data-cache/jkp/<date>).",
                        terms_detail={"licence": "CC BY-NC 4.0", "decision": "ALLOWED (non-commercial, attribution); studies only",
                                      "revisions_vintages": "revised each release; pinned by sha256",
                                      "publication_date": "release date (S3 Last-Modified); data through 2025-12 in the Apr/Aug 2026 release"}))
register(SourceContract("ken_french", "Kenneth R. French Data Library", ("equity_factor",),
                        "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html", "read", "2026-10-20", None, None, None,
                        notes="No licence or terms text on the page (licensing review). Materially uncertain under the owner's rule -> NOT fetched until Tiago decides."))
register(SourceContract("fiscaldata", "US Treasury FiscalData API", ("govt_bond", "macro"),
                        "https://fiscaldata.treasury.gov/api-documentation/", "read", "2026-10-20", True, True, True,
                        attribution="Source: U.S. Department of the Treasury, Fiscal Data",
                        notes="'offered free, without restriction, and available to copy, adapt, redistribute, or otherwise use for non-commercial or commercial purposes'"))
register(SourceContract("cftc_cot", "CFTC Commitments of Traders", ("futures_positioning",),
                        "https://www.cftc.gov/data", "partially_read", "2026-10-20", True, True, True,
                        attribution="Source: U.S. CFTC",
                        notes="US federal work (17 U.S.C. 105); no specific licence text found. "
                              "The daily packet reads Traders in Financial Futures from the public SODA dataset gpe5-46if "
                              "(agent/adapters/cftc_tff.py): derived nets only, visible from the Friday 15:30 New York release. "
                              "Descriptive. Not a signal."))
register(SourceContract("gleif", "GLEIF LEI reference data", ("reference",), "https://www.gleif.org/en/meta/lei-data-terms-of-use/",
                        "read", "2026-10-20", True, True, True, attribution="Source: GLEIF", notes="'provided under the CC0 licence'"))
register(SourceContract("openfigi", "OpenFIGI identifiers", ("reference",), "https://www.openfigi.com/docs/terms-of-service",
                        "read", "2026-10-20", True, True, True, notes="FIGI identifiers dedicated to the public domain (ToS section 1)"))
register(SourceContract("tiingo", "Tiingo", ("equity", "etf"), "https://app.tiingo.com/tos/", "read", "2026-10-20", False, False, False,
                        notes="BLOCKED per licensing review (see research-notes); not used"))
register(SourceContract("massive_polygon", "Massive (ex-Polygon)", ("equity",), "https://massive.com/legal/individuals-terms-of-service",
                        "read", "2026-10-20", False, False, False, notes="Non-display use / derivative investment strategies barred without licence: BLOCKED"))
register(SourceContract("fmp", "Financial Modeling Prep", ("equity",), "https://site.financialmodelingprep.com/terms-of-service",
                        "read", "2026-10-20", False, False, False, notes="No copying/downloading without written approval: BLOCKED"))
register(SourceContract("oecd", "OECD Data Explorer SDMX API", ("macro",),
                        "https://www.oecd.org/en/about/terms-conditions.html", "read", "2026-10-20", True, True, None,
                        attribution="OECD (year), (dataset name), (data source) DOI or URL (accessed on (date))",
                        notes="Data: 'extract from, download, copy, adapt, print, distribute, share and embed Data for any purpose, "
                              "even for commercial use' with the dataset citation, EXCEPT where specific terms or third-party "
                              "ownership apply - the user must check each dataset's metadata/source tab. ai_use stays None at "
                              "source level: allowed only for datasets on a verified allowlist (none yet).",
                        terms_detail={
                            "licence": "OECD Terms and Conditions, section 3 Data (last updated 2024-07-01)",
                            "attribution": "dataset-specific citation",
                            "origin": "sdmx.oecd.org REST API",
                            "publication_date": "dataset last-update",
                            "observation_date": "time period",
                            "revisions_vintages": "revised; pin vintages",
                            "permitted_use": "any purpose for OECD-owned data; third-party data excluded",
                            "ai_use_basis": "any purpose; per-dataset ownership check pending",
                            "storage_policy": "only allowlisted datasets",
                            "series_scope": "allowlist empty",
                            "decision": "CONDITIONAL: per-dataset verification required before use"}))
register(SourceContract("imf", "IMF data portal (SDMX)", ("macro", "fx"),
                        "https://www.imf.org/en/about/copyright-and-terms", "read", "2026-10-20", None, None, None,
                        attribution="Source: International Monetary Fund, <Database Name>",
                        notes="Special terms for Data allow download, copy, derivatives and use with attribution, but the general "
                              "terms require IMF written permission for 'Copying or downloading IMF Content in any systematic "
                              "way', and commercial reuse needs permission. An automated daily fetch is plausibly 'systematic' "
                              "-> materially uncertain -> not used. Direct page fetch denied (HTTP 403); text read via search index.",
                        terms_detail={"licence": "IMF Copyright and Usage (effective 2024-10-11), special terms for Data",
                                      "decision": "BLOCKED: systematic automated download needs written permission (copyright@imf.org)",
                                      "permitted_use": "manual, non-systematic use only", "storage_policy": "none stored"}))
register(SourceContract("gdelt", "GDELT Project (DOC 2.0 API, event/GKG datasets)", ("news",),
                        "https://www.gdeltproject.org/about.html", "read", "2026-10-20", True, True, True,
                        attribution="Source: The GDELT Project",
                        notes="'All datasets released by the GDELT Project are available for unlimited and unrestricted use for any "
                              "academic, commercial, or governmental use of any kind without fee.' Covers GDELT metadata (URLs, "
                              "titles, tone, timestamps), NOT the linked articles (publisher copyright). Rate limit: one request per "
                              "five seconds (HTTP 429 observed). Adapter: agent/adapters/gdelt.py. Daily packet: D-111(c)."))
register(SourceContract(
    "iex_hist", "IEX HIST TOPS daily bars (IEX venue prints)", ("equity", "etf"),
    "https://www.iex.io/legal/hist-data-terms", "read", "2026-10-21",
    True, True, True,
    attribution="Data provided for free by IEX. By accessing or using IEX Historical Data, you agree to the IEX Historical Data Terms of Use.",
    notes="D-095. Storage, derived values and AI use are permitted. Redistribution requires the attribution sentence. "
          "The close is the last regular-session IEX trade, not the official consolidated close. SEC fails-to-deliver "
          "official previous-day closes are the offline validation cross-check, not a second daily series.",
    timestamps={"observation": "session date (America/New_York regular hours)",
                "publication": "next midnight America/New_York (conservative; the pcap is published after the session)",
                "effective": "session date"},
    changes=({"effective_from": "2026-10-21T18:00:00+01:00", "basis": "D-095 IEX HIST terms read",
              "before": {"allowed_storage": None, "allowed_ai_use": None, "allowed_redistribution": None,
                         "terms_status": "not_read"}},)))
register(SourceContract(
    "fed_ddp", "Federal Reserve Board Data Download Program (H.10 and H.15, allowlisted series)", ("fx", "govt_bond"),
    "https://www.federalreserve.gov/disclaimer.htm", "read", "2026-10-21",
    True, True, True,
    attribution="Source: Board of Governors of the Federal Reserve System",
    notes="D-095. Public domain unless a page says otherwise; cite the Board. Allowlist is H.10 (FX and dollar indexes) "
          "and H.15 selected interest rates (daily .B). Not FRED. The DDP package URL may stop the week of 9 Nov 2026; "
          "the adapter fails loudly and the day packet records a gap. Not a validated forecast-outcome source.",
    timestamps={"observation": "TIME_PERIOD on the SDMX series",
                "publication": "next midnight America/New_York (conservative; the package has no row timestamp)",
                "effective": "TIME_PERIOD"},
    changes=({"effective_from": "2026-10-21T18:00:00+01:00", "basis": "D-095 Fed Board website policy read",
              "before": {"allowed_storage": None, "allowed_ai_use": None, "allowed_redistribution": None,
                         "terms_status": "not_read"}},)))
register(SourceContract(
    "nyfed_markets", "Federal Reserve Bank of New York Markets Data API (reference rates: SOFR, EFFR, OBFR, TGCR, BGCR, "
    "SOFR Averages and Index)", ("cash", "rates"),
    "https://www.newyorkfed.org/privacy/termsofuse", "read", "2026-10-28",
    True, True, True,
    attribution=("The SOFR, EFFR, OBFR, TGCR, BGCR and SOFR Averages and Index data are subject to the Terms of Use "
                 "posted at newyorkfed.org. The New York Fed is not responsible for publication of these data by "
                 "invest-agent, does not sanction or endorse any particular republication, and has no liability for "
                 "your use."),
    notes="D-118. Public keyless JSON API (markets.newyorkfed.org/api/rates). Terms of Use, Reference Rates section: "
          "use and distribution permitted with the prescribed notice and disclaimer; no endorsement may be implied; "
          "modified or derived values must be labelled and not attributed to the New York Fed. The terms do not "
          "address AI use; Tiago authorised AI use in invest-agent in chat on 28 Oct 2026 ~14:30 Lisbon. Realised "
          "overnight rates only: no futures, no options, so no policy probabilities. Not FRED. Adapter: "
          "agent/adapters/nyfed_markets.py. Not a validated forecast-outcome source.",
    fields={"overnight_rate": {"unit": "percent per annum", "currency": "USD", "frequency": "daily (US business days)"},
            "percentiles": {"unit": "percent per annum (1st/25th/75th/99th volume-weighted)", "currency": "USD",
                            "frequency": "daily"},
            "volume": {"unit": "USD billions", "currency": "USD", "frequency": "daily"},
            "target_range": {"unit": "percent per annum (FOMC range, on EFFR rows)", "currency": "USD", "frequency": "daily"},
            "sofr_averages_index": {"unit": "percent (compounded averages) / index level", "currency": "USD",
                                    "frequency": "daily"}},
    timestamps={"observation": "effectiveDate (business day of the transactions)",
                "publication": "next weekday 09:30 New York for overnight rates (published ~08:00-09:00 ET); "
                               "SOFR Averages/Index: effectiveDate 08:30 New York",
                "effective": "effectiveDate"},
    terms_detail={
        "licence": "Federal Reserve Bank of New York Terms of Use, Reference Rates section",
        "attribution": "reference-rate notice and disclaimer (see attribution); plus non-affiliation statement",
        "origin": "markets.newyorkfed.org/api/rates/all/search.json",
        "publication_date": "next business day ~08:00 ET (SOFR, TGCR, BGCR) / ~09:00 ET (EFFR, OBFR)",
        "observation_date": "effectiveDate",
        "revisions_vintages": "same-day revisions possible (revisionIndicator); each fetch pinned with sha256 in "
                              "data-cache/nyfed/manifest.jsonl",
        "permitted_use": "storage, private research, derived spreads/changes (labelled), AI-model inference",
        "ai_use_basis": "terms silent on AI; owner authorisation 2026-10-28 (D-118): 'Sim, autorizo a NY Fed Markets "
                        "API para uso por AI no invest-agent; regista o contrato e liga ao pacote'",
        "storage_policy": "daily JSON cache kept; figures not modified; derived values labelled",
        "series_scope": "SOFR, EFFR, OBFR, TGCR, BGCR, SOFRAI only (no repo/RRP operations, no SOMA, no primary dealer)",
        "decision": "REGISTERED (D-118)"},
    changes=({"effective_from": "2026-10-28T14:30:00+00:00", "basis": "D-118 owner authorisation of AI use",
              "before": {"allowed_storage": None, "allowed_ai_use": None, "allowed_redistribution": None,
                         "terms_status": "partially_read"}},)))
register(SourceContract(
    "alpaca_benzinga_meta", "Alpaca/Benzinga news metadata (id, URL, time, symbols) and our paraphrase", ("news",),
    "https://s3.amazonaws.com/files.alpaca.markets/disclosures/library/TermsAndConditions.pdf", "read", "2026-10-26",
    True, False, True,
    attribution="News metadata via Alpaca; titles are not copied into the stored record.",
    notes="D-111(b) and D-102. The headline and body stay in memory for the paraphrase step and are not written. "
          "The stored record is id, URL, time, symbols, and a paraphrase that does not copy the title. "
          "Not a market-data series. No redistribution of Alpaca content.",
    changes=({"effective_from": "2026-10-26T22:00:00+00:00", "basis": "D-111(b)",
              "before": {"allowed_storage": None, "allowed_ai_use": None, "allowed_redistribution": False,
                         "terms_status": "not_read"}},)))
register(SourceContract("coingecko_public", "CoinGecko keyless public API", ("crypto",),
                        "https://www.coingecko.com/en/api_terms", "partially_read", "2026-10-20", False, False, None,
                        attribution="Data provided by CoinGecko",
                        notes="Keyless API for prototyping; caching/storage described for active PAID subscriptions only "
                              "(refresh <=24h, delete on termination); no redistribution/syndication. Not usable for a stored "
                              "research record without a paid plan."))
register(SourceContract("alpha_vantage", "Alpha Vantage API (free key)", ("equity", "etf", "fx", "crypto"),
                        "https://www.alphavantage.co/terms_of_service/", "read", "2026-10-20", None, False, None,
                        notes="Requires a free API key (Tiago creates it; env ALPHAVANTAGE_API_KEY). Licence: personal, "
                              "non-commercial use; 'investment analysis, research, testing, monitoring' that is private and "
                              "individual is inside that scope; non-sublicensable, revocable. Terms (re-read 20 Oct) do NOT "
                              "address local storage/caching, use as input to AI models, or historical evaluation/backtesting "
                              "-> those uses stay BLOCKED until the provider confirms in writing (draft query in "
                              "docs/DATA_SOURCES.md). Economic/commodity endpoints are FRED-based and bound by FRED terms (refused).",
                        terms_detail={
                            "licence": "Alpha Vantage Terms of Service, s.2 Grant of License (personal, non-commercial)",
                            "attribution": "not specified",
                            "origin": "www.alphavantage.co/query (TIME_SERIES_DAILY: unadjusted OHLCV)",
                            "publication_date": "'Last Refreshed' in Meta Data (US/Eastern)",
                            "observation_date": "trading date",
                            "revisions_vintages": "not documented; pin each response if storage is ever permitted",
                            "permitted_use": "private individual research: yes; storage: unaddressed; AI inference: unaddressed; "
                                             "historical evaluation: unaddressed; redistribution: no (non-sublicensable)",
                            "ai_use_basis": "not addressed -> None",
                            "storage_policy": "nothing stored (SnapshotStore refuses while allowed_storage is None)",
                            "series_scope": "none cleared",
                            "decision": "CANDIDATE: adapter built and tested with fakes; real use blocked pending provider answer"}))
register(SourceContract("internal", "Internal derived objects (assumption sets, quality findings, agent claims)", ("equity", "etf", "index",
                        "govt_bond", "corp_bond", "fx", "commodity", "crypto", "cash"), None, "read", None, True, True, True,
                        notes="Created by this project; inherits no third-party terms. Derived values still carry their input sources."))
register(SourceContract("synthetic", "Synthetic data generated in tests", ("equity", "etf", "index", "govt_bond", "corp_bond", "fx",
                                                                          "commodity", "crypto", "cash"),
                        None, "read", None, True, True, True, notes="Generated locally; no third-party rights."))


# ------------------------------------------------------------------ 28 Oct 2026 night (D-120, D-122)
register(SourceContract(
    "polymarket", "Polymarket Gamma public API (prediction-market prices for Fed/ECB meeting outcomes)",
    ("prediction_market",), "https://polymarket.com/tos", "read", "2026-10-28", True, False, True,
    attribution="Source: Polymarket (public Gamma API). Prediction-market prices; not CME FedWatch.",
    notes="D-120. Terms of Use effective 11 Aug 2026 (read 28 Oct 2026) restrict access to market data, raw or derived, "
          "by a Capital Market Client or a market data distributor without a written agreement, forbid resale to them "
          "and forbid scraping robots. invest-agent is the owner's personal paper-trading research, read as outside "
          "that category; the risk is recorded in docs/DATA_SOURCES_AND_LICENSES.md. AI use authorised by Tiago in "
          "chat on 28 Oct 2026 ~23:11 Lisbon (t162u); terms silent on AI use. Official API only, two requests per run; "
          "derived values and market ids stored, raw responses only as sha256. Adapter: agent/adapters/polymarket.py.",
    timestamps={"observation": "retrieval time", "publication": "retrieval time", "effective": "retrieval time"}))
register(SourceContract(
    "x_public_read", "X public reads via the Grok Bot x connector (post counts, story headlines)", ("narrative",),
    "https://developer.x.com/en/developer-terms/agreement-and-policy", "partially_read", "2026-10-28", True, False, True,
    notes="D-122. Aggregate post counts and story id/title/url/updated_at only; no post text, user data or story "
          "summaries. Attention only, never odds or prices. Owner authorisation t162u. Adapter: agent/adapters/x_narrative.py.",
    timestamps={"observation": "count bucket end", "publication": "retrieval time", "effective": "retrieval time"}))


# ------------------------------------------------------------------ 9 Nov 2026 (D-153)
register(SourceContract(
    "frb_atlanta_gdpnow", "Federal Reserve Bank of Atlanta GDPNow (GDPTrackingModelDataAndForecasts.xlsx)",
    ("macro",), "https://www.atlantafed.org/terms-of-use", "read", "2026-11-09", True, False, True,
    attribution="Source: Federal Reserve Bank of Atlanta, GDPNow. Not an official Atlanta Fed forecast.",
    notes="D-153. Terms of Use: the Bank grants permission to reproduce Bank-owned content not for commercial gain or "
          "monetary profit, with attribution; GDPNow page: 'Permission is granted to reproduce for personal and "
          "educational use only.' Personal non-commercial paper research; derived vintages in the git-ignored cache; "
          "no redistribution. Terms silent on AI use; AI use under the owner's D-153 authorisation (t280u, 9 Nov 2026). "
          "Vintages dated by forecast date (TrackingArchives) -> PIT.",
    timestamps={"observation": "forecast date", "publication": "forecast date (~16:00 UTC)", "effective": "forecast date"}))
register(SourceContract(
    "frb_cleveland_nowcast", "Federal Reserve Bank of Cleveland Inflation Nowcasting (nowcast_month.json chart feed)",
    ("macro",), "https://www.clevelandfed.org/privacy", "read", "2026-11-09", True, False, True,
    attribution="Source: Federal Reserve Bank of Cleveland, Inflation Nowcasting, doi:10.26509/frbc-inflationnowcast",
    notes="D-153. 'Use of the Bank's Content': reproduction allowed for noncommercial, personal or educational purposes "
          "with credit to the Bank. Experimental model output, not an official indicator. Derived vintages stored in the "
          "git-ignored cache; no redistribution. AI use under the owner's D-153 authorisation (t280u); terms silent. "
          "PIT: daily vintages by date; the 'Actual' value is assumed to be the first print (unverified).",
    timestamps={"observation": "nowcast date", "publication": "nowcast date (~15:00 UTC)", "effective": "nowcast date"}))
