"""JSON schemas copied verbatim from docs/RESEARCH_ENGINE.md (generated; do not edit by hand)."""

CLASSIFICATION_SCHEMA = {
 "type": "object",
 "properties": {
  "input_type": {
   "type": "string",
   "enum": [
    "company_name",
    "person_name",
    "role_title",
    "free_text",
    "company_website",
    "careers_page_url",
    "job_posting_url",
    "linkedin_profile_url",
    "linkedin_job_url",
    "linkedin_company_url",
    "other_url"
   ]
  },
  "company_name": {
   "type": "string"
  },
  "person_name": {
   "type": "string"
  },
  "role_title": {
   "type": "string"
  },
  "location_hint": {
   "type": "string"
  },
  "url": {
   "type": "string"
  },
  "confidence": {
   "type": "string",
   "enum": [
    "high",
    "medium",
    "low"
   ]
  },
  "explanation": {
   "type": "string"
  }
 },
 "required": [
  "input_type",
  "company_name",
  "person_name",
  "role_title",
  "location_hint",
  "url",
  "confidence",
  "explanation"
 ],
 "additionalProperties": False
}

COMPANY_EXTRACTION_SCHEMA = {
 "type": "object",
 "properties": {
  "target_resolution": {
   "type": "object",
   "properties": {
    "status": {
     "type": "string",
     "enum": [
      "resolved",
      "ambiguous",
      "not_found"
     ]
    },
    "note": {
     "type": "string"
    },
    "candidates": {
     "type": "array",
     "items": {
      "type": "object",
      "properties": {
       "name": {
        "type": "string"
       },
       "description": {
        "type": "string"
       },
       "source_ids": {
        "type": "array",
        "items": {
         "type": "string"
        }
       }
      },
      "required": [
       "name",
       "description",
       "source_ids"
      ],
      "additionalProperties": False
     }
    }
   },
   "required": [
    "status",
    "note",
    "candidates"
   ],
   "additionalProperties": False
  },
  "companies": {
   "type": "array",
   "items": {
    "$ref": "#/$defs/company"
   }
  },
  "submitted_person": {
   "type": "object",
   "properties": {
    "present": {
     "type": "boolean"
    },
    "full_name": {
     "type": "string"
    },
    "designation": {
     "type": "string"
    },
    "company_name": {
     "type": "string"
    },
    "linkedin_source_id": {
     "type": "string"
    },
    "evidence_source_ids": {
     "type": "array",
     "items": {
      "type": "string"
     }
    },
    "note": {
     "type": "string"
    }
   },
   "required": [
    "present",
    "full_name",
    "designation",
    "company_name",
    "linkedin_source_id",
    "evidence_source_ids",
    "note"
   ],
   "additionalProperties": False
  },
  "similar_companies": {
   "type": "array",
   "items": {
    "type": "object",
    "properties": {
     "name": {
      "type": "string"
     },
     "website": {
      "type": "string"
     },
     "reason": {
      "type": "string"
     },
     "source_ids": {
      "type": "array",
      "items": {
       "type": "string"
      }
     }
    },
    "required": [
     "name",
     "website",
     "reason",
     "source_ids"
    ],
    "additionalProperties": False
   }
  },
  "research_summary": {
   "type": "string"
  },
  "pending_tasks": {
   "type": "array",
   "items": {
    "type": "string"
   }
  }
 },
 "required": [
  "target_resolution",
  "companies",
  "submitted_person",
  "similar_companies",
  "research_summary",
  "pending_tasks"
 ],
 "additionalProperties": False,
 "$defs": {
  "news_item": {
   "type": "object",
   "properties": {
    "title": {
     "type": "string"
    },
    "date": {
     "type": "string"
    },
    "source_id": {
     "type": "string"
    }
   },
   "required": [
    "title",
    "date",
    "source_id"
   ],
   "additionalProperties": False
  },
  "fact_source": {
   "type": "object",
   "properties": {
    "field": {
     "type": "string",
     "enum": [
      "official_name",
      "website",
      "linkedin_url",
      "industry",
      "company_size",
      "headquarters",
      "office_locations",
      "india_presence",
      "description",
      "core_business",
      "relevant_departments",
      "finance_divisions",
      "hiring_status",
      "internship_availability",
      "careers_url"
     ]
    },
    "source_ids": {
     "type": "array",
     "items": {
      "type": "string"
     }
    }
   },
   "required": [
    "field",
    "source_ids"
   ],
   "additionalProperties": False
  },
  "opportunity": {
   "type": "object",
   "properties": {
    "title": {
     "type": "string"
    },
    "domain": {
     "type": "string",
     "enum": [
      "investment_banking",
      "m_and_a",
      "private_equity",
      "venture_capital",
      "consulting",
      "strategy",
      "corporate_finance",
      "equity_research",
      "financial_advisory",
      "transaction_advisory",
      "asset_management",
      "other_finance"
     ]
    },
    "role_family": {
     "type": "string",
     "enum": [
      "target",
      "adjacent",
      "excluded"
     ]
    },
    "description": {
     "type": "string"
    },
    "qualifications": {
     "type": "string"
    },
    "required_skills": {
     "type": "array",
     "items": {
      "type": "string"
     }
    },
    "preferred_education": {
     "type": "string"
    },
    "location": {
     "type": "string"
    },
    "duration": {
     "type": "string"
    },
    "stipend": {
     "type": "string"
    },
    "deadline": {
     "type": "string"
    },
    "deadline_text": {
     "type": "string"
    },
    "application_url": {
     "type": "string"
    },
    "status": {
     "type": "string",
     "enum": [
      "currently_open",
      "not_yet_open",
      "closed",
      "unverified",
      "networking_only"
     ]
    },
    "status_evidence": {
     "type": "string"
    },
    "season": {
     "type": "string",
     "enum": [
      "summer",
      "winter",
      "off_cycle",
      "rolling",
      "unspecified"
     ]
    },
    "accessibility": {
     "type": "string",
     "enum": [
      "india",
      "international_accessible",
      "international_restricted"
     ]
    },
    "relevance_score": {
     "type": "integer"
    },
    "relevance_explanation": {
     "type": "string"
    },
    "source_ids": {
     "type": "array",
     "items": {
      "type": "string"
     }
    }
   },
   "required": [
    "title",
    "domain",
    "role_family",
    "description",
    "qualifications",
    "required_skills",
    "preferred_education",
    "location",
    "duration",
    "stipend",
    "deadline",
    "deadline_text",
    "application_url",
    "status",
    "status_evidence",
    "season",
    "accessibility",
    "relevance_score",
    "relevance_explanation",
    "source_ids"
   ],
   "additionalProperties": False
  },
  "company": {
   "type": "object",
   "properties": {
    "is_primary": {
     "type": "boolean"
    },
    "official_name": {
     "type": "string"
    },
    "website": {
     "type": "string"
    },
    "linkedin_company_source_id": {
     "type": "string"
    },
    "industry": {
     "type": "string"
    },
    "company_size": {
     "type": "string"
    },
    "headquarters": {
     "type": "string"
    },
    "office_locations": {
     "type": "array",
     "items": {
      "type": "string"
     }
    },
    "india_presence": {
     "type": "string",
     "enum": [
      "india_office",
      "india_remote_or_covering",
      "none_found",
      "unknown"
     ]
    },
    "description": {
     "type": "string"
    },
    "core_business": {
     "type": "string"
    },
    "relevant_departments": {
     "type": "array",
     "items": {
      "type": "string"
     }
    },
    "finance_divisions": {
     "type": "array",
     "items": {
      "type": "string"
     }
    },
    "hiring_status": {
     "type": "string",
     "enum": [
      "actively_hiring_interns",
      "hiring_other_roles",
      "no_relevant_openings",
      "unknown"
     ]
    },
    "internship_availability": {
     "type": "string"
    },
    "runs_internship_program": {
     "type": "string",
     "enum": [
      "yes",
      "no",
      "unknown"
     ]
    },
    "careers_url": {
     "type": "string"
    },
    "recruitment_updates": {
     "type": "array",
     "items": {
      "$ref": "#/$defs/news_item"
     }
    },
    "recent_announcements": {
     "type": "array",
     "items": {
      "$ref": "#/$defs/news_item"
     }
    },
    "domain_fit_score": {
     "type": "integer"
    },
    "domain_fit_explanation": {
     "type": "string"
    },
    "research_notes": {
     "type": "string"
    },
    "fact_sources": {
     "type": "array",
     "items": {
      "$ref": "#/$defs/fact_source"
     }
    },
    "opportunities": {
     "type": "array",
     "items": {
      "$ref": "#/$defs/opportunity"
     }
    }
   },
   "required": [
    "is_primary",
    "official_name",
    "website",
    "linkedin_company_source_id",
    "industry",
    "company_size",
    "headquarters",
    "office_locations",
    "india_presence",
    "description",
    "core_business",
    "relevant_departments",
    "finance_divisions",
    "hiring_status",
    "internship_availability",
    "runs_internship_program",
    "careers_url",
    "recruitment_updates",
    "recent_announcements",
    "domain_fit_score",
    "domain_fit_explanation",
    "research_notes",
    "fact_sources",
    "opportunities"
   ],
   "additionalProperties": False
  }
 }
}

