import os
from dotenv import load_dotenv
from notion_client import Client
from notion_client.helpers import iterate_paginated_api

from app.notion_blocks import iter_note_blocks

load_dotenv()  # Loads variables from .env file automatically

# Initialize the Notion Client with the API key from environment variables
NOTION_API_KEY = os.environ.get("NOTION_API_KEY")
if not NOTION_API_KEY:
    raise ValueError("NOTION_API_KEY environment variable is not set.")

notion = Client(auth=NOTION_API_KEY)

def get_page_title(page):
    """Helper to extract the title from a Notion page object."""
    # Notion properties structure varies, but usually there's a title property
    properties = page.get("properties", {})
    for prop_name, prop_data in properties.items():
        if prop_data.get("type") == "title":
            title_array = prop_data.get("title", [])
            if title_array:
                return "".join(t.get("plain_text", "") for t in title_array)
    return "Untitled"

def find_page_by_title(title: str):
    """Finds a page ID by its title among exactly matching pages shared with the integration."""
    results = iterate_paginated_api(
        notion.search,
        query=title,
        filter={"value": "page", "property": "object"}
    )
    
    for page in results:
        if get_page_title(page).strip().lower() == title.strip().lower():
            return page
    return None

def list_notes():
    """Returns a list of titles for all pages the integration has access to."""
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

def extract_text_from_blocks(blocks):
    """Helper to extract text from a list of Notion block objects."""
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

def read_note(title: str):
    """Reads the content of a Notion page by its title."""
    page = find_page_by_title(title)
    if not page:
        return None
        
    page_id = page["id"]
    
    # We need to fetch the blocks (children) of the page
    blocks = iter_note_blocks(notion, page_id)
    
    content = extract_text_from_blocks(blocks)
    return content if content else "(Empty Note)"

def append_to_note(title: str, text: str):
    """Appends a new paragraph to an existing Notion page."""
    page = find_page_by_title(title)
    if not page:
        return f"Error: Note '{title}' not found or integration doesn't have access. Please create it in Notion and share it with the integration."
        
    page_id = page["id"]
    
    # Create the block to append
    new_block = {
        "object": "block",
        "type": "paragraph",
        "paragraph": {
            "rich_text": [
                {
                    "type": "text",
                    "text": {
                        "content": text
                    }
                }
            ]
        }
    }
    
    notion.blocks.children.append(
        block_id=page_id,
        children=[new_block]
    )
    
    return f"Successfully appended content to '{title}'."
