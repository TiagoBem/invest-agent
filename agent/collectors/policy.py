"""Per-source policy records and the policy gate.

A collector may only touch a source whose policy status is "permitted", using an allowed method, on an allowed host.
Anything else raises PolicyRefused BEFORE any network access. Policies are code (reviewed in git), each citing the
terms evidence captured under /workspace/research-notes/_evidence_2026-10-2x/ (outside the repo)."""
from dataclasses import dataclass, field
from urllib.parse import urlparse

STATUSES = ("permitted", "forbidden", "unclear")
METHODS = ("api_json", "rss", "ics", "csv", "html")
STORAGE = ("full", "metadata_only", "none")


class PolicyRefused(Exception):
    pass


@dataclass(frozen=True)
class SourcePolicy:
    source_id: str
    name: str
    status: str                       # permitted | forbidden | unclear
    licence: str                      # short licence statement (quoted/paraphrased from terms)
    terms_urls: tuple
    terms_checked_on: str             # YYYY-MM-DD (Europe/Lisbon)
    allowed_methods: tuple
    allowed_hosts: tuple
    storage: str                      # full | metadata_only | none
    ai_use: str                       # permitted | forbidden | unclear
    min_interval_s: float = 1.0       # politeness floor per host
    contact_user_agent: bool = False  # send SEC-style UA with SEC_CONTACT_EMAIL (fails closed if unset)
    attribution: str = ""
    evidence: str = ""
    notes: str = ""

    def __post_init__(self):
        assert self.status in STATUSES, self.status
        assert self.storage in STORAGE, self.storage
        assert all(m in METHODS for m in self.allowed_methods), self.allowed_methods

    @property
    def may_cache(self) -> bool:
        return self.status == "permitted" and self.storage == "full"


def gate(policy: SourcePolicy, url: str, method: str) -> None:
    if policy.status != "permitted":
        raise PolicyRefused(f"{policy.source_id}: policy status is '{policy.status}' (terms {policy.terms_urls}); "
                            "collection refused until terms are confirmed")
    if method not in policy.allowed_methods:
        raise PolicyRefused(f"{policy.source_id}: method '{method}' not in allowed {policy.allowed_methods}")
    host = (urlparse(url).hostname or "").lower()
    if urlparse(url).scheme != "https":
        raise PolicyRefused(f"{policy.source_id}: only https is allowed ({url})")
    if host not in policy.allowed_hosts:
        raise PolicyRefused(f"{policy.source_id}: host '{host}' not in allowed {policy.allowed_hosts}")
    if policy.storage == "none":
        raise PolicyRefused(f"{policy.source_id}: storage 'none' — nothing may be persisted; use in-memory tools instead")


