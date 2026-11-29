"""Research engine exceptions. Each maps to a job error code (RESEARCH_ENGINE.md §11)."""

from __future__ import annotations


class ResearchError(Exception):
    code = "internal_error"
    user_message = "Research failed because of an internal error. See the server log for details."

    def __init__(self, message: str | None = None):
        super().__init__(message or self.user_message)
        self.message = message or self.user_message


class ModelRefusal(ResearchError):
    code = "model_refusal"
    user_message = "Claude declined to complete this research request."

    def __init__(self, stop_details=None):
        category = getattr(stop_details, "category", None) if stop_details is not None else None
        explanation = getattr(stop_details, "explanation", None) if stop_details is not None else None
        msg = "Claude declined to complete this research request"
        if category:
            msg += f" (category: {category})"
        if explanation:
            msg += f": {explanation}"
        super().__init__(msg + ".")
        self.stop_details = stop_details


class JobCancelled(ResearchError):
    code = "cancelled"
    user_message = "Cancelled by the user."


class WorkerStopping(Exception):
    """The worker is shutting down: leave the job 'running' so startup recovery re-queues it."""


class BudgetExhausted(ResearchError):
    code = "budget_exhausted"
    user_message = "The job reached its token budget; remaining research stages were skipped."

    def __init__(self, code: str = "budget_exhausted", message: str | None = None):
        super().__init__(message)
        self.code = code


class TargetNotIdentified(ResearchError):
    code = "target_not_identified"
    user_message = "Couldn't tell which company this input refers to. Add the website or city and try again."


class OutputInvalid(ResearchError):
    code = "output_invalid"
    user_message = "Claude's structured output could not be read after a retry."


class NoReport(ResearchError):
    code = "no_report"
    user_message = "The research stage returned no report."


class AnthropicNotConfigured(ResearchError):
    code = "anthropic_not_configured"
    user_message = "ANTHROPIC_API_KEY is not set. Add it to internship-portal/.env and restart the server."


class DailyBudgetExhausted(ResearchError):
    code = "daily_budget_exhausted"
    user_message = "Today's research cost limit (RESEARCH_DAILY_COST_LIMIT_USD) has been reached."


class ApiCallFailed(ResearchError):
    """A Claude API call failed after the documented retry."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
