"""Deterministic validation V1–V17 (RESEARCH_ENGINE.md §8). Runs before any DB write.

Anything that fails is dropped or downgraded and recorded as a job warning. Code enforcement wins over
whatever the model wrote.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date
from urllib.parse import urlsplit

from app.config import Settings
from app.models.enums import HiringStatus, OpportunityStatus, RoleFamily, SourceType, VerificationStatus
from app.research.ledger import LedgerEntry, SourceLedger
from app.research.schemas import CompanyExtraction, CompanyX, OpportunityX, PeopleExtraction, PersonX
from app.research.source_types import classify_source
from app.services.normalize import (
    NON_COMPANY_DOMAINS,
    base_domain,
    canonical_linkedin_profile_url,
    clean_text,
    email_domain,
    is_posting_specific,
    linkedin_profile_slug,
    normalize_company_name,
    normalize_person_name,
    normalize_title,
    normalize_url,
    registrable_domain,
    truncate,
)
from app.services.scoring import clamp_score, opportunity_score

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
PATTERN_RE = re.compile(r"^((?:\{first\}|\{last\}|\{f\}|\{l\}|[._-])+)@([A-Za-z0-9.-]+\.[A-Za-z]{2,})$")
# Whole email addresses inside free text: the local part may not continue to the left, and the domain may not
# continue to the right (so "a.sharma@acme.com.au" is never read as "a.sharma@acme.com", nor "rverma@" as "verma@").
_EMAIL_LEFT = r"(?<![A-Za-z0-9._%+\-])"
_EMAIL_RIGHT = r"(?![A-Za-z0-9\-]|\.[A-Za-z0-9])"
EMAIL_FIND_RE = re.compile(_EMAIL_LEFT + r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}"
                           + _EMAIL_RIGHT)
FREE_MAIL_DOMAINS = frozenset({
    "gmail.com", "googlemail.com", "yahoo.com", "yahoo.co.in", "yahoo.in", "ymail.com", "rocketmail.com",
    "outlook.com", "outlook.in", "hotmail.com", "hotmail.co.in", "live.com", "live.in", "msn.com", "icloud.com",
    "me.com", "mac.com", "aol.com", "proton.me", "protonmail.com", "pm.me", "rediffmail.com", "rediff.com",
    "zoho.com", "zohomail.com", "zohomail.in", "gmx.com", "gmx.net", "mail.com", "yandex.com", "yandex.ru",
    "tutanota.com", "tuta.io", "hey.com", "fastmail.com", "inbox.com", "sify.com",
})
# Country calling codes that may differ between the model's number and the page (longest first). Only stripped when
# the number carries an explicit international prefix (+ or 00).
_COUNTRY_CODES = ("971", "966", "974", "852", "353", "91", "44", "65", "61", "49", "33", "81", "86", "41", "31",
                  "60", "62", "1")
PHONE_FIND_RE = re.compile(r"(?<![\d+])(?:\+|00)?\d[\d \t\u00a0\u2009\u202f().\-\u2010-\u2013/]{5,}\d(?!\d)")
_DATE_CAND_RE = re.compile(r"(?<![\d+])(\d{1,4})([-/.])(\d{1,2})\2(\d{2,4})(?!\d)")
NAME_WINDOW = 3  # first and last name may be at most this many words apart (middle names, initials)

COMPANY_LENGTHS = {"name": 255, "website": 500, "linkedin_url": 500, "industry": 255, "company_size": 100,
                   "headquarters": 255, "careers_url": 1000}
OPP_LENGTHS = {"title": 300, "location": 255, "duration": 100, "stipend": 150, "deadline_text": 100,
               "application_url": 1000}
CONTACT_LENGTHS = {"full_name": 200, "designation": 255, "department": 255, "location": 255}
FACT_FIELD_MAP = {"official_name": "name"}


@dataclass
class VContext:
    ledger: SourceLedger
    settings: Settings
    today: date
    input_type: str
    input_url: str | None = None
    warnings: list[str] = field(default_factory=list)
    pending: list[str] = field(default_factory=list)
    cache: dict = field(default_factory=dict, repr=False)

    def warn(self, msg: str) -> None:
        if msg not in self.warnings:
            self.warnings.append(msg)


@dataclass
class ValidOpportunity:
    data: dict
    source_ids: list[str]


@dataclass
class ValidCompany:
    data: dict
    is_primary: bool
    existence_ids: list[str]
    fact_sources: dict[str, list[str]]
    opportunities: list[ValidOpportunity]


@dataclass
class ValidSimilar:
    name: str
    website: str | None
    domain: str | None
    reason: str | None
    source_ids: list[str]


@dataclass
class ValidPerson:
    data: dict
    role_ids: list[str]
    linkedin_id: str | None
    email_source: tuple[str, str] | None  # (ledger id, snippet)
    pattern_source: tuple[str, str] | None
    phone_source: tuple[str, str] | None
    is_submitted: bool


@dataclass
class EmailPattern:
    pattern: str
    domain: str
    evidence_example: str
    source_id: str
    snippet: str


# --- helpers ------------------------------------------------------------------------------------------

def _txt(value, length: int | None = None) -> str | None:
    v = clean_text(value)
    return truncate(v, length) if (v and length) else v


def _list(values, limit: int = 30, length: int = 300) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for v in values or []:
        c = clean_text(v)
        if not c:
            continue
        k = " ".join(c.split()).lower()
        if k in seen:
            continue
        seen.add(k)
        out.append(truncate(c, length))
        if len(out) >= limit:
            break
    return out


def valid_ids(ids: list[str], v: VContext, *, allow_user_input: bool = False) -> list[str]:
    out = []
    for sid in ids or []:
        e = v.ledger.get(sid)
        if e is None:
            continue
        if e.is_user_input_only and not allow_user_input:
            continue
        if sid not in out:
            out.append(sid)
    return out


def _snippet(e: LedgerEntry, needle: str | None = None) -> str:
    if needle and e.text:
        if "@" in needle:
            m = re.compile(_EMAIL_LEFT + re.escape(needle) + _EMAIL_RIGHT, re.I).search(e.text)
            idx = m.start() if m else -1
        else:
            idx = e.text.lower().find(needle.lower())
        if idx >= 0:
            start = max(0, e.text.rfind("\n", 0, idx) + 1)
            stop = e.text.find("\n", idx)
            line = e.text[start: stop if stop >= 0 else len(e.text)].strip()
            return line[:500]
    if e.snippets:
        return e.snippets[0][:500]
    return (e.title or "")[:500]


def emails_in(text: str | None) -> set[str]:
    """Every complete email address in free text, lowercased."""
    return {m.group(0).lower() for m in EMAIL_FIND_RE.finditer(text or "")}


def _entry_emails(e: LedgerEntry, v: VContext) -> set[str]:
    key = ("emails", e.id)
    if key not in v.cache:
        v.cache[key] = emails_in(e.readable())
    return v.cache[key]


def _find_email(address: str, ids: list[str], v: VContext) -> LedgerEntry | None:
    """Exact (case-insensitive) match of a whole address extracted from the evidence, never a substring (F3/V8)."""
    a = address.strip().lower()
    for sid in ids:
        e = v.ledger.get(sid)
        if e is not None and a in _entry_emails(e, v):
            return e
    for e in v.ledger.entries:
        if not e.is_user_input_only and a in _entry_emails(e, v):
            return e
    return None


# --- names and titles in evidence text ------------------------------------------------------------------------

_WORD_RE = re.compile(r"[a-z]+(?:['\u2019\-][a-z]+)*")


def _fold(s: str | None) -> str:
    folded = "".join(c for c in unicodedata.normalize("NFKD", s or "") if not unicodedata.combining(c)).lower()
    return re.sub(r"(?<=[a-z])&(?=[a-z])", "", folded)  # "M&A" -> "ma", "R&D" -> "rd"


def _word_positions(text: str | None) -> dict[str, list[int]]:
    """Word -> positions. Hyphenated/apostrophe words are indexed joined ("ver-ma" -> "verma") and by part."""
    pos: dict[str, list[int]] = {}
    for i, m in enumerate(_WORD_RE.finditer(_fold(text))):
        w = m.group(0)
        joined = re.sub(r"[^a-z]", "", w)
        forms = {joined, _stem(joined)}
        if joined != w:
            for part in re.split(r"[^a-z]+", w):
                if part:
                    forms |= {part, _stem(part)}
        for f in forms:
            pos.setdefault(f, []).append(i)
    return pos


def _entry_words(e: LedgerEntry, v: VContext) -> dict[str, list[int]]:
    key = ("words", e.id)
    if key not in v.cache:
        v.cache[key] = _word_positions(e.readable())
    return v.cache[key]


def _near(pos: dict[str, list[int]], tokens: list[str], window: int) -> bool:
    """All tokens occur, and some occurrence of the first token has every other token within `window` words."""
    if not tokens or any(t not in pos for t in tokens):
        return False
    rest = [t for t in tokens[1:] if t != tokens[0]]
    return any(all(any(abs(p - q) <= window for q in pos[t]) for t in rest) for p in pos[tokens[0]])


def name_in_words(full_name: str, pos: dict[str, list[int]]) -> bool:
    """The person's folded first and last name tokens appear close together (case- and accent-insensitive)."""
    tokens = name_tokens(full_name)
    if not tokens:
        return False
    return _near(pos, [tokens[0], tokens[-1]], NAME_WINDOW)


