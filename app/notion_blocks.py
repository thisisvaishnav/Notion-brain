"""Traversal of readable blocks shared by the web and MCP integrations."""

from collections.abc import Iterator

from notion_client import Client
from notion_client.helpers import iterate_paginated_api


def iter_note_blocks(notion: Client, block_id: str) -> Iterator[dict]:
    """Yield a note's blocks in depth-first document order, following pagination."""
    for block in iterate_paginated_api(notion.blocks.children.list, block_id=block_id):
        yield block
        # Child pages and databases are separate notes, not part of this note's body.
        if block.get("has_children") and block.get("type") not in {"child_page", "child_database"}:
            yield from iter_note_blocks(notion, block["id"])
