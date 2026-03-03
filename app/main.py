from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Literal
import anthropic
import openai as openai_lib
from app.notion_tools import list_notes, read_note, append_to_note
import json

app = FastAPI(title="Notion Chat API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

SYSTEM_PROMPT = (
    "You are a helpful AI assistant connected to the user's Notion workspace. "
    "You can list their notes, read them, and append content to them. "
    "Always be concise and helpful. When listing notes, present them as a clean list. "
    "When reading notes, present the content clearly."
)

# ── Tool schemas ──────────────────────────────────────────────

# Anthropic format
ANTHROPIC_TOOLS = [
    {
        "name": "list_notes",
        "description": "List all Notion page titles accessible to the user's integration.",
        "input_schema": {"type": "object", "properties": {}, "required": []}
    },
    {
        "name": "read_note",
        "description": "Read the full text content of a Notion page by its title.",
        "input_schema": {
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "The exact title of the Notion page to read."}
            },
            "required": ["title"]
        }
    },
    {
        "name": "append_to_note",
        "description": "Append a paragraph of text to an existing Notion page.",
        "input_schema": {
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "The exact title of the Notion page."},
                "text": {"type": "string", "description": "The text content to append as a new paragraph."}
            },
            "required": ["title", "text"]
        }
    }
]

# OpenAI format
OPENAI_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "list_notes",
            "description": "List all Notion page titles accessible to the user's integration.",
            "parameters": {"type": "object", "properties": {}, "required": []}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "read_note",
            "description": "Read the full text content of a Notion page by its title.",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "The exact title of the Notion page to read."}
                },
                "required": ["title"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "append_to_note",
            "description": "Append a paragraph of text to an existing Notion page.",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "The exact title of the Notion page."},
                    "text": {"type": "string", "description": "The text content to append as a new paragraph."}
                },
                "required": ["title", "text"]
            }
        }
    }
]


# ── Models ────────────────────────────────────────────────────

class Message(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    notion_token: str
    api_key: str
    provider: Literal["anthropic", "openai", "gemini"]
    messages: list[Message]


# ── Tool runner ───────────────────────────────────────────────

def run_tool(tool_name: str, tool_input: dict, notion_token: str) -> str:
    try:
        if tool_name == "list_notes":
            result = list_notes(notion_token)
            return json.dumps(result) if result else "No notes found."
        elif tool_name == "read_note":
            result = read_note(notion_token, tool_input["title"])
            return result if result else f"Note '{tool_input['title']}' not found."
        elif tool_name == "append_to_note":
            return append_to_note(notion_token, tool_input["title"], tool_input["text"])
        else:
            return f"Unknown tool: {tool_name}"
    except Exception as e:
        return f"Error running tool '{tool_name}': {str(e)}"


# ── Anthropic agentic loop ────────────────────────────────────

def chat_anthropic(api_key: str, notion_token: str, messages: list) -> str:
    client = anthropic.Anthropic(api_key=api_key)

    while True:
        response = client.messages.create(
            model="claude-3-5-sonnet-20241022",
            max_tokens=4096,
            system=SYSTEM_PROMPT,
            tools=ANTHROPIC_TOOLS,
            messages=messages
        )

        if response.stop_reason == "end_turn":
            for block in response.content:
                if block.type == "text":
                    return block.text
            return "Done."

        elif response.stop_reason == "tool_use":
            messages.append({"role": "assistant", "content": response.content})
            tool_results = []
            for block in response.content:
                if block.type == "tool_use":
                    result = run_tool(block.name, block.input, notion_token)
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": result
                    })
            messages.append({"role": "user", "content": tool_results})
        else:
            return "Unexpected response."


# ── OpenAI agentic loop ───────────────────────────────────────

def chat_openai(api_key: str, notion_token: str, messages: list) -> str:
    client = openai_lib.OpenAI(api_key=api_key)

    # Prepend system message
    oai_messages = [{"role": "system", "content": SYSTEM_PROMPT}] + messages

    while True:
        response = client.chat.completions.create(
            model="gpt-4o",
            tools=OPENAI_TOOLS,
            messages=oai_messages
        )

        choice = response.choices[0]

        if choice.finish_reason == "stop":
            return choice.message.content or "Done."

        elif choice.finish_reason == "tool_calls":
            # Append assistant message with tool calls
            oai_messages.append(choice.message)

            for tool_call in choice.message.tool_calls:
                tool_input = json.loads(tool_call.function.arguments)
                result = run_tool(tool_call.function.name, tool_input, notion_token)
                oai_messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": result
                })
        else:
            return "Unexpected finish reason."


# ── Gemini agentic loop ───────────────────────────────────────

def chat_gemini(api_key: str, notion_token: str, messages: list) -> str:
    # Closures capturing notion_token so tools work per-user
    def _list_notes():
        """List all Notion page titles accessible to the user's integration."""
        result = list_notes(notion_token)
        return result if result else []

    def _read_note(title: str):
        """Read the full text content of a Notion page by its title.

        Args:
            title: The exact title of the Notion page to read.
        """
        result = read_note(notion_token, title)
        return result if result else f"Note '{title}' not found."

    def _append_to_note(title: str, text: str):
        """Append a paragraph of text to an existing Notion page.

        Args:
            title: The exact title of the Notion page.
            text: The text content to append as a new paragraph.
        """
        return append_to_note(notion_token, title, text)

    from google import genai as google_genai
    from google.genai import types as genai_types

    client = google_genai.Client(api_key=api_key)

    # Convert prior messages to Gemini history format (all but last)
    history = []
    for msg in messages[:-1]:
        role = "model" if msg["role"] == "assistant" else "user"
        history.append(genai_types.Content(role=role, parts=[genai_types.Part(text=msg["content"])]))

    chat = client.chats.create(
        model="gemini-2.0-flash",
        config=genai_types.GenerateContentConfig(
            tools=[_list_notes, _read_note, _append_to_note],
            system_instruction=SYSTEM_PROMPT,
        ),
        history=history,
    )
    response = chat.send_message(messages[-1]["content"])
    return response.text


# ── Endpoint ──────────────────────────────────────────────────

@app.post("/api/chat")
async def chat(req: ChatRequest):
    try:
        messages = [{"role": m.role, "content": m.content} for m in req.messages]

        if req.provider == "anthropic":
            reply = chat_anthropic(req.api_key, req.notion_token, messages)
        elif req.provider == "openai":
            reply = chat_openai(req.api_key, req.notion_token, messages)
        else:
            reply = chat_gemini(req.api_key, req.notion_token, messages)

        return {"reply": reply}

    except (anthropic.AuthenticationError, openai_lib.AuthenticationError):
        raise HTTPException(status_code=401, detail="Invalid API key.")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/")
def root():
    return {"status": "Notion Chat API is running"}