PEOPLE_EXTRACTION_SCHEMA = {
 "type": "object",
 "properties": {
  "company_name": {
   "type": "string"
  },
  "email_pattern": {
   "type": "object",
   "properties": {
    "pattern": {
     "type": "string"
    },
    "domain": {
     "type": "string"
    },
    "evidence_example": {
     "type": "string"
    },
    "evidence_source_ids": {
     "type": "array",
     "items": {
      "type": "string"
     }
    }
   },
   "required": [
    "pattern",
    "domain",
    "evidence_example",
    "evidence_source_ids"
   ],
   "additionalProperties": False
  },
  "people": {
   "type": "array",
   "items": {
    "type": "object",
    "properties": {
     "full_name": {
      "type": "string"
     },
     "designation": {
      "type": "string"
     },
     "department": {
      "type": "string"
     },
     "role_category": {
      "type": "string",
      "enum": [
       "investment_banking",
       "m_and_a",
       "private_equity",
       "venture_capital",
       "consulting",
       "strategy",
       "corporate_finance",
       "investment_management",
       "equity_research",
       "talent_acquisition",
       "leadership",
       "other"
      ]
     },
     "seniority": {
      "type": "string",
      "enum": [
       "analyst",
       "associate",
       "manager",
       "vp",
       "director",
       "partner",
       "founder",
       "hr_ta",
       "other"
      ]
     },
     "location": {
      "type": "string"
     },
     "linkedin_source_id": {
      "type": "string"
     },
     "role_evidence_source_ids": {
      "type": "array",
      "items": {
       "type": "string"
      }
     },
     "role_current_confidence": {
      "type": "string",
      "enum": [
       "high",
       "medium",
       "low"
      ]
     },
     "background": {
      "type": "string"
     },
     "previous_experience": {
      "type": "array",
      "items": {
       "type": "string"
      }
     },
     "education": {
      "type": "array",
      "items": {
       "type": "string"
      }
     },
     "email": {
      "type": "string"
     },
     "email_status": {
      "type": "string",
      "enum": [
       "verified",
       "public_unverified",
       "estimated",
       "not_available"
      ]
     },
     "email_source_ids": {
      "type": "array",
      "items": {
       "type": "string"
      }
     },
     "phone": {
      "type": "string"
     },
     "phone_source_ids": {
      "type": "array",
      "items": {
       "type": "string"
      }
     },
     "other_contacts": {
      "type": "array",
      "items": {
       "type": "object",
       "properties": {
        "label": {
         "type": "string"
        },
        "value": {
         "type": "string"
        },
        "source_id": {
         "type": "string"
        }
       },
       "required": [
        "label",
        "value",
        "source_id"
       ],
       "additionalProperties": False
      }
     },
     "is_submitted_person": {
      "type": "boolean"
     },
     "why_relevant": {
      "type": "string"
     },
     "recruitment_relevance": {
      "type": "string"
     },
     "outreach_approach": {
      "type": "string"
     },
     "relevance_score": {
      "type": "integer"
     },
     "relevance_explanation": {
      "type": "string"
     }
    },
    "required": [
     "full_name",
     "designation",
     "department",
     "role_category",
     "seniority",
     "location",
     "linkedin_source_id",
     "role_evidence_source_ids",
     "role_current_confidence",
     "background",
     "previous_experience",
     "education",
     "email",
     "email_status",
     "email_source_ids",
     "phone",
     "phone_source_ids",
     "other_contacts",
     "is_submitted_person",
     "why_relevant",
     "recruitment_relevance",
     "outreach_approach",
     "relevance_score",
     "relevance_explanation"
    ],
    "additionalProperties": False
   }
  },
  "outreach_strategy": {
   "type": "string"
  },
  "people_summary": {
   "type": "string"
  },
  "pending_tasks": {
   "type": "array",
   "items": {
    "type": "string"
   }
  }
 },
 "required": [
  "company_name",
  "email_pattern",
  "people",
  "outreach_strategy",
  "people_summary",
  "pending_tasks"
 ],
 "additionalProperties": False
}



