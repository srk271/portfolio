"""Input classification: rules first (RESEARCH_ENGINE.md §4.1), cheap LLM fallback (§4.2)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from urllib.parse import parse_qs, unquote, urlsplit

from app.models.enums import InputType, ResearchMode
from app.services.normalize import JOB_BOARD_DOMAINS, base_domain, is_url_like, linkedin_profile_slug

CLASSIFICATION_KEYS = ("company_name", "person_name", "role_title", "location_hint", "url", "linkedin_slug",
                       "linkedin_job_id", "name_guess", "confidence", "explanation")

ROLE_RE = re.compile(
    r"\b(intern(ship)?s?|analyst|associate|trainee|apprentice(ship)?|summer|off[- ]cycle|winter|fellow(ship)?|"
    r"graduate (programme|program)|articleship)\b", re.I)
ROLE_AT_RE = re.compile(r"^(?P<role>.+?)\s+(?:at|@|with|-|–|—|\|)\s+(?P<company>.+)$", re.I)
COMPANY_TOKEN_RE = re.compile(
    r"\b(ltd|limited|llp|pvt|inc|corp|corporation|plc|capital|partners|advisors|advisory|securities|bank|banking|"
    r"consulting|consultants|ventures|investments?|asset management|group|holdings|associates|financial|finance|"
    r"equity|funds?|wealth)\b|&\s*co\.?(?=\s|$)", re.I)
LOCATION_RE = re.compile(
    r"\bin (Mumbai|Bengaluru|Bangalore|Delhi|New Delhi|Gurugram|Gurgaon|Noida|Hyderabad|Chennai|Pune|Kolkata|"
    r"Ahmedabad|India|Singapore|Dubai|London)\b", re.I)
# A "company" half that is really a domain/location qualifier, e.g. "Summer Analyst – Investment Banking, Mumbai".
DOMAIN_QUALIFIER_RE = re.compile(
    r"^(investment banking|ib|m&a|m and a|private equity|pe|venture capital|vc|consulting|management consulting|"
    r"strategy|corporate finance|equity research|asset management|finance|transaction advisory|"
    r"financial advisory|valuation|fp&a)\b", re.I)
NAME_TOKEN_RE = re.compile(r"^[A-Z][a-z'’-]+$|^[A-Z]\.?$")


@dataclass
class RuleResult:
    input_type: str | None
    candidates: list[str] = field(default_factory=list)
    extracted: dict = field(default_factory=dict)
    mode: str = ResearchMode.target.value


def empty_classification() -> dict:
    return {k: "" for k in CLASSIFICATION_KEYS}


def compute_mode(input_type: str | None, company_name: str) -> str:
    if input_type in (InputType.role_title.value, InputType.free_text.value) and not company_name:
        return ResearchMode.discovery.value
    return ResearchMode.target.value


def name_guess_from_slug(slug: str) -> str:
    tokens = [t for t in slug.split("-") if t]
    while tokens and (re.search(r"\d", tokens[-1]) or re.fullmatch(r"[0-9a-f]{5,}", tokens[-1])):
        tokens.pop()
    if 2 <= len(tokens) <= 4 and all(t.isalpha() for t in tokens):
        return " ".join(t.capitalize() for t in tokens)
    return ""


_POSTING_PATH_RE = re.compile(r"/job/|/jobs/|/viewjob|/job-listings-|/internship/detail/|/j/", re.I)


def _posting_specific_path(path: str) -> bool:
    last = [s for s in path.split("/") if s]
    last_seg = last[-1] if last else ""
    return bool(re.search(r"\d{4,}", path) or last_seg.count("-") >= 3 or _POSTING_PATH_RE.search(path))


def _classify_url(text: str) -> RuleResult:
    url = text if re.match(r"^https?://", text, re.I) else "https://" + text
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    path = parts.path or ""
    ex = empty_classification()
    ex["url"] = url

    def result(t: InputType) -> RuleResult:
        return RuleResult(t.value, [], ex, ResearchMode.target.value)

    if host == "linkedin.com" or host.endswith(".linkedin.com"):
        slug = linkedin_profile_slug(url)
        if slug:  # U1 (old /pub/ URLs keep their id segments in the slug)
            ex["linkedin_slug"] = slug
            ex["name_guess"] = name_guess_from_slug(slug.split("/")[1] if slug.startswith("pub/") else slug)
            return result(InputType.linkedin_profile_url)
        m = re.match(r"^/jobs/view/(?:[^/?#]*-)?(\d{6,})", path)
        job_id = m.group(1) if m else None
        if not job_id:
            q = parse_qs(parts.query).get("currentJobId", [])
            job_id = next((v for v in q if re.fullmatch(r"\d{6,}", v)), None)
        if job_id:  # U2
            ex["linkedin_job_id"] = job_id
            return result(InputType.linkedin_job_url)
        m = re.match(r"^/(company|school|showcase)/([^/?#]+)", path)
        if m:  # U3
            slug = unquote(m.group(2)).lower()
            ex["linkedin_slug"] = slug
            ex["company_name"] = slug.replace("-", " ").title()
            return result(InputType.linkedin_company_url)
        return result(InputType.other_url)  # U4

    reg = base_domain(url)
    if reg in JOB_BOARD_DOMAINS:
        if _posting_specific_path(path):  # U5
            return result(InputType.job_posting_url)
        segs = [s for s in path.split("/") if s]  # U6
        hint = segs[0] if segs else (host.split(".")[0] if host.count(".") >= 2 else "")
        if hint and hint not in ("www", "jobs", "careers", "boards", "job-boards"):
            ex["company_name"] = unquote(hint).replace("-", " ").replace("_", " ").title()
        return result(InputType.careers_page_url)

    m = re.search(r"/(jobs?|careers?|positions?|openings?|vacanc(y|ies)|opportunit(y|ies))/.+", path, re.I)
    if m:  # U7
        segs = [s for s in path.split("/") if s]
        last = segs[-1] if segs else ""
        if re.search(r"\d{4,}", last) or last.count("-") >= 3:
            return result(InputType.job_posting_url)
    if host.startswith(("careers.", "jobs.")) or re.search(
            r"/(careers?|jobs|join-us|work-with-us|join|opportunities|students|graduates|campus|early-careers|"
            r"internships?)(/|$)", path, re.I):  # U8
        return result(InputType.careers_page_url)
    if path in ("", "/") or re.match(r"^/(about|about-us|who-we-are|company|firm|overview)(/|$)", path, re.I):
        return result(InputType.company_website)  # U9
    return result(InputType.other_url)  # U10


def classify_rule(line: str) -> RuleResult:
    text = (line or "").strip()
    if is_url_like(text):
        return _classify_url(text)

    ex = empty_classification()
    loc = LOCATION_RE.search(text)
    if loc:
        ex["location_hint"] = loc.group(1)
    words = text.split()

    if len(text) > 200 or len(words) > 15:  # T1
        return RuleResult(InputType.free_text.value, [], ex, ResearchMode.discovery.value)

    if ROLE_RE.search(text):  # T2
        m = ROLE_AT_RE.match(text)
        if m and ROLE_RE.search(m.group("role")):
            company = m.group("company").strip()
            company = LOCATION_RE.sub("", company).strip(" ,")
            if company and not ROLE_RE.search(company) and not DOMAIN_QUALIFIER_RE.match(company):
                ex["role_title"] = m.group("role").strip()
                ex["company_name"] = company
                return RuleResult(InputType.role_title.value, [], ex, ResearchMode.target.value)
        ex["role_title"] = text
        return RuleResult(InputType.role_title.value, [], ex, ResearchMode.discovery.value)

    if COMPANY_TOKEN_RE.search(text):  # T3
        ex["company_name"] = text
        return RuleResult(InputType.company_name.value, [], ex, ResearchMode.target.value)

    if len(words) == 1:  # T4
        ex["company_name"] = text
        return RuleResult(InputType.company_name.value, [], ex, ResearchMode.target.value)

    if 2 <= len(words) <= 4 and not re.search(r"\d", text) and all(NAME_TOKEN_RE.match(w) for w in words):  # T5
        return RuleResult(None, [InputType.person_name.value, InputType.company_name.value], ex,
                          ResearchMode.target.value)

    return RuleResult(None, [InputType.company_name.value, InputType.free_text.value], ex,  # T6
                      ResearchMode.target.value)


def provisional(rule: RuleResult) -> tuple[str, dict, str]:
    """(input_type, classification, mode) stored at job creation."""
    classification = dict(rule.extracted)
    if rule.input_type is None:
        input_type = rule.candidates[0]
        classification["confidence"] = "low"
        classification["explanation"] = "Ambiguous: the AI decides when the job runs."
        if input_type == InputType.company_name.value and not classification.get("company_name"):
            pass  # the builders fall back to the raw input text
    else:
        input_type = rule.input_type
    mode = compute_mode(input_type, classification.get("company_name") or "")
    return input_type, classification, mode


def classify_llm(gateway, line: str, model: str):
    """Call the fast model with the verbatim CLASSIFIER_SYSTEM and validate the JSON."""
    from app.research.prompts import CLASSIFIER_SYSTEM, classifier_user_message
    from app.research.schemas import CLASSIFICATION_SCHEMA, ClassificationOut

    msg, text = gateway.structured(model=model, system=CLASSIFIER_SYSTEM, user=classifier_user_message(line),
                                   schema=CLASSIFICATION_SCHEMA, effort="low", max_tokens=2048)
    data = ClassificationOut.model_validate(json.loads(text))
    if data.input_type is None:
        raise ValueError("classifier returned no valid input_type")
    return msg, data
