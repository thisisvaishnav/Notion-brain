"""Ensure the configured web and MCP entry points import and start."""
import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from google import genai  # Import the optional provider used by the Gemini path.

from app import main

with patch.dict(os.environ, {"NOTION_API_KEY": "test-token"}), patch("notion_client.Client"):
    import server


class EntrypointTests(unittest.TestCase):
    def test_chat_endpoint_dispatches_provider(self):
        with TestClient(main.app) as client, patch.object(
            main, "chat_openai", return_value="synthetic reply"
        ) as provider:
            response = client.post("/api/chat", json={
                "provider": "openai",
                "api_key": "fake-api-key",
                "notion_token": "fake-notion-token",
                "messages": [{"role": "user", "content": "test"}],
            })
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json(), {"reply": "synthetic reply"})
            provider.assert_called_once()

    def test_gemini_client_is_available(self):
        self.assertTrue(callable(genai.Client))


class MCPEndpointTests(unittest.IsolatedAsyncioTestCase):
    async def test_tools_registered(self):
        tools = await server.mcp.list_tools()
        self.assertEqual(
            sorted(tool.name for tool in tools),
            ["append_to_note_tool", "list_notes_tool", "read_note_tool"],
        )