# ---------------------------------------------------------------------------------------------
# Pydantic mirrors. Enum-typed fields are plain strings normalised by validators (structured outputs
# do not guarantee enum capitalisation); unknown values fall back to a default and add a warning to
# ``context["warnings"]``. Integers are clamped later in code (validate.py).
# ---------------------------------------------------------------------------------------------
import re
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator

_ENUM_ALIASES = {"m&a": "m_and_a", "m_&_a": "m_and_a", "mergers_and_acquisitions": "m_and_a",
                 "off_cycle_internship": "off_cycle", "offcycle": "off_cycle", "hr/ta": "hr_ta", "hr": "hr_ta",
                 "open": "currently_open", "networking": "networking_only", "rolling_year_round": "rolling"}


def norm_enum(value: Any, allowed: tuple[str, ...], default: str | None, info: ValidationInfo | None,
              field: str) -> str | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        return default
    s = re.sub(r"[\s\-/]+", "_", str(value).strip().lower())
    s = _ENUM_ALIASES.get(s, s)
    if s in allowed:
        return s
    ctx = info.context if info is not None else None
    if isinstance(ctx, dict) and isinstance(ctx.get("warnings"), list):
        ctx["warnings"].append(f"Unknown {field} value '{value}'; used '{default}'")
    return default


