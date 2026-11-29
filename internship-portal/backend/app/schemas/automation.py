from __future__ import annotations

from app.schemas.common import CompanyRef, ISODateTime, Out
from app.schemas.research import ResearchJobSummary


class QueueItem(Out):
    id: int
    company: CompanyRef
    company_website: str | None
    input_text: str
    reason: str | None
    suggested_by_job_id: int | None
    status: str
    job_id: int | None
    job_status: str | None
    created_at: ISODateTime
    updated_at: ISODateTime


class RunQueueItemResponse(Out):
    queue_item: QueueItem
    job: ResearchJobSummary


class ActivityEntry(Out):
    id: int
    kind: str
    message: str
    entity_type: str | None
    entity_id: int | None
    job_id: int | None
    created_at: ISODateTime