def name_in_text(full_name: str, text: str | None) -> bool:
    return name_in_words(full_name, _word_positions(text))


_INTERN_FORMS = {"intern", "interns", "internship", "internships", "internee", "internees"}
_TITLE_STOP = {"a", "an", "the", "and", "or", "of", "for", "in", "at", "to", "with", "on", "by", "from", "cum", "via"}
_TITLE_GENERIC = {"intern", "trainee", "programme", "program", "role", "position", "opening", "opportunity", "job",
                  "vacancy", "summer", "winter", "spring", "autumn", "fall", "off", "cycle", "offcycle", "full",
                  "time", "part", "paid", "unpaid", "remote", "hybrid", "onsite", "new"}


def _stem(w: str) -> str:
    if w in _INTERN_FORMS:
        return "intern"
    if w.endswith("ies") and len(w) > 4:
        return w[:-3] + "y"
    if w.endswith("s") and not w.endswith("ss") and len(w) > 3:
        return w[:-1]
    return w


def title_tokens(title: str) -> list[str]:
    """Key tokens of an opportunity title: stemmed words minus stopwords and generic internship words."""
    words = [_stem(p) for w in _WORD_RE.findall(_fold(title)) for p in re.split(r"[^a-z]+", w) if p]
    words = [w for w in words if w not in _TITLE_STOP]
    key = [w for w in words if w not in _TITLE_GENERIC and len(w) >= 2]
    out: list[str] = []
    for w in key or words:
        if w not in out:
            out.append(w)
    return out


