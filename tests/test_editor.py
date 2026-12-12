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


class BrowserCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.playwright = sync_playwright().start()
        cls.browser = cls.playwright.chromium.launch(channel=os.getenv("THREADLINE_BROWSER_CHANNEL"))

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()


class EditorTests(BrowserCase):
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
        self.assertEqual([{k: v for k, v in edge.items() if k not in ("id", "color")} for edge in first["edges"]], old_board()["edges"])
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

    def assert_grip_moves(self, element, direction):
        grip = element.locator(f'.size-grip[data-direction="{direction}"]')
        before = element.bounding_box()
        handle = grip.bounding_box()
        start = (handle["x"] + handle["width"] / 2, handle["y"] + handle["height"] / 2)
        dx = 13 if "e" in direction else -13 if "w" in direction else 0
        dy = 9 if "s" in direction else -9 if "n" in direction else 0
        self.drag(start, (start[0] + dx, start[1] + dy))
        after = element.bounding_box()
        for key, delta in [("x", min(0, dx)), ("y", min(0, dy)), ("width", abs(dx)), ("height", abs(dy))]:
            self.assertAlmostEqual(after[key], before[key] + delta, delta=1.6, msg=(direction, key))

    def test_all_card_grips_at_zoom_and_floating_window_grips(self):
        note = self.page.locator('.note[data-id="b"]')
        self.page.locator("#zoom-out").click()
        note.locator("h1").click()
        before = self.snapshot()
        old_path = self.page.locator(".edge-line").first.get_attribute("d")
        for side in ("n", "ne", "e", "se", "s", "sw", "w", "nw"):
            self.assert_grip_moves(note, side)
        after = self.snapshot()
        self.assertNotEqual(self.page.locator(".edge-line").first.get_attribute("d"), old_path)
        self.assertGreater(after["notes"][1]["width"], 278)
        for _ in range(8):
            self.page.locator("#undo").click()
        self.assertEqual(self.snapshot(), before)
        for _ in range(8):
            self.page.locator("#redo").click()
        self.assertEqual(self.snapshot(), after)
        self.page.reload()
        self.assertEqual(self.snapshot(), after)
        self.page.locator("#board-file").set_input_files({
            "name": "sized.json", "mimeType": "application/json", "buffer": json.dumps(after).encode(),
        })
        self.page.locator("#replace-board").click()
        self.assertEqual(self.snapshot(), after)
        note.locator("h1").dblclick()
        for side in ("n", "ne", "e", "se", "s", "sw", "w", "nw"):
            self.assert_grip_moves(self.page.locator("#inspector"), side)
        self.assertEqual(self.snapshot(), after)

    def test_edge_colors_when_created_selected_and_reloaded(self):
        self.page.locator('.note[data-id="a"] .connect').click()
        self.page.locator('.note[data-id="c"] h1').click()
        result = self.snapshot()
        colors = [edge["color"] for edge in result["edges"]]
        self.assertEqual(len(set(colors)), 3)
        for i, color in enumerate(colors):
            rgb = "rgb(%d, %d, %d)" % tuple(int(color[j:j+2], 16) for j in (1, 3, 5))
            edge = self.page.locator(".edge-control").nth(i)
            for selector in (".edge-line", "marker path"):
                self.assertEqual(edge.locator(selector).evaluate("p => getComputedStyle(p).stroke"), rgb)
        self.page.reload()
        self.assertEqual(self.snapshot(), result)

    def test_existing_v2_slot_and_webmcp_export(self):
        stored = self.snapshot()
        stored["schemaVersion"] = 2
        del stored["layers"], stored["lenses"]
        for note in stored["notes"]:
            del note["layerIds"]
        for edge in stored["edges"]:
            del edge["color"]
            del edge["id"]
        self.page.evaluate("v => localStorage.setItem('threadline.board.v1', JSON.stringify(v))", stored)
        self.page.add_init_script("""Object.defineProperty(document, 'modelContext', {
            value: { registerTool(tool) { (window.testTools ??= {})[tool.name] = tool } }
        })""")
        self.page.reload()
        upgraded = self.snapshot()
        self.assertEqual(upgraded["schemaVersion"], 3)
        self.assertEqual(upgraded["layers"], [])
        self.assertTrue(all(not note["layerIds"] for note in upgraded["notes"]))
        self.assertTrue(all(edge["color"] and edge["id"] for edge in upgraded["edges"]))
        self.assertEqual(self.page.evaluate("JSON.parse(localStorage.getItem('threadline.board.v1'))"), upgraded)
        self.page.locator("#zoom-in").click()
        note = self.page.locator('.note[data-id="a"]')
        note.locator("h1").click()
        self.assert_grip_moves(note, "se")
        self.assertEqual(self.page.evaluate("window.testTools.export_board.execute({})"), self.snapshot())
        note.locator("h1").dblclick()
        window = self.page.locator("#inspector")
        before = window.bounding_box()
        grip = window.locator('[data-direction="nw"]').bounding_box()
        self.drag((grip["x"]+7, grip["y"]+7), (0, 0))
        after = window.bounding_box()
        self.assertAlmostEqual(after["x"]+after["width"], before["x"]+before["width"], delta=1)
        self.assertAlmostEqual(after["y"]+after["height"], before["y"]+before["height"], delta=1)
        self.assertGreaterEqual(after["y"], self.page.locator("#canvas").bounding_box()["y"])


if __name__ == "__main__":
    unittest.main()
