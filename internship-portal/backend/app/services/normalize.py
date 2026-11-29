"""Pure normalization helpers (DATABASE.md §4.1–4.3). No I/O, no network."""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache
from urllib.parse import parse_qsl, unquote, urlencode, urlsplit, urlunsplit

import tldextract

NON_COMPANY_DOMAINS = frozenset({
    "linkedin.com", "lnkd.in", "naukri.com", "indeed.com", "glassdoor.com", "glassdoor.co.in", "internshala.com",
    "unstop.com", "wellfound.com", "angel.co", "instahyre.com", "iimjobs.com", "hirist.tech", "foundit.in",
    "cutshort.io", "apna.co", "greenhouse.io", "lever.co", "myworkdayjobs.com", "workday.com",
    "smartrecruiters.com", "ashbyhq.com", "icims.com", "taleo.net", "successfactors.com", "breezy.hr",
    "zohorecruit.com", "zohorecruit.in", "freshteam.com", "keka.com", "darwinbox.in", "google.com",
    "facebook.com", "x.com", "twitter.com", "instagram.com", "youtube.com", "medium.com", "crunchbase.com",
    "tracxn.com", "wikipedia.org",
})

# Job boards and applicant-tracking systems (RESEARCH_ENGINE.md §4.1 U5).
JOB_BOARD_DOMAINS = frozenset({
    "greenhouse.io", "lever.co", "myworkdayjobs.com", "workday.com", "smartrecruiters.com", "ashbyhq.com",
    "icims.com", "taleo.net", "successfactors.com", "breezy.hr", "zohorecruit.com", "zohorecruit.in",
    "freshteam.com", "keka.com", "darwinbox.in", "naukri.com", "internshala.com", "unstop.com", "wellfound.com",
    "angel.co", "indeed.com", "glassdoor.com", "glassdoor.co.in", "instahyre.com", "iimjobs.com", "hirist.tech",
    "foundit.in", "cutshort.io", "apna.co",
})

TRACKING_PARAMS = frozenset({
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "gclid", "fbclid", "ref", "refid",
    "trk", "trackingid", "src", "source", "lipi", "origin",
})

_LEGAL_SUFFIXES = sorted(
    ["private limited", "pvt ltd", "pvt", "limited", "ltd", "llp", "llc", "inc", "incorporated", "corp",
     "corporation", "plc", "co", "company", "gmbh", "ag", "sa", "bv", "pte", "pty"],
    key=lambda s: -len(s),
)

PLACEHOLDERS = frozenset({
    "not found", "n/a", "na", "unknown", "none", "-", "—", "not available", "not specified",
})


@lru_cache(maxsize=1)
def _extractor() -> tldextract.TLDExtract:
    # Bundled public-suffix snapshot only: no network fetch, no cache writes.
    return tldextract.TLDExtract(suffix_list_urls=(), cache_dir=None)