def title_in_words(title: str, pos: dict[str, list[int]]) -> bool:
    tokens = title_tokens(title)
    return _near(pos, tokens, max(6, len(tokens) + 4))


def _linkedin_matches_name(full_name: str, slug: str, entry: LedgerEntry | None) -> bool:
    """The profile slug or its search-result title contains the person's last name."""
    tokens = name_tokens(full_name)
    if not tokens:
        return False
    first, last = tokens[0], tokens[-1]
    slug_words = re.findall(r"[a-z]+", _fold(slug))
    joined = "".join(slug_words)
    if last in slug_words or (len(last) >= 4 and last in joined) or (first + last) in joined or (last + first) in joined:
        return True
    return bool(entry is not None and entry.title and last in _word_positions(entry.title))


def _source_type(e: LedgerEntry, company_domain: str | None) -> SourceType:
    return classify_source(e.url, company_domain, e.kinds)


def validate_website(raw: str, v: VContext) -> tuple[str | None, str | None]:
    """V2: http(s), registrable domain seen in a fetched/search_result entry, not a non-company domain."""
    s = (raw or "").strip()
    if not s:
        return None, None
    if not re.match(r"^https?://", s, re.I):
        if re.match(r"^[a-z]+:", s, re.I):
            return None, None
        s = "https://" + s
    try:
        host = (urlsplit(s).hostname or "").lower()
    except ValueError:
        return None, None
    if not host:
        return None, None
    reg = base_domain(host)
    if not reg or reg in NON_COMPANY_DOMAINS:
        return None, None
    if reg not in v.ledger.domains({"fetched", "search_result"}):
        v.warn(f"Dropped website {raw}: its domain never appeared in a retrieved source")
        return None, None
    return f"https://{host}", registrable_domain(host)


def _ledger_url(raw: str, v: VContext) -> str | None:
    if not raw:
        return None
    e = v.ledger.by_url(raw)
    if e is not None:
        return e.url
    if v.input_url and normalize_url(raw) and normalize_url(raw) == normalize_url(v.input_url):
        return v.input_url
    return None


def _date(value: str) -> date | None:
    try:
        return date.fromisoformat((value or "").strip())
    except ValueError:
        return None


# --- companies and opportunities ----------------------------------------------------------------------

