"""Interaction regressions for the standalone Threadline editor."""

import json
import os
import unittest
from pathlib import Path

from playwright.sync_api import sync_playwright


EDITOR = (Path(__file__).resolve().parents[1] / "dist" / "index.html").as_uri()


def old_board():
    return {
        "schemaVersion": 1, "boardId": "example-map", "title": "Original", "example": False,
        "notes": [
            {"id": "a", "x": 0, "y": 0, "text": "Preface\n\n## Alpha\n\nFull body.", "tone": "blue"},
            {"id": "b", "x": 540, "y": 0, "text": "Beta", "tone": "green"},
            {"id": "c", "x": 1010, "y": 260, "text": "Gamma", "tone": "gold"},
        ],
        "edges": [
            {"source": "a", "destination": "b", "start": None, "end": None, "bends": [{"x": 395, "y": 32}]},
            {"source": "b", "destination": "c", "start": None, "end": None, "bends": []},
        ],
    }


class EditorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.playwright = sync_playwright().start()
        cls.browser = cls.playwright.chromium.launch(channel=os.getenv("THREADLINE_BROWSER_CHANNEL"))

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()

    def setUp(self):
        self.context = self.browser.new_context(viewport={"width": 1440, "height": 900}, accept_downloads=True)
        self.addCleanup(self.context.close)
        self.page = self.context.new_page()
        self.page.goto(EDITOR)
        self.page.evaluate("""board => {
            localStorage.clear()
            localStorage.setItem('threadline.board.v1', JSON.stringify(board))
        }""", old_board())
        self.page.reload()

    def snapshot(self):
        with self.page.expect_download() as downloading:
            self.page.locator("#export-board").click()
        return json.loads(Path(downloading.value.path()).read_text(encoding="utf-8"))

    def screen_point(self, x, y):
        return self.page.locator("#world").evaluate("""(world, [x, y]) => {
            const rect = world.getBoundingClientRect()
            const matrix = new DOMMatrix(getComputedStyle(world).transform)
            return [rect.left + x * matrix.a, rect.top + y * matrix.d]
        }""", [x, y])

    def drag(self, start, end):
        self.page.mouse.move(*start)
        self.page.mouse.down()
        self.page.mouse.move(*end, steps=6)
        self.page.mouse.up()

    def test_workspace_migration_and_import_with_duplicate_board_id(self):
        first = self.snapshot()
        self.assertEqual(first["boardId"], old_board()["boardId"])
        self.assertEqual(first["notes"][0]["title"], "Alpha")
        self.assertEqual(first["notes"][0]["text"], old_board()["notes"][0]["text"])
        self.assertEqual(first["edges"], old_board()["edges"])
        self.page.locator("#workspace-toggle").click()
        self.page.locator("#add-workspace").click()
        blank = self.snapshot()
        self.assertEqual((blank["notes"], blank["edges"]), ([], []))
        self.page.locator("#board-file").set_input_files({
            "name": "sample.json", "mimeType": "application/json", "buffer": json.dumps(first).encode(),
        })
        self.page.locator("#replace-board").click()
        self.page.locator("#board-title").fill("Imported copy")
        self.page.locator("#board-title").press("Enter")
        self.page.reload()
        self.assertEqual(self.snapshot()["title"], "Imported copy")
        self.page.locator("#workspace-toggle").click()
        self.page.get_by_role("button", name="Original", exact=True).click()
        self.assertEqual(self.snapshot(), first)

    def test_double_click_where_the_docked_editor_would_cover_the_note(self):
        self.page.locator('.note[data-id="c"] h1').dblclick()
        self.page.locator("#inspector.floating").wait_for()
        self.page.locator("#note-body").fill("Draft")
        self.page.locator("#note-body").press("Home")
        self.page.locator("#note-body").press("Delete")
        self.page.locator("#toggle-dock").click()
        self.assertEqual(self.page.locator("#note-body").input_value(), "raft")
        self.assertEqual(self.page.locator(".note").count(), 3)
        self.assertEqual(self.page.locator(".note textarea").count(), 0)

    def test_mixed_selection_and_one_step_history(self):
        before = self.snapshot()
        self.page.keyboard.down("Control")
        self.drag(self.screen_point(700, 78), self.screen_point(5, -24))
        self.page.keyboard.up("Control")
        self.assertEqual(self.page.locator(".note.selected").count(), 2)
        self.assertEqual(self.page.locator(".edge-control.selected").count(), 1)
        self.drag(self.screen_point(35, 25), self.screen_point(105, 61))
        moved = self.snapshot()
        self.assertEqual(moved["notes"][0]["x"], before["notes"][0]["x"] + 70)
        self.assertEqual(moved["edges"][0]["bends"], [{"x": 465, "y": 68}])
        self.assertEqual(moved["notes"][2], before["notes"][2])
        self.page.locator("#canvas").focus()
        self.page.keyboard.press("Delete")
        deleted = self.snapshot()
        self.assertEqual([note["id"] for note in deleted["notes"]], ["c"])
        self.assertEqual(deleted["edges"], [])
        self.page.locator("#undo").click()
        self.assertEqual(self.snapshot(), moved)
        self.page.locator("#undo").click()
        self.assertEqual(self.snapshot(), before)


if __name__ == "__main__":
    unittest.main()