def _ascii_fold(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def clean_text(value) -> str | None:
    """Trim; placeholders and empty strings become None (V12)."""
    if value is None:
        return None
    if not isinstance(value, str):
        value = str(value)
    value = value.strip()
    if not value or value.lower() in PLACEHOLDERS:
        return None
    return value


def truncate(value: str | None, length: int) -> str | None:
    if value is None:
        return None
    if len(value) <= length:
        return value
    return value[: max(0, length - 1)] + "…"


# --- names ----------------------------------------------------------------------------------

def normalize_company_name(s: str) -> str:
    s = _ascii_fold(s or "").lower().replace("&", " and ")
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    base = s
    if s.startswith("the "):
        s = s[4:]
    changed = True
    while changed and s:
        changed = False
        for suffix in _LEGAL_SUFFIXES:
            if s == suffix:
                break
            if s.endswith(" " + suffix):
                s = s[: -len(suffix) - 1].strip()
                changed = True
                break
        if s.endswith(" and"):
            s = s[:-4].strip()
            changed = True
    return s or base


_HONORIFICS = {"mr", "ms", "mrs", "dr", "ca", "cfa"}
_CREDENTIALS = {"cfa", "ca", "frm", "mba", "cpa", "acca", "phd"}


def normalize_person_name(s: str) -> str:
    s = _ascii_fold(s or "").lower()
    s = re.sub(r"[^a-z ]", " ", s)
    tokens = s.split()
    while len(tokens) > 1 and tokens[0] in _HONORIFICS:
        tokens = tokens[1:]
    while len(tokens) > 1 and tokens[-1] in _CREDENTIALS:
        tokens = tokens[:-1]
    return " ".join(tokens)


def normalize_title(s: str) -> str:
    s = (s or "").lower()
    s = re.sub(r"20\d\d", " ", s)
    s = re.sub(r"\binternships?\b|\binterns\b", "intern", s)
    s = s.replace("&", " and ")
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def normalize_input_text(s: str) -> str:
    """research_jobs.normalized_input: URLs via normalize_url, else lowercase + collapsed whitespace."""
    s = (s or "").strip()
    if is_url_like(s):
        url = s if re.match(r"^https?://", s, re.I) else "https://" + s
        normalized = normalize_url(url)
        if normalized:
            return normalized[:1000]
    return re.sub(r"\s+", " ", s.lower())[:1000]


# --- URLs and domains ---------------------------------------------------------------------------

URL_RE = re.compile(r"^(https?://)?([a-z0-9-]+\.)+[a-z]{2,}(:\d+)?(/\S*)?$", re.I)


def is_url_like(s: str) -> bool:
    return bool(s) and not re.search(r"\s", s) and bool(URL_RE.match(s))


def _host_of(url_or_host: str) -> str | None:
    s = (url_or_host or "").strip()
    if not s:
        return None
    if "://" not in s:
        s = "https://" + s
    try:
        parts = urlsplit(s)
        host = (parts.hostname or "").lower()
    except ValueError:
        return None
    if host.startswith("www."):
        host = host[4:]
    return host or None


def base_domain(url_or_host: str) -> str | None:
    """Registrable domain without the NON_COMPANY filter (e.g. 'greenhouse.io', 'linkedin.com')."""
    host = _host_of(url_or_host)
    if not host:
        return None
    if re.fullmatch(r"[\d.]+", host):
        return host
    ext = _extractor()(host)
    if ext.suffix and ext.domain:
        return f"{ext.domain}.{ext.suffix}"
    labels = [p for p in host.split(".") if p]
    # Unknown TLDs (e.g. reserved test domains): fall back to the last two labels.
    if len(labels) >= 2:
        return ".".join(labels[-2:])
    return None


def registrable_domain(url_or_host: str) -> str | None:
    d = base_domain(url_or_host)
    if d is None or d in NON_COMPANY_DOMAINS:
        return None
    return d


def is_http_url(url: str | None) -> bool:
    return bool(url) and bool(re.match(r"^https?://", url.strip(), re.I))


def normalize_url(url: str | None) -> str | None:
    if not url:
        return None
    url = url.strip()
    try:
        parts = urlsplit(url)
    except ValueError:
        return None
    scheme = (parts.scheme or "").lower()
    if scheme not in ("http", "https"):
        return None
    host = (parts.hostname or "").lower()
    if not host:
        return None
    if host.startswith("www."):
        host = host[4:]
    try:
        port = parts.port
    except ValueError:
        port = None
    netloc = host
    if port and not ((scheme == "http" and port == 80) or (scheme == "https" and port == 443)):
        netloc = f"{host}:{port}"
    path = parts.path or "/"
    query_pairs = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
                   if k.lower() not in TRACKING_PARAMS]

    if host == "linkedin.com" or host.endswith(".linkedin.com"):
        slug = _profile_slug_from_path(path)
        if slug:
            return _linkedin_profile_url(slug, "https://linkedin.com")
        m = re.match(r"^/jobs/view/(?:[^/?#]*-)?(\d{6,})", path)
        if m:
            return f"https://linkedin.com/jobs/view/{m.group(1)}"
        for k, v in parse_qsl(parts.query):
            if k == "currentJobId" and re.fullmatch(r"\d{6,}", v):
                return f"https://linkedin.com/jobs/view/{v}"
        host = "linkedin.com"
        netloc = host

    if len(path) > 1 and path.endswith("/"):
        path = path.rstrip("/") or "/"
    query = urlencode(sorted(query_pairs))
    return urlunsplit((scheme, netloc, path, query, ""))


def _profile_slug_from_path(path: str) -> str | None:
    """`/in/<slug>` -> `<slug>`. Old-style `/pub/<name>/<a>/<b>/<c>` keeps its whole identity (`pub/<name>/<a>/<b>/<c>`),
    so namesakes that only differ in the id segments stay apart. `/pub/dir/...` is a directory search, not a profile."""
    m = re.match(r"^/in/([^/?#]+)", path or "")
    if m:
        return unquote(m.group(1)).strip().lower() or None
    m = re.match(r"^/pub/([^/?#]+)((?:/[^/?#]+)*)", path or "")
    if m:
        name = unquote(m.group(1)).strip().lower()
        if not name or name == "dir":
            return None
        ids = [unquote(p).strip().lower() for p in m.group(2).split("/") if p.strip()]
        return "/".join(["pub", name, *ids])
    return None


def _linkedin_profile_url(slug: str, origin: str) -> str:
    return f"{origin}/{slug}" if slug.startswith("pub/") else f"{origin}/in/{slug}"


def linkedin_profile_slug(url: str | None) -> str | None:
    """Slug of a linkedin.com/in/<slug> URL (or `pub/<name>/<ids>` for old /pub/ URLs), lowercased; None otherwise."""
    if not url:
        return None
    s = url.strip()
    if "://" not in s:
        s = "https://" + s
    try:
        parts = urlsplit(s)
    except ValueError:
        return None
    host = (parts.hostname or "").lower()
    if not (host == "linkedin.com" or host.endswith(".linkedin.com")):
        return None
    return _profile_slug_from_path(parts.path or "")


def canonical_linkedin_profile_url(slug: str) -> str:
    return _linkedin_profile_url(slug, "https://www.linkedin.com")


_GENERIC_LISTING = ("/careers", "/jobs", "/openings", "/internships", "/opportunities", "/join-us", "/students",
                    "/early-careers")


def is_posting_specific(url: str | None, careers_url: str | None = None) -> bool:
    if not url:
        return False
    norm = normalize_url(url)
    if not norm:
        return False
    parts = urlsplit(norm)
    path = parts.path or "/"
    if path in ("", "/"):
        return False
    if careers_url and norm == normalize_url(careers_url):
        return False
    lowered = path.lower().rstrip("/")
    if any(lowered.endswith(seg) for seg in _GENERIC_LISTING):
        return False
    target = path + ("?" + parts.query if parts.query else "")
    if re.search(r"\d{4,}", target):
        return True
    if any(seg.count("-") >= 3 for seg in path.split("/")):
        return True
    return base_domain(norm) in JOB_BOARD_DOMAINS


def email_domain(email: str) -> str:
    return email.rsplit("@", 1)[-1].lower() if "@" in email else ""
