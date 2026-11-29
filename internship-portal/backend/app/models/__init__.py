"""Import every model so Base.metadata.create_all sees them."""

from app.models.activity import ActivityLog
from app.models.company import Company
from app.models.contact import Contact
from app.models.opportunity import Opportunity
from app.models.outreach import OutreachMessage, OutreachThread
from app.models.provenance import FieldChange, RecordSource
from app.models.research import ResearchJob, ResearchJobEvent, ResearchJobResult, ResearchQueueItem

__all__ = [
    "ActivityLog",
    "Company",
    "Contact",
    "FieldChange",
    "Opportunity",
    "OutreachMessage",
    "OutreachThread",
    "RecordSource",
    "ResearchJob",
    "ResearchJobEvent",
    "ResearchJobResult",
    "ResearchQueueItem",
]