EV = "/workspace/research-notes/_evidence_2026-10-21/"
POLICIES = {p.source_id: p for p in [
    SourcePolicy(
        "sec_edgar", "SEC EDGAR (submissions API + Archives)", "permitted",
        "\"Information presented on sec.gov is considered public information and may be copied or further distributed "
        "by users of the web site without the SEC's permission.\" Fair access: max 10 requests/second, declare User-Agent.",
        ("https://www.sec.gov/privacy", "https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data"),
        "2026-10-21", ("api_json", "html"), ("data.sec.gov", "www.sec.gov"), "full", "permitted",
        min_interval_s=0.2, contact_user_agent=True, evidence=EV + "sec_access.txt",
        notes="5 req/s used (half the published ceiling). Robots.txt obeyed (needs the contact UA; 403 otherwise)."),
    SourcePolicy(
        "ecb_press_rss", "ECB press releases RSS", "permitted",
        "ECB Disclaimer & copyright: users \"may make free use of the information obtained directly from it\"; "
        "reproduced information \"must appear accurately and the ECB must be cited as the source\".",
        ("https://www.ecb.europa.eu/services/disclaimer/html/index.en.html",), "2026-10-21", ("rss",),
        ("www.ecb.europa.eu",), "metadata_only", "permitted", min_interval_s=2.0, attribution="Source: ECB",
        evidence=EV + "ecb_disclaimer.txt", notes="Only feed metadata (title, link, date, guid) is stored."),
    SourcePolicy(
        "fed_press_rss", "Federal Reserve Board press releases RSS", "permitted",
        "\"Unless otherwise indicated, information on Board's website is in the public domain and may be copied and "
        "distributed without permission. Please cite to the Board as the source.\"",
        ("https://www.federalreserve.gov/disclaimer.htm",), "2026-10-21", ("rss",), ("www.federalreserve.gov",),
        "metadata_only", "permitted", min_interval_s=2.0, attribution="Source: Board of Governors of the Federal Reserve System",
        evidence=EV + "fed_policies.txt", notes="robots.txt returns 404 (RFC 9309: no restrictions)."),
    SourcePolicy(
        "boe_news_rss", "Bank of England news RSS", "permitted",
        "BoE Legal: you may \"download, display or print the Resources for personal use or internal use within an "
        "individual organisation for non-commercial purposes.\" Re-use beyond that needs permission.",
        ("https://www.bankofengland.co.uk/legal",), "2026-10-21", ("rss",), ("www.bankofengland.co.uk",),
        "metadata_only", "unclear", min_interval_s=2.0, attribution="Source: Bank of England",
        evidence=EV + "boe_legal.txt",
        notes="Personal, non-commercial only; no redistribution. AI use of BoE text not addressed -> metadata only."),
    SourcePolicy(
        "eurostat_release_calendar", "Eurostat release calendar (iCalendar)", "permitted",
        "\"Reuse of statistical data, metadata, publications, and other dissemination tools published on this website for "
        "commercial or non-commercial purposes is authorised provided the source is acknowledged.\"",
        ("https://ec.europa.eu/eurostat/web/main/help/copyright-notice", "https://ec.europa.eu/eurostat/web/main/subscribe/ics.format"),
        "2026-10-21", ("ics",), ("ec.europa.eu",), "full", "permitted", min_interval_s=5.0,
        attribution="Source: Eurostat", evidence=EV + "eurostat_copyright.txt",
        notes="Documented machine-readable calendar (the 'Copy calendar URL' generator builds "
              "/eurostat/o/calendars/eventsIcal?theme=&category=). On 2026-10-21 ec.europa.eu/robots.txt answered "
              "307 -> https://sorry.ec.europa.eu/ (EC outage page); the robots gate treats that as unavailable and "
              "fails closed until a real robots.txt is served."),
    SourcePolicy(
        "bls_release_calendar", "BLS economic news release schedule (iCalendar)", "permitted",
        "\"everything that we publish ... is in the public domain\"; BLS asks for citation. Bot traffic must "
        "conform to BLS usage policy (requests without an identifying User-Agent are blocked).",
        ("https://www.bls.gov/opub/copyright-information.htm", "https://www.bls.gov/bls/pss.htm"), "2026-10-21",
        ("ics",), ("www.bls.gov",), "full", "permitted", min_interval_s=5.0, contact_user_agent=True,
        attribution="Source: U.S. Bureau of Labor Statistics", evidence=EV + "bls_copyright.txt"),
    SourcePolicy(
        "bea_release_calendar", "BEA news release schedule (iCalendar)", "permitted",
        "Works of the U.S. Government are not subject to copyright (17 U.S.C. 105); BEA's 'Guidelines for Citing BEA' "
        "ask for a citation and that no endorsement be implied. robots.txt (checked 2026-11-02) does not disallow "
        "/news/schedule/ics/.",
        ("https://www.bea.gov/help/guidelines-for-citing-bea", "https://www.bea.gov/news/schedule"), "2026-11-02",
        ("ics",), ("www.bea.gov",), "full", "permitted", min_interval_s=5.0,
        attribution="Source: U.S. Bureau of Economic Analysis", evidence="/workspace/research-notes/_evidence_2026-11-02/bea_citing.html",
        notes="Release dates and titles only (no data values). D-139."),
    # ---- gated (not permitted): kept as explicit records so the refusal is visible and testable
    SourcePolicy(
        "ir_rss_generic", "Company investor-relations RSS feeds (Q4/Notified-hosted IR sites)", "unclear",
        "IR RSS pages reviewed (e.g. investor.inva.com, investors.novanta.com, investors.paycom.com) explain how to "
        "subscribe but state no usage terms; site-wide terms vary per issuer.",
        ("per issuer",), "2026-10-21", ("rss",), (), "metadata_only", "unclear",
        notes="Refused until an issuer's terms are checked one by one. The same press releases are filed with the "
              "SEC as 8-K EX-99.1, which IS permitted -> use sec_8k instead."),
    SourcePolicy(
        "third_party_earnings_calendars", "Forward earnings / corporate-action calendars on commercial sites "
        "(Nasdaq.com, Yahoo, Zacks, Earnings Whispers, ...)", "unclear",
        "Terms NOT reviewed in this pass (Yahoo's terms, reviewed 2026-10-20, forbid automated collection).",
        ("not reviewed",), "2026-10-21", (), (), "none", "unclear",
        notes="Not used: realised earnings-release timestamps come from SEC 8-K Item 2.02; the next window is an "
              "explicit estimate from the issuer's own filing cadence."),
]}