def _ids(value: Any) -> list[str]:
    if not value:
        return []
    if isinstance(value, str):
        value = re.split(r"[,\s]+", value)
    out = []
    for v in value:
        m = re.search(r"[Ss]\s*(\d+)", str(v))
        if m:
            sid = f"S{int(m.group(1))}"
            if sid not in out:
                out.append(sid)
    return out


def _id(value: Any) -> str:
    ids = _ids([value]) if value else []
    return ids[0] if ids else ""


def _str(value: Any) -> str:
    if value is None:
        return ""
    return str(value)


def _strlist(value: Any) -> list[str]:
    if not value:
        return []
    if isinstance(value, str):
        return [value]
    return [str(v) for v in value if v is not None and str(v).strip()]


class _M(BaseModel):
    model_config = ConfigDict(extra="ignore")


def _enum_field(name: str, allowed: tuple[str, ...], default: str | None):
    def _v(cls, value, info: ValidationInfo):
        return norm_enum(value, allowed, default, info, name)
    return field_validator(name, mode="before")(_v)


INPUT_TYPES = ("company_name", "person_name", "role_title", "free_text", "company_website", "careers_page_url",
               "job_posting_url", "linkedin_profile_url", "linkedin_job_url", "linkedin_company_url", "other_url")
CONFIDENCE = ("high", "medium", "low")
DOMAINS = ("investment_banking", "m_and_a", "private_equity", "venture_capital", "consulting", "strategy",
           "corporate_finance", "equity_research", "financial_advisory", "transaction_advisory", "asset_management",
           "other_finance")