def validate_opportunity(ox: OpportunityX, company_domain: str | None, careers_url: str | None,
                         v: VContext) -> ValidOpportunity | None:
    title = _txt(ox.title, 300)
    if not title:  # V5
        v.warn("Dropped an opportunity without a title")
        return None
    ids = valid_ids(ox.source_ids, v)
    if not ids:  # V1
        v.warn(f"Dropped opportunity '{title}': no retrieved source supports it")
        return None
    entries = [v.ledger.get(i) for i in ids]
    # V3 application_url
    app_url = _ledger_url(ox.application_url, v)
    if not app_url:
        first = entries[0]
        if _source_type(first, company_domain) in (SourceType.careers_page, SourceType.job_board):
            app_url = first.url
    # V4
    deadline = _date(ox.deadline)
    deadline_text = _txt(ox.deadline_text, 100)
    if ox.deadline and deadline is None and not deadline_text:
        deadline_text = _txt(ox.deadline, 100)
    status = ox.status
    # The title itself must be evidenced: its key words appear together in a cited source's readable text.
    title_ok = any(title_in_words(title, _entry_words(e, v)) for e in entries)
    if not title_ok and status != OpportunityStatus.unverified:
        status = OpportunityStatus.unverified.value
        v.warn(f"'{title}': the title does not appear in its sources; status set to Unverified")
    if status == OpportunityStatus.currently_open and deadline and deadline < v.today:
        status = OpportunityStatus.closed.value
        v.warn(f"'{title}': deadline {deadline.isoformat()} has passed; status set to Closed")
    if status in (OpportunityStatus.currently_open, OpportunityStatus.not_yet_open):
        if all(_source_type(e, company_domain) == SourceType.linkedin_search_result for e in entries):
            status = OpportunityStatus.unverified.value
            v.warn(f"'{title}': only LinkedIn search results support it; status set to Unverified")
    score = opportunity_score(ox.relevance_score, ox.role_family)  # V13
    url_key = normalize_url(app_url) if app_url and is_posting_specific(app_url, careers_url) else None
    data = {
        "title": title,
        "normalized_title": normalize_title(title)[:300] or title.lower()[:300],
        "domain": ox.domain,
        "role_family": ox.role_family,
        "description": _txt(ox.description, 4000),
        "qualifications": _txt(ox.qualifications),
        "required_skills": _list(ox.required_skills),
        "preferred_education": _txt(ox.preferred_education),
        "location": _txt(ox.location, 255),
        "duration": _txt(ox.duration, 100),
        "stipend": _txt(ox.stipend, 150),
        "deadline": deadline,
        "deadline_text": deadline_text,
        "application_url": truncate(app_url, 1000) if app_url else None,
        "application_url_key": url_key[:1000] if url_key else None,
        "status": status,
        "status_evidence": _txt(ox.status_evidence, 500),
        "season": ox.season,
        "accessibility": ox.accessibility,
        "relevance_score": score,
        "relevance_explanation": _txt(ox.relevance_explanation),
        "source_url": entries[0].url[:1000],
    }
    return ValidOpportunity(data=data, source_ids=ids)


def _news(items, v: VContext) -> list[dict]:
    out = []
    for item in items or []:
        title = _txt(item.title, 300)
        e = v.ledger.get(item.source_id)
        if not title or e is None or e.is_user_input_only:
            continue
        d = _date(item.date)
        out.append({"title": title, "date": d.isoformat() if d else "", "url": e.url})
    out.sort(key=lambda x: x["date"], reverse=True)
    return out[:5]


def validate_company(cx: CompanyX, v: VContext, *, is_primary: bool) -> ValidCompany | None:
    name = _txt(cx.official_name, 255)
    website, domain = validate_website(cx.website, v)
    fact_sources: dict[str, list[str]] = {}
    for fs in cx.fact_sources:
        ids = valid_ids(fs.source_ids, v, allow_user_input=False)
        if ids:
            f = FACT_FIELD_MAP.get(fs.field, fs.field)
            fact_sources.setdefault(f, [])
            fact_sources[f] += [i for i in ids if i not in fact_sources[f]]
    existence: list[str] = []
    for ids in fact_sources.values():
        existence += [i for i in ids if i not in existence]
    if not existence and domain:
        match = next((e for e in v.ledger.entries
                      if e.kinds & {"fetched", "search_result"} and base_domain(e.url) == domain), None)
        if match:
            existence.append(match.id)
    if not name or not existence:
        if not is_primary:
            v.warn(f"Dropped company '{name or cx.official_name}': no retrieved source supports it")
        return None

    careers_url = _ledger_url(cx.careers_url, v)
    linkedin_url = None
    if cx.linkedin_company_source_id:
        e = v.ledger.get(cx.linkedin_company_source_id)
        if e is not None and re.search(r"linkedin\.com/company/", e.url, re.I):
            linkedin_url = e.url
    data = {
        "name": name,
        "normalized_name": normalize_company_name(name)[:255],
        "website": website,
        "domain": domain,
        "linkedin_url": truncate(linkedin_url, 500) if linkedin_url else None,
        "industry": _txt(cx.industry, 255),
        "company_size": _txt(cx.company_size, 100),
        "headquarters": _txt(cx.headquarters, 255),
        "office_locations": _list(cx.office_locations),
        "india_presence": cx.india_presence,
        "description": _txt(cx.description),
        "core_business": _txt(cx.core_business),
        "relevant_departments": _list(cx.relevant_departments),
        "finance_divisions": _list(cx.finance_divisions),
        "hiring_status": cx.hiring_status,
        "internship_availability": _txt(cx.internship_availability),
        "runs_internship_program": cx.runs_internship_program,
        "careers_url": truncate(careers_url, 1000) if careers_url else None,
        "recruitment_updates": _news(cx.recruitment_updates, v),
        "recent_announcements": _news(cx.recent_announcements, v),
        "domain_fit_score": clamp_score(cx.domain_fit_score),
        "domain_fit_explanation": _txt(cx.domain_fit_explanation),
        "research_notes": _txt(cx.research_notes),
    }
    opps: list[ValidOpportunity] = []
    for ox in cx.opportunities:
        vo = validate_opportunity(ox, domain, careers_url, v)
        if vo is not None:
            opps.append(vo)
    opps = _dedupe_opportunities(opps)
    if len(opps) > 15:  # V5
        opps.sort(key=lambda o: -(o.data["relevance_score"] or 0))
        v.warn(f"Kept the 15 most relevant of {len(opps)} opportunities for {name}")
        opps = opps[:15]
    _validate_hiring_status(data, fact_sources, opps, name, v)
    return ValidCompany(data=data, is_primary=is_primary, existence_ids=existence, fact_sources=fact_sources,
                        opportunities=opps)


