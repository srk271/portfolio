"""Source-type classification of ledger URLs (RESEARCH_ENGINE.md §6.3)."""

from __future__ import annotations

import re
from urllib.parse import urlsplit

from app.models.enums import SourceType
from app.services.normalize import JOB_BOARD_DOMAINS, base_domain

NEWS_DOMAINS = frozenset({
    "economictimes.indiatimes.com", "livemint.com", "business-standard.com", "moneycontrol.com",
    "financialexpress.com", "thehindubusinessline.com", "vccircle.com", "entrackr.com", "inc42.com",
    "yourstory.com", "reuters.com", "bloomberg.com", "ft.com", "techcrunch.com",
})
FILING_DOMAINS = frozenset({"sebi.gov.in", "mca.gov.in", "bseindia.com", "nseindia.com", "rbi.org.in", "sec.gov"})
DIRECTORY_DOMAINS = frozenset({"crunchbase.com", "tracxn.com", "theorg.com", "zaubacorp.com", "tofler.in",
                               "pitchbook.com"})
BROKER_DOMAINS = frozenset({"rocketreach.co", "zoominfo.com", "apollo.io", "contactout.com", "lusha.com",
                            "signalhire.com", "leadiq.com", "adapt.io"})

_CAREERS_PATH = re.compile(r"careers?|jobs|join|students|graduates|campus|internships?", re.I)


def _host(url: str) -> str:
    try:
        host = (urlsplit(url).hostname or "").lower()
    except ValueError:
        return ""
    return host[4:] if host.startswith("www.") else host


def _in(domain_set: frozenset[str], url: str, reg: str | None) -> bool:
    host = _host(url)
    return (reg in domain_set) or host in domain_set or any(host.endswith("." + d) for d in domain_set)


def is_broker(url: str) -> bool:
    return _in(BROKER_DOMAINS, url, base_domain(url))


def classify_source(url: str, company_domain: str | None, kinds: set[str] | frozenset[str] = frozenset()
                    ) -> SourceType:
    if kinds and set(kinds) == {"user_input"}:
        return SourceType.user_input
    reg = base_domain(url)
    if reg == "linkedin.com":
        return SourceType.linkedin_search_result
    if company_domain and reg == company_domain:
        try:
            path = urlsplit(url).path or ""
        except ValueError:
            path = ""
        host = _host(url)
        if _CAREERS_PATH.search(path) or host.startswith(("careers.", "jobs.")):
            return SourceType.careers_page
        return SourceType.official_site
    if reg in JOB_BOARD_DOMAINS:
        return SourceType.job_board
    if _in(NEWS_DOMAINS, url, reg):
        return SourceType.news
    if _in(FILING_DOMAINS, url, reg):
        return SourceType.filing
    if _in(DIRECTORY_DOMAINS, url, reg):
        return SourceType.directory
    return SourceType.other