ROLE_FAMILIES = ("target", "adjacent", "excluded")
OPP_STATUSES = ("currently_open", "not_yet_open", "closed", "unverified", "networking_only")
SEASONS = ("summer", "winter", "off_cycle", "rolling", "unspecified")
ACCESS = ("india", "international_accessible", "international_restricted")
INDIA = ("india_office", "india_remote_or_covering", "none_found", "unknown")
HIRING = ("actively_hiring_interns", "hiring_other_roles", "no_relevant_openings", "unknown")
TRISTATE = ("yes", "no", "unknown")
RESOLUTION = ("resolved", "ambiguous", "not_found")
ROLE_CATEGORIES = ("investment_banking", "m_and_a", "private_equity", "venture_capital", "consulting", "strategy",
                   "corporate_finance", "investment_management", "equity_research", "talent_acquisition",
                   "leadership", "other")
SENIORITIES = ("analyst", "associate", "manager", "vp", "director", "partner", "founder", "hr_ta", "other")
VERIFICATION = ("verified", "public_unverified", "estimated", "not_available")


class ClassificationOut(_M):
    input_type: str | None = None
    company_name: str = ""
    person_name: str = ""
    role_title: str = ""
    location_hint: str = ""
    url: str = ""
    confidence: str = "low"
    explanation: str = ""

    _t = _enum_field("input_type", INPUT_TYPES, None)
    _c = _enum_field("confidence", CONFIDENCE, "low")
    _s = field_validator("company_name", "person_name", "role_title", "location_hint", "url", "explanation",
                         mode="before")(lambda cls, v: _str(v))


class Candidate(_M):
    name: str = ""
    description: str = ""
    source_ids: list[str] = Field(default_factory=list)
    _ids = field_validator("source_ids", mode="before")(lambda cls, v: _ids(v))


class TargetResolution(_M):
    status: str = "not_found"
    note: str = ""
    candidates: list[Candidate] = Field(default_factory=list)
    _st = _enum_field("status", RESOLUTION, "not_found")


class NewsItemX(_M):
    title: str = ""
    date: str = ""
    source_id: str = ""
    _sid = field_validator("source_id", mode="before")(lambda cls, v: _id(v))


class FactSource(_M):
    field: str = ""
    source_ids: list[str] = Field(default_factory=list)
    _ids = field_validator("source_ids", mode="before")(lambda cls, v: _ids(v))


class OpportunityX(_M):
    title: str = ""
    domain: str = "other_finance"
    role_family: str = "adjacent"
    description: str = ""
    qualifications: str = ""
    required_skills: list[str] = Field(default_factory=list)
    preferred_education: str = ""
    location: str = ""
    duration: str = ""
    stipend: str = ""
    deadline: str = ""
    deadline_text: str = ""
    application_url: str = ""
    status: str = "unverified"
    status_evidence: str = ""
    season: str = "unspecified"
    accessibility: str = "india"
    relevance_score: Any = None
    relevance_explanation: str = ""
    source_ids: list[str] = Field(default_factory=list)

    _d = _enum_field("domain", DOMAINS, "other_finance")
    _rf = _enum_field("role_family", ROLE_FAMILIES, "adjacent")
    _st = _enum_field("status", OPP_STATUSES, "unverified")
    _se = _enum_field("season", SEASONS, "unspecified")
    _ac = _enum_field("accessibility", ACCESS, "india")
    _ids = field_validator("source_ids", mode="before")(lambda cls, v: _ids(v))
    _l = field_validator("required_skills", mode="before")(lambda cls, v: _strlist(v))


class CompanyX(_M):
    is_primary: bool = False
    official_name: str = ""
    website: str = ""
    linkedin_company_source_id: str = ""
    industry: str = ""
    company_size: str = ""
    headquarters: str = ""
    office_locations: list[str] = Field(default_factory=list)
    india_presence: str = "unknown"
    description: str = ""
    core_business: str = ""
    relevant_departments: list[str] = Field(default_factory=list)
    finance_divisions: list[str] = Field(default_factory=list)
    hiring_status: str = "unknown"
    internship_availability: str = ""
    runs_internship_program: str = "unknown"
    careers_url: str = ""
    recruitment_updates: list[NewsItemX] = Field(default_factory=list)
    recent_announcements: list[NewsItemX] = Field(default_factory=list)
    domain_fit_score: Any = None
    domain_fit_explanation: str = ""
    research_notes: str = ""
    fact_sources: list[FactSource] = Field(default_factory=list)
    opportunities: list[OpportunityX] = Field(default_factory=list)

    _ip = _enum_field("india_presence", INDIA, "unknown")
    _hs = _enum_field("hiring_status", HIRING, "unknown")
    _ri = _enum_field("runs_internship_program", TRISTATE, "unknown")
    _lid = field_validator("linkedin_company_source_id", mode="before")(lambda cls, v: _id(v))
    _l = field_validator("office_locations", "relevant_departments", "finance_divisions",
                         mode="before")(lambda cls, v: _strlist(v))


