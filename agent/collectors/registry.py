"""Adapter registry (name -> class)."""
from .calendars import BEAReleaseCalendar, BLSReleaseCalendar, EurostatReleaseCalendar
from .rss import BoENewsRSS, ECBPressRSS, FedPressRSS, IRRSS
from .sec_8k import SEC8KEarnings

ADAPTERS = {
    "sec_8k_earnings": SEC8KEarnings,
    "ecb_press_rss": ECBPressRSS,
    "fed_press_rss": FedPressRSS,
    "boe_news_rss": BoENewsRSS,
    "eurostat_release_calendar": EurostatReleaseCalendar,
    "bls_release_calendar": BLSReleaseCalendar,
    "bea_release_calendar": BEAReleaseCalendar,
    "ir_rss": IRRSS,
}