_LIVE_STATUSES = {OpportunityStatus.currently_open.value, OpportunityStatus.not_yet_open.value}
_RELEVANT_FAMILIES = {RoleFamily.target.value, RoleFamily.adjacent.value}


def _validate_hiring_status(data: dict, fact_sources: dict[str, list[str]], opps: list[ValidOpportunity], name: str,
                            v: VContext) -> None:
    """F6: `actively_hiring_interns` needs ≥ 1 surviving target/adjacent opening that is open or not yet open; any
    other non-unknown value needs a ledger source in fact_sources["hiring_status"]. Otherwise -> unknown."""
    hs = str(data.get("hiring_status") or HiringStatus.unknown.value)
    if hs == HiringStatus.unknown.value:
        return
    if hs == HiringStatus.actively_hiring_interns.value:
        live = [o for o in opps if str(o.data["role_family"]) in _RELEVANT_FAMILIES
                and str(o.data["status"]) in _LIVE_STATUSES]
        if live:
            ids = fact_sources.setdefault("hiring_status", [])
            ids += [i for o in live for i in o.source_ids if i not in ids]
            return
        v.warn(f"{name}: no evidenced open target or adjacent internship survived validation; "
               f"Hiring status set to Unknown")
    elif not fact_sources.get("hiring_status"):
        v.warn(f"{name}: hiring status '{hs}' has no supporting source; Hiring status set to Unknown")
    else:
        return
    data["hiring_status"] = HiringStatus.unknown.value
    fact_sources.pop("hiring_status", None)


def _dedupe_opportunities(opps: list[ValidOpportunity]) -> list[ValidOpportunity]:
    out: list[ValidOpportunity] = []
    for o in opps:  # V15: same url key or same normalized title -> keep the one with more sources
        hit = next((x for x in out if (o.data["application_url_key"] and
                                       x.data["application_url_key"] == o.data["application_url_key"])
                    or x.data["normalized_title"] == o.data["normalized_title"]), None)
        if hit is None:
            out.append(o)
            continue
        keep, other = (hit, o) if len(hit.source_ids) >= len(o.source_ids) else (o, hit)
        keep.source_ids = keep.source_ids + [i for i in other.source_ids if i not in keep.source_ids]
        keep.data["required_skills"] = _list(keep.data["required_skills"] + other.data["required_skills"])
        if keep is o:
            out[out.index(hit)] = o
    return out


@dataclass
class CompanyValidation:
    primary: ValidCompany | None
    secondaries: list[ValidCompany]
    similar: list[ValidSimilar]
    resolved: bool
    candidates: list[str]


def validate_company_extraction(ex: CompanyExtraction, v: VContext, *, discovery: bool) -> CompanyValidation:
    candidates = [f"{c.name} ({c.description})" if c.description else c.name
                  for c in ex.target_resolution.candidates if c.name]
    resolved = ex.target_resolution.status == "resolved" and bool(ex.companies)
    if not resolved:
        return CompanyValidation(None, [], [], False, candidates)
    companies = list(ex.companies)
    primary_idx = next((i for i, c in enumerate(companies) if c.is_primary), 0)
    if not discovery:
        companies = [companies[primary_idx]]
        primary_idx = 0
    primary = validate_company(companies[primary_idx], v, is_primary=True)
    secondaries: list[ValidCompany] = []
    if discovery:
        for i, cx in enumerate(companies):
            if i == primary_idx:
                continue
            vc = validate_company(cx, v, is_primary=False)
            if vc is not None:
                if primary and (vc.data["normalized_name"] == primary.data["normalized_name"] or
                                (vc.data["domain"] and vc.data["domain"] == primary.data["domain"])):
                    continue
                secondaries.append(vc)
        secondaries = secondaries[: max(0, v.settings.research_discovery_max_companies - 1)]
    similar = validate_similar(ex, v, [c for c in [primary, *secondaries] if c])
    return CompanyValidation(primary, secondaries, similar, primary is not None, candidates)


def validate_similar(ex: CompanyExtraction, v: VContext, companies: list[ValidCompany]) -> list[ValidSimilar]:
    names = {c.data["normalized_name"] for c in companies}
    domains = {c.data["domain"] for c in companies if c.data["domain"]}
    out: list[ValidSimilar] = []
    for sc in ex.similar_companies:  # V17
        name = _txt(sc.name, 255)
        ids = valid_ids(sc.source_ids, v)
        if not name or not ids:
            if name:
                v.warn(f"Dropped similar company '{name}': no retrieved source")
            continue
        website, domain = validate_website(sc.website, v)
        norm = normalize_company_name(name)
        if norm in names or (domain and domain in domains):
            continue
        if any(normalize_company_name(o.name) == norm for o in out):
            continue
        names.add(norm)
        if domain:
            domains.add(domain)
        out.append(ValidSimilar(name=name, website=website, domain=domain, reason=_txt(sc.reason), source_ids=ids))
        if len(out) >= v.settings.research_max_similar_companies:  # V14
            break
    return out


