import os
from mcp.server.fastmcp import FastMCP
from notion_service import list_notes, read_note, append_to_note

# Initialize the FastMCP server
mcp = FastMCP("Notes Server")

@mcp.tool()
def list_notes_tool() -> list[str]:
    """List all available note titles in the database."""
    return list_notes()

@mcp.tool()
def read_note_tool(title: str) -> str:
    """Read the full content of a specified note by title."""
    content = read_note(title)
    if content is None:
        return f"Error: Note '{title}' not found."
    return content

@mcp.tool()
def append_to_note_tool(title: str, text: str) -> str:
    """Append text to an existing note, or create a new note with the given title and text."""
    append_to_note(title, text)
    return f"Successfully appended content to '{title}'."

if __name__ == "__main__":
    mcp.run(transport='stdio')
