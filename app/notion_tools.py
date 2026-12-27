"""
Token-aware Notion service functions.
Accepts a notion_token per call, so multiple users can use the app independently.
"""
from collections.abc import Iterable

from notion_client import Client
from notion_client.helpers import iterate_paginated_api

from app.notion_blocks import iter_note_blocks


def get_page_title(page) -> str:
    """Helper to extract the title from a Notion page object."""
    properties = page.get("properties", {})
    for _, prop_data in properties.items():
        if prop_data.get("type") == "title":
            title_array = prop_data.get("title", [])
            if title_array:
                return "".join(t.get("plain_text", "") for t in title_array)
    return "Untitled"


def find_page_by_title(notion: Client, title: str):
    """Finds a page by its exact title."""
    results = iterate_paginated_api(
        notion.search,
        query=title,
        filter={"value": "page", "property": "object"}
    )
    for page in results:
        if get_page_title(page).strip().lower() == title.strip().lower():
            return page
    return None


def list_notes(notion_token: str) -> list[str]:
    """Returns all Notion page titles accessible to the integration."""
    notion = Client(auth=notion_token)
    results = iterate_paginated_api(
        notion.search,
        filter={"value": "page", "property": "object"}
    )
    titles = []
    for page in results:
        title = get_page_title(page)
        if title:
            titles.append(title)
    return sorted(list(set(titles)))


def extract_text_from_blocks(blocks: Iterable[dict]) -> str:
    """Extracts readable text content from Notion blocks."""
    text_content = []
    for block in blocks:
        block_type = block.get("type")
        if not block_type:
            continue
        block_data = block.get(block_type, {})
        rich_text = block_data.get("rich_text", [])
        if rich_text:
            block_text = "".join(rt.get("plain_text", "") for rt in rich_text)
            text_content.append(block_text)
    return "\n".join(text_content)


def read_note(notion_token: str, title: str) -> str | None:
    """Reads the content of a Notion page by its title."""
    notion = Client(auth=notion_token)
    page = find_page_by_title(notion, title)
    if not page:
        return None
    page_id = page["id"]
    blocks = iter_note_blocks(notion, page_id)
    content = extract_text_from_blocks(blocks)
    return content if content else "(Empty page)"


def append_to_note(notion_token: str, title: str, text: str) -> str:
    """Appends a new paragraph to an existing Notion page."""
    notion = Client(auth=notion_token)
    page = find_page_by_title(notion, title)
    if not page:
        return f"Error: Note '{title}' not found. Please create it in Notion and share it with your integration."
    page_id = page["id"]
    new_block = {
        "object": "block",
        "type": "paragraph",
        "paragraph": {
            "rich_text": [{"type": "text", "text": {"content": text}}]
        }
    }
    notion.blocks.children.append(block_id=page_id, children=[new_block])
    return f"Successfully appended content to '{title}'."
