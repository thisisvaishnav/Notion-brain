import os
import sys
from dotenv import load_dotenv

# Test script for notion API
# Loads NOTION_API_KEY from .env file automatically
load_dotenv()

NOTION_API_KEY = os.environ.get("NOTION_API_KEY")

if not NOTION_API_KEY:
    print("Environment variable NOTION_API_KEY is not set.")
    sys.exit(1)

try:
    from notion_service import list_notes, read_note, append_to_note
except ImportError:
    print("Could not import notion_service. Ensure you are running this from the correct directory.")
    sys.exit(1)

def run_tests():
    print("Testing connection to Notion...")
    
    try:
        notes = list_notes()
        print(f"Success! Found {len(notes)} notes shared with this integration:")
        for note in notes:
            print(f" - {note}")
    except Exception as e:
        print(f"Error calling list_notes: {e}")
        print("\nNote: For this to work, you MUST go to your Notion pages, click '...' and 'Connect to' your integration.")

if __name__ == "__main__":
    run_tests()
