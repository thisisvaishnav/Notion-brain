# Notes MCP Server

A simple Model Context Protocol (MCP) server that connects to a local SQLite database to manage daily tasks and notes.

## Tools

*   `list_notes()`: Returns a list of all note titles currently in the database.
*   `read_note(title)`: Returns the full content of a specified note.
*   `append_to_note(title, text)`: Creates a new note with the given title if it doesn't exist, and appends `text` to it.

## Setup & Running

This server requires Python 3.10+ and a Notion API Key.

### Connecting to Notion
1. Go to [Notion Integrations](https://www.notion.so/my-integrations) and create a new integration.
2. Copy the "Internal Integration Secret" (your API Key).
3. **CRITICAL STEP**: Open the Notion app. Go to the specific pages (or a parent page/database) that you want the AI to be able to read and write. Click the `...` menu in the top right, select **Connect to**, and choose your new Integration. If you do not do this, the server will not be able to find your notes.

### Local Installation
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### Running for Development/Testing
You must provide the `NOTION_API_KEY` environment variable.
```bash
NOTION_API_KEY="your_secret_key" npx @modelcontextprotocol/inspector ./venv/bin/python server.py
```

### Configure in Claude Desktop
Add the following to your Claude Desktop configuration file:
*macOS*: `~/Library/Application Support/Claude/claude_desktop_config.json`
*Windows*: `%APPDATA%\Claude\claude_desktop_config.json`

```json
{
  "mcpServers": {
    "notion_notes": {
      "command": "/Users/bombermac/mcp/My-Brain/venv/bin/python",
      "args": [
        "/Users/bombermac/mcp/My-Brain/server.py"
      ],
      "env": {
        "NOTION_API_KEY": "YOUR_NOTION_API_KEY_HERE"
      }
    }
  }
}
```
