"""run_job(): classify → research_company → structure_company → save_company → research_people →
structure_people → save_people → prioritize → queue_similar → finalize (RESEARCH_ENGINE.md §1, §10)."""

from __future__ import annotations

import json
import logging
import math
import re
import threading
import time
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Callable

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings
from app.db import session_scope, utcnow
from app.models import (
    Company,
    Contact,
    Opportunity,
    RecordSource,
    ResearchJob,
    ResearchJobResult,
    ResearchQueueItem,
)
from app.models.enums import (
    URL_INPUT_TYPES,
    ActivityKind,
    ChangeSource,
    ClassificationMethod,
    EntityType,
    EventLevel,
    HiringStatus,
    InputType,
    JobOrigin,
    JobStatus,
    JobStep,
    OpportunityStatus,
    QueueStatus,
    ResearchDepth,
    ResearchMode,
    ResultAction,
    RoleFamily,
)
from app.models.labels import INPUT_TYPE_LABELS, JOB_STATUS_LABELS, OPPORTUNITY_STATUS_LABELS
from app.research import prompts
from app.research.classifier import CLASSIFICATION_KEYS, classify_llm, classify_rule, compute_mode
from app.research.context import JobContext, todays_cost
from app.research.errors import (
    AnthropicNotConfigured,
    BudgetExhausted,
    DailyBudgetExhausted,
    JobCancelled,
    ModelRefusal,
    NoReport,
    OutputInvalid,
    ResearchError,
    TargetNotIdentified,
    WorkerStopping,
)
from app.research.ledger import attr
from app.research.schemas import (
    COMPANY_EXTRACTION_SCHEMA,
    PEOPLE_EXTRACTION_SCHEMA,
    CompanyExtraction,
    PeopleExtraction,
)
from app.research.source_types import classify_source
from app.research.stage_runner import run_research_stage
from app.research.validate import (
    ValidCompany,
    ValidOpportunity,
    ValidPerson,
    VContext,
    validate_company_extraction,
    validate_people,
)
from app.services.activity import log_activity
from app.services.dedupe import match_company, match_contact, match_opportunity
from app.services.merge import merge_entity, record_creation, set_field
from app.services.normalize import (
    base_domain,
    is_posting_specific,
    normalize_company_name,
    normalize_url,
    truncate,
)
from app.services.records import (
    add_job_result,
    contact_label,
    opportunity_label,
    upsert_source,
)
from app.services.scoring import (
    apply_shortlist,
    is_shortlisted,
    recompute_company_priority,
    recompute_top_contacts,
)

log = logging.getLogger("app.research.pipeline")

GENERIC_ERROR = "Research failed because of an internal error. See the server log for details."
TERMINAL_WRITE_DELAYS = (0.2, 0.5, 1.0, 2.0)  # backoff between attempts when a terminal-state write hits a DB error
_PEOPLE_PAGE_RE = re.compile(r"team|people|leadership|management|partners|about|our-firm|press|news|media", re.I)


@dataclass
class JobSnapshot:
    id: int
    input_text: str
    input_type: str
    classification: dict
    classification_method: str
    mode: str
    origin: str
    target_company_id: int | None
    queue_item_id: int | None


def today_local(settings: Settings) -> date:
    return datetime.now(settings.tz).date()