# --- people ----------------------------------------------------------------------------------------------

def validate_pattern(ex: PeopleExtraction, v: VContext, company_domain: str | None = None) -> EmailPattern | None:
    p = ex.email_pattern
    pattern = (p.pattern or "").strip()
    example = (p.evidence_example or "").strip()
    if not pattern:
        return None
    m = PATTERN_RE.match(pattern)
    if not m or not re.search(r"\{(first|last|f|l)\}", m.group(1)):
        v.warn(f"Ignored email pattern '{pattern}': only {{first}}, {{last}}, {{f}}, {{l}} and . _ - are allowed")
        return None
    local_tpl, pdomain = m.group(1), m.group(2).lower()
    if pdomain in FREE_MAIL_DOMAINS or base_domain(pdomain) in FREE_MAIL_DOMAINS:
        v.warn(f"Ignored email pattern '{pattern}': {pdomain} is a free-mail domain, not the company's own")
        return None
    if not company_domain:
        v.warn(f"Ignored email pattern '{pattern}': the company's own domain is unknown")
        return None
    if pdomain != company_domain and not pdomain.endswith("." + company_domain):
        v.warn(f"Ignored email pattern '{pattern}': {pdomain} is not the company's domain ({company_domain})")
        return None
    if not EMAIL_RE.match(example):
        v.warn(f"Ignored email pattern '{pattern}': no real example address")
        return None
    if email_domain(example) != pdomain:
        v.warn(f"Ignored email pattern '{pattern}': the example address is on a different domain")
        return None
    shape = "".join({"{first}": "[a-z]+", "{last}": "[a-z]+", "{f}": "[a-z]", "{l}": "[a-z]"}.get(t, re.escape(t))
                    for t in re.findall(r"\{first\}|\{last\}|\{f\}|\{l\}|.", local_tpl))
    if not re.fullmatch(shape, example.split("@")[0].lower()):
        v.warn(f"Ignored email pattern '{pattern}': it does not match the example {example}")
        return None
    e = _find_email(example, valid_ids(p.evidence_source_ids, v), v)
    if e is None:
        v.warn(f"Ignored email pattern '{pattern}': example {example} not found in any retrieved source text")
        return None
    return EmailPattern(pattern=pattern, domain=pdomain, evidence_example=example, source_id=e.id,
                        snippet=_snippet(e, example))


_HONORIFICS = {"mr", "ms", "mrs", "dr", "ca", "cfa"}
_CREDENTIALS = {"cfa", "ca", "frm", "mba", "cpa", "acca", "phd"}


def name_tokens(full_name: str) -> list[str]:
    """ASCII-fold, lowercase, split on whitespace/commas, keep letters only per token (so 'Ver-ma' -> 'verma')."""
    folded = "".join(c for c in unicodedata.normalize("NFKD", full_name or "") if not unicodedata.combining(c))
    tokens = [re.sub(r"[^a-z]", "", t) for t in re.split(r"[\s,]+", folded.lower())]
    tokens = [t for t in tokens if t]
    while len(tokens) > 1 and tokens[0] in _HONORIFICS:
        tokens = tokens[1:]
    while len(tokens) > 1 and tokens[-1] in _CREDENTIALS:
        tokens = tokens[:-1]
    return tokens


def apply_pattern(pattern: str, full_name: str) -> str | None:
    tokens = name_tokens(full_name)
    if not tokens:
        return None
    needs_last = "{last}" in pattern or "{l}" in pattern
    if needs_last and len(tokens) < 2:
        return None
    first, last = tokens[0], tokens[-1]
    return (pattern.replace("{first}", first).replace("{last}", last).replace("{f}", first[0])
            .replace("{l}", last[0])).lower()


def _phone_digits(s: str) -> str:
    s = s.strip()
    return ("+" if s.startswith("+") else "") + re.sub(r"\D", "", s)


def _national(digits: str) -> str:
    """Strip only a known country code (when written with + or 00) or a single trunk 0, e.g. +91 / 0 for India."""
    intl = digits.startswith("+")
    d = digits.lstrip("+")
    if not intl and d.startswith("00"):
        intl, d = True, d[2:]
    if intl:
        cc = next((c for c in _COUNTRY_CODES if d.startswith(c) and len(d) - len(c) >= 6), None)
        return d[len(cc):] if cc else d
    if d.startswith("0"):
        return d[1:]
    if len(d) == 12 and d.startswith("91"):  # Indian number written with its country code but without "+"
        return d[2:]
    return d


