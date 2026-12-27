"""Regression tests against mocked Notion responses; no external credentials needed."""
import os
import unittest
from unittest.mock import Mock, patch

from app import notion_tools

with patch.dict(os.environ, {"NOTION_API_KEY": "test-token"}), patch("notion_client.Client"):
    import notion_service

import server
from app.main import run_tool


def page(page_id, title):
    return {
        "id": page_id,
        "properties": {"Name": {"type": "title", "title": [{"plain_text": title}]}},
    }


def block(text, block_id=None, has_children=False, block_type="paragraph"):
    return {
        "id": block_id, "type": block_type, "has_children": has_children,
        block_type: {"rich_text": [{"plain_text": text}]},
    }


def response(results, next_cursor=None):
    return {"results": results, "has_more": next_cursor is not None, "next_cursor": next_cursor}


class NotionPaginationTests(unittest.TestCase):
    def setUp(self):
        self.client = Mock()
        self.patch_app = patch.object(notion_tools, "Client", return_value=self.client)
        self.patch_service = patch.object(notion_service, "notion", self.client)
        self.patch_app.start()
        self.patch_service.start()
        self.addCleanup(self.patch_app.stop)
        self.addCleanup(self.patch_service.stop)

    def implementations(self):
        """Exercise both the FastAPI tool functions and the MCP service functions."""
        return (
            (
                lambda: notion_tools.list_notes("test-token"),
                lambda title: notion_tools.read_note("test-token", title),
                lambda title, text: notion_tools.append_to_note("test-token", title, text),
            ),
            (notion_service.list_notes, notion_service.read_note, notion_service.append_to_note),
        )

    def test_list_notes_includes_all_search_pages(self):
        for list_notes, _, _ in self.implementations():
            with self.subTest(list_notes=list_notes):
                self.client.reset_mock()
                self.client.search.side_effect = [
                    response([page("1", "Beta")], "page-2"),
                    response([page("2", "Alpha"), page("3", "Beta")]),
                ]
                self.assertEqual(list_notes(), ["Alpha", "Beta"])
                self.assertEqual(self.client.search.call_args_list[1].kwargs["start_cursor"], "page-2")

    def test_read_matches_later_search_result_and_reads_all_block_pages(self):
        for _, read_note, _ in self.implementations():
            with self.subTest(read_note=read_note):
                self.client.reset_mock()
                self.client.search.side_effect = [
                    response([page("1", "Notebook")], "search-2"),
                    response([page("2", "Note")]),
                ]
                self.client.blocks.children.list.side_effect = [
                    response([block("first")], "blocks-2"),
                    response([block("second")]),
                ]
                self.assertEqual(read_note("Note"), "first\nsecond")
                self.assertEqual(
                    self.client.blocks.children.list.call_args_list[1].kwargs["start_cursor"], "blocks-2"
                )
                self.assertTrue(all(call.kwargs["block_id"] == "2"
                                    for call in self.client.blocks.children.list.call_args_list))

    def test_nested_blocks_are_read_in_order_across_pages(self):
        for _, read_note, _ in self.implementations():
            with self.subTest(read_note=read_note):
                self.client.reset_mock()
                self.client.search.side_effect = [response([page("note", "Note")])]
                pages = {
                    ("note", None): response(
                        [block("parent", "parent-id", True), block("sibling"),
                         block("other note", "separate", True, "child_page")], "root-2"
                    ),
                    ("parent-id", None): response([block("child", "child-id", True)], "nested-2"),
                    ("child-id", None): response([block("grandchild")]),
                    ("parent-id", "nested-2"): response([block("last child")]),
                    ("note", "root-2"): response([block("last root")]),
                }
                self.client.blocks.children.list.side_effect = (
                    lambda block_id, start_cursor: pages[block_id, start_cursor]
                )
                self.assertEqual(
                    read_note("Note"),
                    "parent\nchild\ngrandchild\nlast child\nsibling\nother note\nlast root",
                )
                self.assertEqual(
                    [call.kwargs["block_id"] for call in self.client.blocks.children.list.call_args_list],
                    ["note", "parent-id", "child-id", "parent-id", "note"],
                )

    def test_read_refuses_duplicate_title_on_later_search_page(self):
        for _, read_note, _ in self.implementations():
            with self.subTest(read_note=read_note):
                self.client.reset_mock()
                self.client.search.side_effect = [
                    response([page("1", "Note")], "search-2"),
                    response([page("2", "note")]),
                ]
                with self.assertRaisesRegex(ValueError, "Multiple Notion pages"):
                    read_note("Note")
                self.client.blocks.children.list.assert_not_called()

    def test_append_refuses_duplicate_title_without_modifying_either_page(self):
        for _, _, append_to_note in self.implementations():
            with self.subTest(append_to_note=append_to_note):
                self.client.reset_mock()
                self.client.search.side_effect = [
                    response([page("1", "Note")], "search-2"),
                    response([page("2", "Note")]),
                ]
                with self.assertRaisesRegex(ValueError, "Multiple Notion pages"):
                    append_to_note("Note", "new text")
                self.client.blocks.children.append.assert_not_called()

    def test_web_tool_reports_ambiguous_title_without_writing(self):
        self.client.search.side_effect = [response([page("1", "Note"), page("2", "Note")])]
        result = run_tool("append_to_note", {"title": "Note", "text": "new text"}, "test-token")
        self.assertIn("Multiple Notion pages", result)
        self.client.blocks.children.append.assert_not_called()

    def test_mcp_reports_missing_note_without_claiming_success(self):
        self.client.search.side_effect = [response([])]
        result = server.append_to_note_tool("missing", "new text")
        self.assertIn("not found", result)
        self.client.blocks.children.append.assert_not_called()

    def test_mcp_reports_ambiguous_title_without_writing(self):
        self.client.search.side_effect = [response([page("1", "Note"), page("2", "Note")])]
        result = server.append_to_note_tool("Note", "new text")
        self.assertIn("Multiple Notion pages", result)
        self.client.blocks.children.append.assert_not_called()

    def test_append_finds_page_on_later_search_result(self):
        for _, _, append_to_note in self.implementations():
            with self.subTest(append_to_note=append_to_note):
                self.client.reset_mock()
                self.client.search.side_effect = [
                    response([page("1", "Notebook")], "search-2"),
                    response([page("2", "Note")]),
                ]
                self.assertEqual(append_to_note("Note", "new text"), "Successfully appended content to 'Note'.")
                self.assertEqual(self.client.blocks.children.append.call_args.kwargs["block_id"], "2")


if __name__ == "__main__":
    unittest.main()
