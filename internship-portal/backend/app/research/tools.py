"""Server-side web tool definitions (RESEARCH_ENGINE.md §2.3). Built once per stage, never mutated."""

from __future__ import annotations

from app.config import Settings


def build_web_tools(settings: Settings, max_searches: int, max_fetches: int) -> list[dict]:
    location = {"type": "approximate", "country": settings.research_user_country, "timezone": settings.app_timezone}
    if settings.research_user_city:
        location["city"] = settings.research_user_city
    search: dict = {
        "type": settings.claude_web_search_tool,
        "name": "web_search",
        "max_uses": max_searches,
        "user_location": location,
    }
    if settings.search_blocked_domain_list:
        search["blocked_domains"] = settings.search_blocked_domain_list
    fetch: dict = {
        "type": settings.claude_web_fetch_tool,
        "name": "web_fetch",
        "max_uses": max_fetches,
        "max_content_tokens": settings.research_fetch_max_content_tokens,
    }
    if settings.fetch_blocked_domain_list:
        fetch["blocked_domains"] = settings.fetch_blocked_domain_list
    if not settings.research_dynamic_filtering:
        search["allowed_callers"] = ["direct"]
        fetch["allowed_callers"] = ["direct"]
    return [search, fetch]