class SubmittedPerson(_M):
    present: bool = False
    full_name: str = ""
    designation: str = ""
    company_name: str = ""
    linkedin_source_id: str = ""
    evidence_source_ids: list[str] = Field(default_factory=list)
    note: str = ""
    _lid = field_validator("linkedin_source_id", mode="before")(lambda cls, v: _id(v))
    _ids = field_validator("evidence_source_ids", mode="before")(lambda cls, v: _ids(v))


class SimilarCompanyX(_M):
    name: str = ""
    website: str = ""
    reason: str = ""
    source_ids: list[str] = Field(default_factory=list)
    _ids = field_validator("source_ids", mode="before")(lambda cls, v: _ids(v))


class CompanyExtraction(_M):
    target_resolution: TargetResolution = Field(default_factory=TargetResolution)
    companies: list[CompanyX] = Field(default_factory=list)
    submitted_person: SubmittedPerson = Field(default_factory=SubmittedPerson)
    similar_companies: list[SimilarCompanyX] = Field(default_factory=list)
    research_summary: str = ""
    pending_tasks: list[str] = Field(default_factory=list)
    _l = field_validator("pending_tasks", mode="before")(lambda cls, v: _strlist(v))


class EmailPatternX(_M):
    pattern: str = ""
    domain: str = ""
    evidence_example: str = ""
    evidence_source_ids: list[str] = Field(default_factory=list)
    _ids = field_validator("evidence_source_ids", mode="before")(lambda cls, v: _ids(v))


class OtherContactX(_M):
    label: str = ""
    value: str = ""
    source_id: str = ""
    _sid = field_validator("source_id", mode="before")(lambda cls, v: _id(v))


class PersonX(_M):
    full_name: str = ""
    designation: str = ""
    department: str = ""
    role_category: str = "other"
    seniority: str = "other"
    location: str = ""
    linkedin_source_id: str = ""
    role_evidence_source_ids: list[str] = Field(default_factory=list)
    role_current_confidence: str = "medium"
    background: str = ""
    previous_experience: list[str] = Field(default_factory=list)
    education: list[str] = Field(default_factory=list)
    email: str = ""
    email_status: str = "not_available"
    email_source_ids: list[str] = Field(default_factory=list)
    phone: str = ""
    phone_source_ids: list[str] = Field(default_factory=list)
    other_contacts: list[OtherContactX] = Field(default_factory=list)
    is_submitted_person: bool = False
    why_relevant: str = ""
    recruitment_relevance: str = ""
    outreach_approach: str = ""
    relevance_score: Any = None
    relevance_explanation: str = ""

    _rc = _enum_field("role_category", ROLE_CATEGORIES, "other")
    _sn = _enum_field("seniority", SENIORITIES, "other")
    _cf = _enum_field("role_current_confidence", CONFIDENCE, "medium")
    _es = _enum_field("email_status", VERIFICATION, "not_available")
    _lid = field_validator("linkedin_source_id", mode="before")(lambda cls, v: _id(v))
    _ids = field_validator("role_evidence_source_ids", "email_source_ids", "phone_source_ids",
                           mode="before")(lambda cls, v: _ids(v))
    _l = field_validator("previous_experience", "education", mode="before")(lambda cls, v: _strlist(v))


class PeopleExtraction(_M):
    company_name: str = ""
    email_pattern: EmailPatternX = Field(default_factory=EmailPatternX)
    people: list[PersonX] = Field(default_factory=list)
    outreach_strategy: str = ""
    people_summary: str = ""
    pending_tasks: list[str] = Field(default_factory=list)
    _l = field_validator("pending_tasks", mode="before")(lambda cls, v: _strlist(v))