def _is_date(a: str, b: str, c: str) -> bool:
    x, y, z = int(a), int(b), int(c)
    if len(a) == 4:  # YYYY-MM-DD
        return 1900 <= x <= 2100 and 1 <= y <= 12 and len(c) <= 2 and 1 <= z <= 31
    if len(a) <= 2 and (len(c) == 2 or (len(c) == 4 and 1900 <= z <= 2100)):  # DD-MM-YYYY, MM/DD/YY, ...
        return 1 <= x <= 31 and 1 <= y <= 31 and (x <= 12 or y <= 12)
    return False


def phone_numbers_in(text: str | None) -> list[tuple[str, str]]:
    """Phone-like numbers in text as (digits with leading + kept, raw text), ignoring date-like patterns."""
    scrubbed = _DATE_CAND_RE.sub(lambda m: " ; " if _is_date(m.group(1), m.group(3), m.group(4)) else m.group(0),
                                 text or "")
    out = []
    for m in PHONE_FIND_RE.finditer(scrubbed):
        found = _phone_digits(m.group(0))
        if 8 <= len(found.lstrip("+")) <= 15:
            out.append((found, m.group(0).strip()))
    return out


def _phone_match(digits: str, text: str | None) -> tuple[str, str] | None:
    """(digits, raw) of the number as published on the page when its digits equal `digits` (country code aside)."""
    want = _national(digits)
    if len(want) < 6:
        return None
    for found, raw in phone_numbers_in(text):
        if _national(found) == want:
            return found, raw
    return None


def validate_person(px: PersonX, v: VContext, company_domain: str | None, pattern: EmailPattern | None
                    ) -> ValidPerson | None:
    name = _txt(px.full_name, 200)
    if not name:
        return None
    is_submitted = bool(px.is_submitted_person)
    role_ids = valid_ids(px.role_evidence_source_ids, v)  # V1 / V6
    if not role_ids:
        v.warn(f"Dropped {name}: no retrieved source shows their current role")
        if is_submitted:
            v.pending.append(f"Could not confirm {name}'s current role from public sources.")
        return None
    # V6: a cited source only counts if it actually names the person (first + last name, close together).
    named = [sid for sid in role_ids if name_in_words(name, _entry_words(v.ledger.get(sid), v))]
    if not named:
        v.warn(f"Dropped {name}: their name does not appear in any cited source")
        if is_submitted:
            v.pending.append(f"Could not confirm {name}'s current role from public sources.")
        return None
    role_ids = named

    # V7 LinkedIn
    linkedin_id, slug, linkedin_url = None, None, None
    allow_ui = is_submitted and v.input_type == "linkedin_profile_url"
    lid = px.linkedin_source_id
    entry = v.ledger.get(lid) if lid else None
    if entry is None and allow_ui and v.input_url:
        entry = v.ledger.by_url(v.input_url)
    if entry is not None and (not entry.is_user_input_only or allow_ui):
        s = linkedin_profile_slug(entry.url)
        if s and _linkedin_matches_name(name, s, entry):
            linkedin_id, slug, linkedin_url = entry.id, s, canonical_linkedin_profile_url(s)
        elif s:
            v.warn(f"Ignored LinkedIn URL for {name}: the profile does not match their name")
    elif lid:
        v.warn(f"Ignored LinkedIn URL for {name}: it was not in the retrieved sources")

    # V8 / V9 email
    email, status, email_url, email_pattern = None, VerificationStatus.not_available.value, None, None
    email_source = pattern_source = None
    raw_email = (px.email or "").strip()
    want = px.email_status
    if want in ("verified", "public_unverified") and raw_email:
        found = None
        if EMAIL_RE.match(raw_email):
            found = _find_email(raw_email, valid_ids(px.email_source_ids, v, allow_user_input=False), v)
        if found is not None:
            src_dom = base_domain(found.url)
            own = src_dom and (src_dom == company_domain or src_dom == email_domain(raw_email))
            email = raw_email.lower()
            status = "verified" if own else "public_unverified"
            email_url = found.url
            email_source = (found.id, _snippet(found, raw_email))
        else:
            v.warn(f"Dropped email for {name}: address not found in any retrieved source text")
            want = "estimated" if pattern else "not_available"
    if want == "estimated" and email is None:
        if pattern is None:
            if raw_email:
                v.warn(f"Dropped estimated email for {name}: no proven company email pattern")
        else:
            computed = apply_pattern(pattern.pattern, name)
            if computed and EMAIL_RE.match(computed):
                evidence = v.ledger.get(pattern.source_id)
                email, status = computed, "estimated"
                email_pattern = pattern.pattern[:100]
                email_url = evidence.url if evidence else None
                pattern_source = (pattern.source_id, pattern.snippet)
                if raw_email and raw_email.lower() != computed:
                    v.warn(f"Recomputed estimated email for {name} from the proven pattern")
            else:
                v.warn(f"Could not estimate an email for {name} from the pattern")
    if email is None:
        status = "not_available"
        email_url = email_pattern = None

    # V10 phone
    phone, phone_status, phone_url, phone_source = None, "not_available", None, None
    raw_phone = (px.phone or "").strip()
    if raw_phone and clean_text(raw_phone):
        digits = _phone_digits(raw_phone)
        if 8 <= len(digits.lstrip("+")) <= 15:
            for sid in valid_ids(px.phone_source_ids, v):
                e = v.ledger.get(sid)
                if _source_type(e, company_domain) != SourceType.official_site:
                    continue
                match = _phone_match(digits, e.readable())
                if match:  # store the digits exactly as published on the page
                    phone, phone_status, phone_url = match[0], "verified", e.url
                    phone_source = (e.id, _snippet(e, match[1]))
                    break
        if phone is None:
            v.warn(f"Dropped phone for {name}: not published on the company's own site")

    # V11 other contacts
    others = []
    for oc in px.other_contacts:
        value = (oc.value or "").strip()
        e = v.ledger.get(oc.source_id)
        if not value or "@" in value or e is None:
            continue
        if value.lower() in e.readable().lower() or normalize_url(value) == e.key:
            others.append({"label": _txt(oc.label, 100) or "Link", "value": value[:300], "url": e.url})

    score = clamp_score(px.relevance_score)  # V13
    data = {
        "full_name": name,
        "normalized_name": normalize_person_name(name)[:200] or name.lower()[:200],
        "designation": _txt(px.designation, 255),
        "department": _txt(px.department, 255),
        "role_category": px.role_category,
        "seniority": px.seniority,
        "location": _txt(px.location, 255),
        "linkedin_url": linkedin_url,
        "linkedin_slug": slug[:200] if slug else None,
        "professional_email": email[:320] if email else None,
        "email_status": status,
        "email_source_url": email_url[:1000] if email_url else None,
        "email_pattern": email_pattern,
        "phone": phone,
        "phone_status": phone_status,
        "phone_source_url": phone_url[:1000] if phone_url else None,
        "other_contacts": others[:30],
        "background": _txt(px.background),
        "previous_experience": _list(px.previous_experience),
        "education": _list(px.education),
        "why_relevant": _txt(px.why_relevant),
        "recruitment_relevance": _txt(px.recruitment_relevance),
        "outreach_approach": _txt(px.outreach_approach),
        "relevance_score": score,
        "relevance_explanation": _txt(px.relevance_explanation),
        "role_current_confidence": px.role_current_confidence,
        "is_submitted_input": is_submitted,
        "source_url": v.ledger.get(role_ids[0]).url[:1000],
    }
    return ValidPerson(data=data, role_ids=role_ids, linkedin_id=linkedin_id, email_source=email_source,
                       pattern_source=pattern_source, phone_source=phone_source, is_submitted=is_submitted)


