"""RSS 2.0 / Atom adapters: central-bank press feeds (ECB, Fed, BoE) and a gated investor-relations adapter.
Only feed METADATA is stored (title, link, guid, published, categories) - never article bodies."""
import datetime as dt
import email.utils
import re
import xml.etree.ElementTree as ET
from urllib.parse import urlsplit

from .base import Collector, ValidationFailed
from .fingerprint import xml_fp
from .news_tags import tag_rss

ATOM = "{http://www.w3.org/2005/Atom}"


def _iso(s):
    if not s:
        return None
    s = s.strip()
    try:
        d = email.utils.parsedate_to_datetime(s)
    except (TypeError, ValueError):
        try:
            d = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
        except ValueError:
            return None
    if d.tzinfo is None:
        return None                      # refuse to guess a zone
    return d.astimezone(dt.timezone.utc).replace(microsecond=0).isoformat()


def _txt(el):
    return re.sub(r"\s+", " ", "".join(el.itertext())).strip() if el is not None else ""


def parse_feed(body: bytes):
    """-> (feed_title, [item dicts]). Raises ValidationFailed on non-feed content."""
    try:
        root = ET.fromstring(body.lstrip(b"\xef\xbb\xbf").lstrip())
    except ET.ParseError as e:
        raise ValidationFailed(f"not XML: {e}")
    items = []
    if root.tag == "rss":
        ch = root.find("channel")
        if ch is None:
            raise ValidationFailed("rss without channel")
        title = _txt(ch.find("title"))
        for it in ch.findall("item"):
            link = _txt(it.find("link"))
            guid = _txt(it.find("guid")) or link
            items.append({"title": _txt(it.find("title")), "link": link, "guid": guid,
                          "published_raw": _txt(it.find("pubDate")) or _txt(it.find("{http://purl.org/dc/elements/1.1/}date")),
                          "categories": sorted({_txt(c) for c in it.findall("category") if _txt(c)})})
    elif root.tag == f"{ATOM}feed":
        title = _txt(root.find(f"{ATOM}title"))
        for e in root.findall(f"{ATOM}entry"):
            ln = e.find(f"{ATOM}link[@rel='alternate']")
            if ln is None:
                ln = e.find(f"{ATOM}link")
            link = ln.get("href", "") if ln is not None else ""
            items.append({"title": _txt(e.find(f"{ATOM}title")), "link": link,
                          "guid": _txt(e.find(f"{ATOM}id")) or link,
                          "published_raw": _txt(e.find(f"{ATOM}published")) or _txt(e.find(f"{ATOM}updated")),
                          "categories": sorted({c.get("term", "") for c in e.findall(f"{ATOM}category") if c.get("term")})})
    else:
        raise ValidationFailed(f"unexpected root element {root.tag}")
    return title, items


class RSSCollector(Collector):
    FEEDS = ()
    METADATA_FIELDS = ("title", "link", "guid", "published", "published_raw", "categories", "feed", "event_tags")

    def collect(self, feeds=None, **kw):
        out = []
        for url in feeds or self.FEEDS:
            r = self.fetch(url, "rss", accept="application/rss+xml, application/atom+xml, application/xml, text/xml")
            fp = self.check_format(url, xml_fp(r.body))
            title, items = parse_feed(r.body)
            if not items:
                raise ValidationFailed(f"{url}: feed has no items (format change?)")
            for it in items:
                pub = _iso(it["published_raw"])
                payload = {**it, "published": pub, "feed": title,
                           "event_tags": tag_rss(it.get("title") or "", it.get("categories") or ())}
                out.append(self.record(f"{it['guid']}", payload, url, r, fp, "rss:item", published_at=pub,
                                       flags=[] if pub else ["published_unparsed"]))
        return out

    def validate(self, p):
        errs = []
        if not p.get("title"):
            errs.append("empty title")
        u = urlsplit(p.get("link") or "")
        if u.scheme not in ("http", "https") or not u.hostname:
            errs.append(f"bad link {p.get('link')!r}")
        if p.get("published_raw") and not p.get("published"):
            errs.append(f"unparseable date {p.get('published_raw')!r}")
        return errs


class ECBPressRSS(RSSCollector):
    source_id = "ecb_press_rss"
    FEEDS = ("https://www.ecb.europa.eu/rss/press.html",)


class FedPressRSS(RSSCollector):
    source_id = "fed_press_rss"
    FEEDS = ("https://www.federalreserve.gov/feeds/press_all.xml",)


class BoENewsRSS(RSSCollector):
    source_id = "boe_news_rss"
    FEEDS = ("https://www.bankofengland.co.uk/rss/news",)


class IRRSS(RSSCollector):
    """Company IR feeds. Policy 'ir_rss_generic' is 'unclear' -> every run is refused before network access.
    To enable one issuer: add a reviewed SourcePolicy (status permitted, its host) and pass policy=..."""
    source_id = "ir_rss_generic"