class Pipeline:
    def __init__(self, ctx: JobContext):
        self.ctx = ctx
        self.settings = ctx.settings
        self.job: JobSnapshot | None = None
        self.today = today_local(self.settings)
        self.extraction_a: CompanyExtraction | None = None
        self.extraction_b: PeopleExtraction | None = None
        self.primary_id: int | None = None
        self.primary_domain: str | None = None
        self.secondary_ids: list[int] = []
        self.similar: list = []
        self.company_saved = False
        self.people_ok = False
        self.stage_b_error: str | None = None
        self.used_a = {"searches": 0, "fetches": 0}

    # ------------------------------------------------------------------------------------------------------
    def run(self) -> str:
        ctx = self.ctx
        try:
            self._load()
            self._preflight()
            self.step_classify()
            self.stage_company()
            self.step_save_company()
            self.stage_people()
            self.step_prioritize()
            self.step_queue_similar()
            return self.finalize()
        except WorkerStopping:
            log.info("Worker stopping; job %s left running for recovery", ctx.job_id)
            return JobStatus.running.value
        except JobCancelled:
            return self.finish_cancelled()
        except TargetNotIdentified as exc:
            return self.finish_failed(exc.code, exc.message, summary=getattr(exc, "summary", None))
        except ResearchError as exc:
            return self.finish_failed(exc.code, exc.message)
        except Exception:  # noqa: BLE001
            log.exception("Job %s failed with an unexpected error", ctx.job_id)
            return self.finish_failed("internal_error", GENERIC_ERROR)

    # --- setup ---------------------------------------------------------------------------------------------
    def _load(self) -> None:
        with self.ctx.session() as s:
            job = s.get(ResearchJob, self.ctx.job_id)
            if job is None:
                raise ResearchError(f"Job {self.ctx.job_id} not found")
            self.job = JobSnapshot(
                id=job.id, input_text=job.input_text, input_type=str(job.input_type),
                classification=dict(job.classification or {}), classification_method=str(job.classification_method),
                mode=str(job.mode), origin=str(job.origin), target_company_id=job.target_company_id,
                queue_item_id=job.queue_item_id,
            )

    def _preflight(self) -> None:
        ctx = self.ctx
        if not self.settings.anthropic_configured:
            raise AnthropicNotConfigured()
        limit = self.settings.research_daily_cost_limit_usd
        if limit and limit > 0:
            with ctx.session() as s:
                if todays_cost(s, self.settings, exclude_job_id=ctx.job_id) >= limit:
                    raise DailyBudgetExhausted()
        with session_scope(ctx.session_factory) as s:
            log_activity(s, ActivityKind.job_started, f"Started research: {self.job.input_text[:200]}",
                         job_id=ctx.job_id)

    @property
    def input_url(self) -> str | None:
        if self.job.input_type in {t.value for t in URL_INPUT_TYPES}:
            return self.job.classification.get("url") or self.job.input_text
        return None

    # --- step 1: classify ---------------------------------------------------------------------------------
    def step_classify(self) -> None:
        ctx, job = self.ctx, self.job
        ctx.progress(JobStep.classify, 0, "Classifying input", force=True, event=True)
        ctx.checkpoint()
        if job.target_company_id or job.classification_method == ClassificationMethod.llm.value:
            ctx.progress(JobStep.classify, 5, "Input classified", force=True)
            return
        rule = classify_rule(job.input_text)
        if rule.input_type is not None:
            ctx.progress(JobStep.classify, 5, "Input classified", force=True)
            return
        classification = dict(job.classification)
        try:
            ctx.checkpoint()
            msg, data = ctx.call_api(lambda: classify_llm(ctx.gateway, job.input_text, self.settings.claude_fast_model))
            ctx.add_usage(msg)
            new_type = data.input_type
            if new_type in {t.value for t in URL_INPUT_TYPES}:
                raise ValueError("URL type returned for a non-URL input")
            for key in ("company_name", "person_name", "role_title", "location_hint", "confidence", "explanation"):
                val = getattr(data, key, "") or ""
                if val:
                    classification[key] = val
            job.input_type = new_type
            job.classification_method = ClassificationMethod.llm.value
            ctx.event(EventLevel.info, JobStep.classify,
                      f"AI classified the input as {INPUT_TYPE_LABELS.get(new_type, new_type)}")
        except (JobCancelled, WorkerStopping, BudgetExhausted):
            raise
        except Exception as exc:  # noqa: BLE001
            log.warning("LLM classification failed for job %s: %s", job.id, exc)
            ctx.warn(f"AI classification unavailable; treated as {INPUT_TYPE_LABELS.get(job.input_type)}",
                     JobStep.classify, degrade=True)
        for key in CLASSIFICATION_KEYS:
            classification.setdefault(key, "")
        job.classification = classification
        job.mode = compute_mode(job.input_type, classification.get("company_name") or "")
        ctx.update_job(input_type=InputType(job.input_type), classification=classification,
                       classification_method=ClassificationMethod(job.classification_method),
                       mode=ResearchMode(job.mode))
        ctx.progress(JobStep.classify, 5, "Input classified", force=True)

    # --- steps 2-3: research + structure company ------------------------------------------------------------
    def _structured(self, *, system: str, user: str, schema: dict, model_cls, step: JobStep):
        ctx = self.ctx
        last_error: Exception | None = None
        for attempt, max_tokens in enumerate((self.settings.research_max_output_tokens, 32000)):
            ctx.checkpoint(budget=False)
            msg, text = ctx.call_api(lambda: ctx.gateway.structured(
                model=self.settings.extract_model, system=system, user=user, schema=schema,
                effort=self.settings.claude_extract_effort, max_tokens=max_tokens))
            ctx.add_usage(msg)
            stop = attr(msg, "stop_reason")
            if stop == "refusal":
                raise ModelRefusal(attr(msg, "stop_details"))
            if stop == "max_tokens":
                last_error = OutputInvalid("Structured output was truncated at max_tokens.")
            else:
                try:
                    warnings: list[str] = []
                    obj = model_cls.model_validate(json.loads(text), context={"warnings": warnings})
                    for w in warnings:
                        ctx.warn(w)
                    return obj
                except (ValueError, ValidationError) as exc:
                    last_error = exc
            if attempt == 0:
                ctx.event(EventLevel.warning, step, "Structured output was invalid; retrying with a larger budget")
        raise OutputInvalid(f"Claude's structured output could not be read after a retry ({type(last_error).__name__}).")

    def stage_company(self) -> None:
        ctx, job, st = self.ctx, self.job, self.settings
        frac = 0.75 if job.mode == ResearchMode.discovery.value else 0.6
        max_s = math.ceil(frac * st.research_max_searches_per_job)
        max_f = math.ceil(frac * st.research_max_fetches_per_job)
        if self.input_url:
            ctx.ledger.add_user_input(self.input_url, JobStep.research_company)
        existing_block = ""
        if job.origin in (JobOrigin.rerun.value, JobOrigin.queue.value) and job.target_company_id:
            existing_block = self._existing_block(job.target_company_id)
        user = prompts.company_user_message(
            today=self.today.isoformat(), mode=job.mode, input_type=job.input_type,
            input_type_label=INPUT_TYPE_LABELS.get(job.input_type, job.input_type), input_text=job.input_text,
            classification=job.classification, max_searches=max_s, max_fetches=max_f,
            discovery_max=st.research_discovery_max_companies, existing_block=existing_block)
        ctx.progress(JobStep.research_company, 5, "Researching company & openings", force=True, event=True)
        result = run_research_stage(ctx, JobStep.research_company, prompts.RESEARCH_COMPANY_SYSTEM, user, max_s,
                                    max_f, (5, 40))
        self.used_a = {"searches": max(ctx.stage_usage["research_company"]["searches"],
                                       ctx.stage_stream_counts["research_company"]["web_search"]),
                       "fetches": max(ctx.stage_usage["research_company"]["fetches"],
                                      ctx.stage_stream_counts["research_company"]["web_fetch"])}
        ctx.update_job(report_company=result.report or None)
        if not result.report.strip():
            raise NoReport("The company research stage returned no report.")
        ctx.progress(JobStep.structure_company, 40, "Structuring company findings", force=True, event=True)
        ledger_text = ctx.ledger.render(JobStep.research_company, result.annotated)
        user2 = prompts.structure_company_user_message(
            today=self.today.isoformat(), mode=job.mode, input_text=job.input_text,
            input_type_label=INPUT_TYPE_LABELS.get(job.input_type, job.input_type), ledger_text=ledger_text,
            report=result.annotated)
        self.extraction_a = self._structured(system=prompts.STRUCTURE_COMPANY_SYSTEM, user=user2,
                                             schema=COMPANY_EXTRACTION_SCHEMA, model_cls=CompanyExtraction,
                                             step=JobStep.structure_company)
        ctx.progress(JobStep.structure_company, 48, "Company findings structured", force=True)

    def _existing_block(self, company_id: int) -> str:
        with self.ctx.session() as s:
            c = s.get(Company, company_id)
            if c is None:
                return ""
            opps = s.scalars(select(Opportunity).where(Opportunity.company_id == c.id)
                             .order_by(Opportunity.last_checked_at.desc()).limit(10)).all()
            lines = [f"  - {o.title} — {OPPORTUNITY_STATUS_LABELS.get(str(o.status), str(o.status))} — "
                     f"{o.last_checked_at.date().isoformat()} — {o.application_url or o.source_url}" for o in opps]
            return prompts.existing_record_block(c.name, c.website, c.careers_url, lines)

    # --- step 4: save company -------------------------------------------------------------------------------
    def _vctx(self) -> VContext:
        return VContext(ledger=self.ctx.ledger, settings=self.settings, today=self.today,
                        input_type=self.job.input_type, input_url=self.input_url)

    def _absorb(self, v: VContext) -> None:
        for w in v.warnings:
            self.ctx.warn(w)
        for p in v.pending:
            self.ctx.add_pending(p)

    def step_save_company(self) -> None:
        ctx = self.ctx
        ctx.progress(JobStep.save_company, 48, "Saving company & openings", force=True, event=True)
        ctx.checkpoint(budget=False)
        v = self._vctx()
        cv = validate_company_extraction(self.extraction_a, v, discovery=self.job.mode == ResearchMode.discovery.value)
        self._absorb(v)
        if not cv.resolved or cv.primary is None:
            exc = TargetNotIdentified(
                f"Couldn't tell which company '{self.job.input_text[:120]}' refers to. "
                f"Add the website or city and try again.")
            summary = self.extraction_a.target_resolution.note or ""
            if cv.candidates:
                summary = (summary + " Candidates: " + "; ".join(cv.candidates[:6]) + ".").strip()
            exc.summary = summary or None
            ctx.add_pending("Resubmit with a more specific input (add the company website, city or full name).")
            raise exc
        with session_scope(ctx.session_factory) as s:
            primary = self._save_company(s, cv.primary, self.job.target_company_id)
            self.primary_id, self.primary_domain = primary.id, primary.domain
            n_opps = len(cv.primary.opportunities)
            for sec in cv.secondaries:
                c = self._save_company(s, sec, None)
                if c.id != primary.id:
                    self.secondary_ids.append(c.id)
                    recompute_company_priority(s, c, ctx.job_id)
            recompute_company_priority(s, primary, ctx.job_id)
            name = primary.name
        self.similar = cv.similar
        self.company_saved = True
        ctx.progress(JobStep.save_company, 52, f"Saved {name} with {n_opps} opportunities", force=True, event=True)

    def _save_company(self, s: Session, vc: ValidCompany, target_id: int | None) -> Company:
        ctx = self.ctx
        data = dict(vc.data)
        domain = data.get("domain")
        existing = match_company(s, target_company_id=target_id, domain=domain,
                                 normalized_name=data["normalized_name"])
        if domain:
            owner = s.scalars(select(Company).where(Company.domain == domain)).first()
            if owner is not None and (existing is None or owner.id != existing.id):
                ctx.warn(f"Website domain {domain} already belongs to {owner.name}; not reassigned")
                data["domain"] = None
                data["website"] = None
        now = utcnow()
        if existing is not None:
            changed = merge_entity(s, EntityType.company, existing, data, ctx.job_id, ctx.warnings)
            company = existing
            action = ResultAction.updated if changed else ResultAction.unchanged
        else:
            company = Company(**data, research_depth=ResearchDepth.light, discovered_by_job_id=ctx.job_id,
                              first_researched_at=now)
            s.add(company)
            s.flush()
            record_creation(s, EntityType.company, company.id, ctx.job_id)
            action = ResultAction.created
        company.last_researched_at = now
        if company.first_researched_at is None:
            company.first_researched_at = now
        dom = company.domain
        for sid in vc.existence_ids:
            self._source(s, EntityType.company, company.id, "*", sid, dom)
        for fld, ids in vc.fact_sources.items():
            for sid in ids:
                self._source(s, EntityType.company, company.id, fld, sid, dom)
        if data.get("linkedin_url"):
            e = ctx.ledger.by_url(data["linkedin_url"])
            if e is not None:
                self._source(s, EntityType.company, company.id, "linkedin_url", e.id, dom)
        add_job_result(s, ctx.job_id, EntityType.company, company.id, action, company.name)
        for vo in vc.opportunities:
            self._save_opportunity(s, company, vo)
        self._reconcile_hiring_status(s, company)
        return company

    def _reconcile_hiring_status(self, s: Session, company: Company) -> None:
        """F6 on the stored row: a non-unknown hiring status that no saved evidence supports any more goes back to
        unknown (merge alone never lets research clear it, because an incoming `unknown` is weak). User locks win."""
        if "hiring_status" in (company.locked_fields or []):
            return
        current = str(company.hiring_status or HiringStatus.unknown.value)
        if current == HiringStatus.unknown.value:
            return
        s.flush()
        if current == HiringStatus.actively_hiring_interns.value:
            supported = s.scalar(select(func.count(Opportunity.id)).where(
                Opportunity.company_id == company.id,
                Opportunity.role_family.in_([RoleFamily.target, RoleFamily.adjacent]),
                Opportunity.status.in_([OpportunityStatus.currently_open, OpportunityStatus.not_yet_open])))
        else:
            supported = s.scalar(select(func.count(RecordSource.id)).where(
                RecordSource.entity_type == EntityType.company, RecordSource.entity_id == company.id,
                RecordSource.field == "hiring_status"))
        if supported:
            return
        set_field(s, EntityType.company, company, "hiring_status", HiringStatus.unknown, ChangeSource.system,
                  self.ctx.job_id)
        self.ctx.warn(f"Hiring status for {company.name} reset to Unknown: no saved evidence supports it any more")

    def _source(self, s: Session, entity_type: EntityType, entity_id: int, fld: str, sid: str,
                company_domain: str | None, snippet: str | None = None) -> None:
        e = self.ctx.ledger.get(sid)
        if e is None:
            return
        upsert_source(s, entity_type=entity_type, entity_id=entity_id, field=fld, url=e.url, title=e.title,
                      source_type=classify_source(e.url, company_domain, e.kinds),
                      snippet=snippet or (e.snippets[0] if e.snippets else None), page_age=e.page_age,
                      retrieved_at=e.retrieved_at, job_id=self.ctx.job_id)

    def _save_opportunity(self, s: Session, company: Company, vo: ValidOpportunity) -> Opportunity:
        ctx = self.ctx
        data = dict(vo.data)
        app_url = data.get("application_url")
        key = normalize_url(app_url) if app_url and is_posting_specific(app_url, company.careers_url) else None
        data["application_url_key"] = key[:1000] if key else None
        existing = match_opportunity(s, company_id=company.id, url_key=data["application_url_key"],
                                     normalized_title=data["normalized_title"])
        if data["application_url_key"]:
            clash = s.scalars(select(Opportunity).where(
                Opportunity.application_url_key == data["application_url_key"])).first()
            if clash is not None and (existing is None or clash.id != existing.id):
                data["application_url_key"] = None
        if existing is not None:
            changed = merge_entity(s, EntityType.opportunity, existing, data, ctx.job_id, ctx.warnings)
            opp = existing
            action = ResultAction.updated if changed else ResultAction.unchanged
        else:
            opp = Opportunity(company_id=company.id, **data, discovered_by_job_id=ctx.job_id,
                              last_checked_at=utcnow(), shortlisted=is_shortlisted(data.get("relevance_score")))
            s.add(opp)
            s.flush()
            record_creation(s, EntityType.opportunity, opp.id, ctx.job_id)
            action = ResultAction.created
        if (str(opp.status) == OpportunityStatus.currently_open.value and opp.deadline and opp.deadline < self.today
                and "status" not in (opp.locked_fields or [])):
            set_field(s, EntityType.opportunity, opp, "status", OpportunityStatus.closed, ChangeSource.system,
                      ctx.job_id)
            action = ResultAction.updated if action == ResultAction.unchanged else action
        if apply_shortlist(s, opp, ctx.job_id) and action == ResultAction.unchanged:
            action = ResultAction.updated
        for sid in vo.source_ids:
            self._source(s, EntityType.opportunity, opp.id, "*", sid, company.domain)
            self._source(s, EntityType.opportunity, opp.id, "status", sid, company.domain)
        add_job_result(s, ctx.job_id, EntityType.opportunity, opp.id, action, opportunity_label(opp, company.name))
        return opp

    # --- steps 5-7: people ------------------------------------------------------------------------------------
    def stage_people(self) -> None:
        ctx, st = self.ctx, self.settings
        with ctx.session() as s:
            company = s.get(Company, self.primary_id)
            name = company.name
        try:
            ctx.progress(JobStep.research_people, 52, "Finding relevant people", force=True, event=True)
            if ctx.budget_code:
                raise BudgetExhausted(ctx.budget_code, "Budget reached during company research; people research skipped.")
            ctx.checkpoint()
            max_s = max(3, st.research_max_searches_per_job - self.used_a["searches"])
            max_f = max(3, st.research_max_fetches_per_job - self.used_a["fetches"])
            user = self._people_user_message(max_s, max_f)
            result = run_research_stage(ctx, JobStep.research_people, prompts.RESEARCH_PEOPLE_SYSTEM, user, max_s,
                                        max_f, (52, 80))
            ctx.update_job(report_people=result.report or None)
            if not result.report.strip():
                raise NoReport("The people research stage returned no report.")
            ctx.progress(JobStep.structure_people, 80, "Structuring people findings", force=True, event=True)
            ledger_text = ctx.ledger.render(JobStep.research_people, result.annotated)
            user2 = prompts.structure_people_user_message(today=self.today.isoformat(), company_name=name,
                                                          domain=self.primary_domain, ledger_text=ledger_text,
                                                          report=result.annotated)
            self.extraction_b = self._structured(system=prompts.STRUCTURE_PEOPLE_SYSTEM, user=user2,
                                                 schema=PEOPLE_EXTRACTION_SCHEMA, model_cls=PeopleExtraction,
                                                 step=JobStep.structure_people)
            self.step_save_people()
            self.people_ok = True
        except (JobCancelled, WorkerStopping):
            raise
        except ResearchError as exc:
            if isinstance(exc, BudgetExhausted):
                ctx.budget_code = exc.code
            else:
                self.stage_b_error = exc.code
            ctx.warn(f"People research did not complete: {exc.message}", JobStep.research_people, degrade=True)
            ctx.add_pending(f"Re-run research to find contacts for {name}")
        except Exception:  # noqa: BLE001  - the company is already saved, so the job is partial, not failed
            log.exception("People stage of job %s failed with an unexpected error", ctx.job_id)
            self.stage_b_error = "internal_error"
            ctx.warn("People research did not complete because of an internal error. See the server log.",
                     JobStep.research_people, degrade=True)
            ctx.add_pending(f"Re-run research to find contacts for {name}")

    def _people_user_message(self, max_s: int, max_f: int) -> str:
        ctx, st, job = self.ctx, self.settings, self.job
        with ctx.session() as s:
            c = s.get(Company, self.primary_id)
            refs: list[str] = []
            for u in (c.website, c.careers_url):
                if u and u not in refs:
                    refs.append(u)
            extra = 0
            for e in ctx.ledger.entries:
                if extra >= 8:
                    break
                if c.domain and base_domain(e.url) == c.domain and e.url not in refs:
                    try:
                        from urllib.parse import urlsplit
                        path = urlsplit(e.url).path
                    except ValueError:
                        path = ""
                    if _PEOPLE_PAGE_RE.search(path):
                        refs.append(e.url)
                        extra += 1
            contacts = s.scalars(select(Contact).where(Contact.company_id == c.id)
                                 .order_by(Contact.relevance_score.desc().nulls_last()).limit(15)).all()
            existing = [f"- {x.full_name} — {x.designation or 'unknown title'} — {x.linkedin_url or 'no LinkedIn'}"
                        for x in contacts]
            submitted = None
            sp = self.extraction_a.submitted_person if self.extraction_a else None
            if sp is not None and sp.present and sp.full_name:
                li = ctx.ledger.get(sp.linkedin_source_id)
                ev = ctx.ledger.get(sp.evidence_source_ids[0]) if sp.evidence_source_ids else None
                linkedin = li.url if li else (self.input_url if job.input_type == "linkedin_profile_url" else None)
                submitted = (f"{sp.full_name}, {sp.designation or 'unknown title'} at {sp.company_name or c.name}. "
                             f"LinkedIn: {linkedin or 'unknown'}. Evidence: {ev.url if ev else 'none'}")
            elif job.input_type == "linkedin_profile_url":
                guess = job.classification.get("name_guess") or "unknown name"
                submitted = (f"{guess} (not yet confirmed). LinkedIn: {self.input_url}. "
                             f"Evidence: none found in company research")
            elif job.input_type == "person_name":
                submitted = (f"{job.classification.get('person_name') or job.input_text} (not yet confirmed). "
                             f"LinkedIn: unknown. Evidence: none found in company research")
            return prompts.people_user_message(
                today=self.today.isoformat(), company_name=c.name, website=c.website, domain=c.domain,
                headquarters=c.headquarters, india_offices="; ".join(c.office_locations or []) or None,
                relevant_departments="; ".join(c.relevant_departments or []) or None,
                internship_context=c.internship_availability, reference_urls=refs, submitted_block=submitted,
                existing_contacts=existing, rerun=job.origin == JobOrigin.rerun.value,
                max_new=st.research_max_new_contacts, min_new=st.research_min_new_contacts, max_searches=max_s,
                max_fetches=max_f)

    def step_save_people(self) -> None:
        ctx = self.ctx
        ctx.progress(JobStep.save_people, 86, "Saving contacts", force=True, event=True)
        ctx.checkpoint(budget=False)
        v = self._vctx()
        with session_scope(ctx.session_factory) as s:
            company = s.get(Company, self.primary_id)
            people = validate_people(self.extraction_b, v, company.domain)
            for vp in people:
                self._save_contact(s, company, vp)
            strategy = (self.extraction_b.outreach_strategy or "").strip()
            incoming: dict[str, Any] = {"research_depth": ResearchDepth.full}
            if strategy:
                incoming["outreach_strategy"] = strategy
            merge_entity(s, EntityType.company, company, incoming, ctx.job_id, ctx.warnings)
            recompute_top_contacts(s, company, ctx.job_id)
            n = len(people)
        self._absorb(v)
        ctx.progress(JobStep.save_people, 92, f"Saved {n} contacts", force=True, event=True)

    def _save_contact(self, s: Session, company: Company, vp: ValidPerson) -> Contact:
        ctx = self.ctx
        data = dict(vp.data)
        if not data.get("is_submitted_input"):
            data.pop("is_submitted_input", None)
        existing = match_contact(s, company_id=company.id, slug=data.get("linkedin_slug"),
                                 normalized_name=data["normalized_name"])
        now = utcnow()
        linkedin_kept = bool(data.get("linkedin_slug"))
        if data.get("linkedin_slug"):
            clash = s.scalars(select(Contact).where(Contact.linkedin_slug == data["linkedin_slug"],
                                                    Contact.id != (existing.id if existing is not None else -1))).first()
            if clash is not None:  # someone else (different name, or another company) already owns this profile
                ctx.warn(f"LinkedIn profile for {data['full_name']} already belongs to {clash.full_name} "
                         f"({clash.company.name if clash.company else 'another company'}); not attached")
                data.pop("linkedin_slug", None)
                data.pop("linkedin_url", None)
                linkedin_kept = False
        if existing is not None:
            changed = False
            if existing.company_id != company.id:
                old_company = existing.company.name if existing.company else f"company {existing.company_id}"
                changed |= set_field(s, EntityType.contact, existing, "company_id", company.id, ChangeSource.research,
                                     ctx.job_id)
                ctx.warn(f"Moved {existing.full_name} from {old_company} to {company.name}: same LinkedIn profile "
                         f"and name")
            changed |= merge_entity(s, EntityType.contact, existing, data, ctx.job_id, ctx.warnings)
            contact = existing
            contact.last_verified_at = now
            action = ResultAction.updated if changed else ResultAction.unchanged
        else:
            contact = Contact(company_id=company.id, **data, discovered_by_job_id=ctx.job_id, last_verified_at=now)
            s.add(contact)
            s.flush()
            record_creation(s, EntityType.contact, contact.id, ctx.job_id)
            action = ResultAction.created
        dom = company.domain
        for sid in vp.role_ids:
            self._source(s, EntityType.contact, contact.id, "*", sid, dom)
        if vp.linkedin_id and linkedin_kept:
            self._source(s, EntityType.contact, contact.id, "linkedin_url", vp.linkedin_id, dom)
        if vp.email_source:
            self._source(s, EntityType.contact, contact.id, "professional_email", vp.email_source[0], dom,
                         vp.email_source[1])
        if vp.pattern_source:
            self._source(s, EntityType.contact, contact.id, "email_pattern", vp.pattern_source[0], dom,
                         vp.pattern_source[1])
        if vp.phone_source:
            self._source(s, EntityType.contact, contact.id, "phone", vp.phone_source[0], dom, vp.phone_source[1])
        add_job_result(s, ctx.job_id, EntityType.contact, contact.id, action, contact_label(contact, company.name))
        return contact

    # --- steps 8-9 ------------------------------------------------------------------------------------------------
    def step_prioritize(self) -> None:
        ctx = self.ctx
        ctx.progress(JobStep.prioritize, 92, "Scoring & prioritising", force=True, event=True)
        ctx.checkpoint(budget=False)
        with session_scope(ctx.session_factory) as s:
            for cid in [self.primary_id, *self.secondary_ids]:
                c = s.get(Company, cid)
                if c is not None:
                    recompute_company_priority(s, c, ctx.job_id)
                    if cid == self.primary_id:
                        recompute_top_contacts(s, c, ctx.job_id)
        ctx.progress(JobStep.prioritize, 95, "Scores updated", force=True)

    def _ensure_queue_item(self, s: Session, company: Company, reason: str) -> bool:
        active = s.scalars(select(ResearchQueueItem).where(
            ResearchQueueItem.company_id == company.id,
            ResearchQueueItem.status.in_([QueueStatus.pending, QueueStatus.queued]))).first()
        if active is not None:
            return False
        s.add(ResearchQueueItem(company_id=company.id, input_text=(company.website or company.name)[:1000],
                                reason=reason, suggested_by_job_id=self.ctx.job_id, status=QueueStatus.pending))
        s.flush()
        log_activity(s, ActivityKind.queue_item_added, f"Queued {company.name} for optional research: {reason}"[:1000],
                     entity_type=EntityType.company, entity_id=company.id, job_id=self.ctx.job_id)
        return True

    def step_queue_similar(self) -> None:
        ctx = self.ctx
        ctx.progress(JobStep.queue_similar, 95, "Queueing similar companies", force=True, event=True)
        ctx.checkpoint(budget=False)
        added = 0
        with session_scope(ctx.session_factory) as s:
            primary = s.get(Company, self.primary_id)
            for sim in self.similar:
                reason = f"Similar to {primary.name}" + (f": {sim.reason}" if sim.reason else "")
                existing = match_company(s, target_company_id=None, domain=sim.domain,
                                         normalized_name=normalize_company_name(sim.name))
                if existing is not None:
                    if existing.id != primary.id and str(existing.research_depth) == ResearchDepth.light.value:
                        added += self._ensure_queue_item(s, existing, reason)
                    continue
                now = utcnow()
                c = Company(name=sim.name, normalized_name=normalize_company_name(sim.name)[:255],
                            website=sim.website, domain=sim.domain, research_depth=ResearchDepth.light,
                            research_notes=truncate(f"Discovered as similar to {primary.name}: {sim.reason or ''}".strip(" :"), 4000),
                            discovered_from_company_id=primary.id, discovered_by_job_id=ctx.job_id,
                            first_researched_at=now, last_researched_at=now)
                s.add(c)
                s.flush()
                record_creation(s, EntityType.company, c.id, ctx.job_id)
                for sid in sim.source_ids:
                    self._source(s, EntityType.company, c.id, "*", sid, c.domain)
                add_job_result(s, ctx.job_id, EntityType.company, c.id, ResultAction.created, c.name)
                added += self._ensure_queue_item(s, c, reason)
            for cid in self.secondary_ids:
                c = s.get(Company, cid)
                if c is not None and str(c.research_depth) == ResearchDepth.light.value:
                    added += self._ensure_queue_item(s, c, f"Found in role discovery for '{self.job.input_text[:200]}'")
        ctx.progress(JobStep.queue_similar, 98, f"Queued {added} companies for optional research", force=True,
                     event=True)

    # --- step 10 and terminal states ---------------------------------------------------------------------------------
    def _counts(self, s: Session) -> dict[str, int]:
        rows = s.execute(select(ResearchJobResult.entity_type, func.count(ResearchJobResult.id))
                         .where(ResearchJobResult.job_id == self.ctx.job_id)
                         .group_by(ResearchJobResult.entity_type)).all()
        d = {str(t): n for t, n in rows}
        return {"companies": d.get("company", 0), "contacts": d.get("contact", 0),
                "opportunities": d.get("opportunity", 0)}

    def _common_final(self, s: Session, job: ResearchJob) -> dict[str, int]:
        ctx = self.ctx
        counts = self._counts(s)
        job.companies_found, job.contacts_found, job.opportunities_found = (
            counts["companies"], counts["contacts"], counts["opportunities"])
        job.warnings = list(ctx.warnings)
        tasks: list[str] = []
        for t in ([*(self.extraction_a.pending_tasks if self.extraction_a else []),
                   *(self.extraction_b.pending_tasks if self.extraction_b else []), *ctx.pending_tasks]):
            t = (t or "").strip()
            if t and t not in tasks:
                tasks.append(t)
        job.pending_tasks = tasks[:8]
        job.ledger = ctx.ledger.persisted(self.primary_domain)
        job.input_tokens = ctx.usage["input_tokens"]
        job.output_tokens = ctx.usage["output_tokens"]
        job.cache_creation_input_tokens = ctx.usage["cache_creation_input_tokens"]
        job.cache_read_input_tokens = ctx.usage["cache_read_input_tokens"]
        job.web_search_requests = ctx.usage["web_search_requests"]
        job.web_fetch_requests = ctx.usage["web_fetch_requests"]
        job.estimated_cost_usd = ctx.estimated_cost()
        job.model = ctx.main_model or job.model
        job.finished_at = utcnow()
        job.heartbeat_at = utcnow()
        return counts

    def _queue_item_after(self, s: Session, status: JobStatus) -> None:
        if not self.job or not self.job.queue_item_id:
            return
        item = s.get(ResearchQueueItem, self.job.queue_item_id)
        if item is None:
            return
        if status in (JobStatus.succeeded, JobStatus.partial):
            item.status = QueueStatus.done
        elif str(item.status) == QueueStatus.queued.value:
            clash = s.scalars(select(ResearchQueueItem).where(
                ResearchQueueItem.company_id == item.company_id, ResearchQueueItem.id != item.id,
                ResearchQueueItem.status.in_([QueueStatus.pending, QueueStatus.queued]))).first()
            item.status = QueueStatus.dismissed if clash is not None else QueueStatus.pending

    def _terminal_write(self, write: Callable[[Session], None], what: str) -> None:
        """Run a terminal-state write in its own transaction, retrying on transient DB errors (e.g. SQLite
        'database is locked') with a short backoff. Raises the last error when every attempt failed."""
        for attempt in range(len(TERMINAL_WRITE_DELAYS) + 1):
            try:
                with session_scope(self.ctx.session_factory) as s:
                    write(s)
                return
            except OperationalError as exc:
                if attempt == len(TERMINAL_WRITE_DELAYS):
                    raise
                log.warning("Could not record %s for job %s (attempt %d): %s; retrying", what, self.ctx.job_id,
                            attempt + 1, exc)
                self.ctx.sleep(TERMINAL_WRITE_DELAYS[attempt])

    def _final_event(self, level: EventLevel, message: str, progress: int | None = None) -> None:
        try:
            self.ctx.event(level, JobStep.finalize, message, progress)
        except Exception:  # noqa: BLE001  - the terminal state is already stored; the event is informational
            log.exception("Could not write the final event for job %s", self.ctx.job_id)

    def finalize(self) -> str:
        ctx = self.ctx
        ctx.progress(JobStep.finalize, 98, "Finishing up", force=True, event=True)
        status = JobStatus.succeeded
        if ctx.degraded or not self.people_ok or ctx.budget_code or self.stage_b_error:
            status = JobStatus.partial

        def write(s: Session) -> None:
            job = s.get(ResearchJob, ctx.job_id)
            counts = self._common_final(s, job)
            summary = (self.extraction_a.research_summary or "").strip() if self.extraction_a else ""
            if self.extraction_b and (self.extraction_b.people_summary or "").strip():
                summary = (summary + " " + self.extraction_b.people_summary.strip()).strip()
            job.summary = summary or None
            job.status = status
            job.error_code = (ctx.budget_code or self.stage_b_error) if status == JobStatus.partial else None
            job.error_message = None
            job.progress_percent = 100
            job.current_step = JobStep.finalize
            job.current_message = "Done"
            self._queue_item_after(s, status)
            log_activity(s, ActivityKind.job_finished,
                         f"{self.job.input_text[:200]} — {JOB_STATUS_LABELS[status.value]}: {counts['companies']} "
                         f"companies, {counts['contacts']} contacts, {counts['opportunities']} opportunities",
                         job_id=ctx.job_id)

        self._terminal_write(write, "the final status")  # a persistent failure falls through to finish_failed
        self._final_event(EventLevel.info, f"Finished: {JOB_STATUS_LABELS[status.value]}", 100)
        return status.value

    def finish_failed(self, code: str, message: str, summary: str | None = None) -> str:
        ctx = self.ctx

        def write(s: Session) -> None:
            job = s.get(ResearchJob, ctx.job_id)
            if job is None:
                return
            self._common_final(s, job)
            job.status = JobStatus.failed
            job.error_code = code
            job.error_message = message
            job.current_message = truncate(message, 500)
            if summary:
                job.summary = summary
            self._queue_item_after(s, JobStatus.failed)
            log_activity(s, ActivityKind.job_finished,
                         f"{job.input_text[:200]} — Failed: {message}"[:1000], job_id=ctx.job_id)

        try:
            self._terminal_write(write, "the failure")
        except Exception:  # noqa: BLE001  - the worker force-fails a job left running (and the sweep backs that up)
            log.exception("Could not record failure for job %s", ctx.job_id)
            return JobStatus.running.value
        self._final_event(EventLevel.error, f"Failed: {message}")
        return JobStatus.failed.value

    def finish_cancelled(self) -> str:
        ctx = self.ctx

        def write(s: Session) -> None:
            job = s.get(ResearchJob, ctx.job_id)
            if job is None:
                return
            self._common_final(s, job)
            job.status = JobStatus.cancelled
            job.current_message = "Cancelled"
            self._queue_item_after(s, JobStatus.cancelled)
            log_activity(s, ActivityKind.job_cancelled, f"Cancelled research: {job.input_text[:200]}",
                         job_id=ctx.job_id)

        try:
            self._terminal_write(write, "the cancellation")
        except Exception:  # noqa: BLE001
            log.exception("Could not record cancellation for job %s", ctx.job_id)
            return JobStatus.running.value
        self._final_event(EventLevel.warning, "Cancelled by the user")
        return JobStatus.cancelled.value


def run_job(job_id: int, *, gateway, settings: Settings, session_factory: sessionmaker[Session],
            stop_event: threading.Event | None = None, sleep: Callable[[float], None] = time.sleep) -> str:
    ctx = JobContext(job_id, gateway=gateway, settings=settings, session_factory=session_factory,
                     stop_event=stop_event, sleep=sleep)
    return Pipeline(ctx).run()
