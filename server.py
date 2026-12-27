import os
from mcp.server.fastmcp import FastMCP
from notion_service import list_notes, read_note, append_to_note
from app.notion_pages import AmbiguousPageTitleError

# Initialize the FastMCP server
mcp = FastMCP("Notes Server")

@mcp.tool()
def list_notes_tool() -> list[str]:
    """List all available note titles in the database."""
    return list_notes()

@mcp.tool()
def read_note_tool(title: str) -> str:
    """Read the full content of a specified note by title."""
    try:
        content = read_note(title)
    except AmbiguousPageTitleError as error:
        return f"Error: {error}"
    if content is None:
        return f"Error: Note '{title}' not found."
    return content

@mcp.tool()
def append_to_note_tool(title: str, text: str) -> str:
    """Append text to an existing note with an unambiguous title."""
    try:
        return append_to_note(title, text)
    except AmbiguousPageTitleError as error:
        return f"Error: {error}"

if __name__ == "__main__":
    mcp.run(transport='stdio')