def validate_people(ex: PeopleExtraction, v: VContext, company_domain: str | None) -> list[ValidPerson]:
    pattern = validate_pattern(ex, v, company_domain)
    people: list[ValidPerson] = []
    for px in ex.people:
        vp = validate_person(px, v, company_domain, pattern)
        if vp is None:
            continue
        score = vp.data["relevance_score"]
        if (score is None or score < 4) and not vp.is_submitted:  # V16
            v.warn(f"Dropped {vp.data['full_name']}: relevance below 4")
            continue
        people.append(vp)
    # V15 within-job duplicates (same slug or same normalized name without conflicting slugs)
    merged: list[ValidPerson] = []
    for p in people:
        hit = next((m for m in merged if (p.data["linkedin_slug"] and m.data["linkedin_slug"] == p.data["linkedin_slug"])
                    or (m.data["normalized_name"] == p.data["normalized_name"] and
                        not (m.data["linkedin_slug"] and p.data["linkedin_slug"] and
                             m.data["linkedin_slug"] != p.data["linkedin_slug"]))), None)
        if hit is None:
            merged.append(p)
            continue
        keep, other = (hit, p) if len(hit.role_ids) >= len(p.role_ids) else (p, hit)
        keep.role_ids += [i for i in other.role_ids if i not in keep.role_ids]
        keep.is_submitted = keep.is_submitted or other.is_submitted
        keep.data["is_submitted_input"] = keep.is_submitted
        for f in ("previous_experience", "education"):
            keep.data[f] = _list(keep.data[f] + other.data[f])
        if keep is p:
            merged[merged.index(hit)] = p
    # V14 limit
    limit = v.settings.research_max_new_contacts + 1
    if len(merged) > limit:
        submitted = [p for p in merged if p.is_submitted]
        rest = sorted([p for p in merged if not p.is_submitted], key=lambda p: -(p.data["relevance_score"] or 0))
        merged = submitted + rest[: max(0, limit - len(submitted))]
        v.warn(f"Kept the {limit} most relevant people")
    return merged
