"""Page resolution shared by the web and MCP integrations."""

from collections.abc import Callable

from notion_client import Client
from notion_client.helpers import iterate_paginated_api


class AmbiguousPageTitleError(ValueError):
    """More than one accessible page has the requested title."""


def find_unique_page_by_title(notion: Client, title: str, get_page_title: Callable[[dict], str]):
    """Return an exact title match only if it identifies a single accessible page."""
    match = None
    normalized_title = title.strip().lower()
    for page in iterate_paginated_api(
        notion.search, query=title, filter={"value": "page", "property": "object"}
    ):
        if get_page_title(page).strip().lower() != normalized_title:
            continue
        if match is not None and match["id"] != page["id"]:
            raise AmbiguousPageTitleError(
                f"Multiple Notion pages match title '{title}'. Rename one page to use a unique title."
            )
        match = page
    return match
