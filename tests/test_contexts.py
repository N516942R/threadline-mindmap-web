"""Layer memberships, lens projection and browser-tool compatibility."""
import json
from test_editor import BrowserCase, EDITOR, old_board
from test_board_tools import REGISTRY


class ContextTests(BrowserCase):
    def setUp(self):
        self.errors = []
        self.start()

    def start(self, mobile=False):
        self.context = self.browser.new_context(
            viewport=dict(width=390, height=844) if mobile else dict(width=1440, height=900),
            has_touch=mobile)
        self.addCleanup(self.context.close)
        self.context.add_init_script(REGISTRY)
        p = self.page = self.context.new_page()
        p.set_default_timeout(3500)
        p.on("pageerror", lambda error: self.errors.append(str(error)))
        p.goto(EDITOR)
        p.evaluate("""board => {
          localStorage.clear()
          localStorage.setItem('threadline.board.v1', JSON.stringify(board))
        }""", old_board())
        p.reload()

    def tearDown(self):
        self.assertEqual(self.errors, [])

    def call(self, tool, **params):
        return self.page.evaluate("([name, params]) => boardTools[name].execute(params)", [tool, params])

    def batch(self, *changes, key="batch", pin=None):
        data = pin or self.call("get_board_context")
        return self.call("apply_board_changes", workspaceId=data["workspaceId"], revision=data["revision"],
                         viewRevision=data["viewRevision"], requestId=key, changes=changes)

    def shown(self):
        ids = self.page.locator(".note").evaluate_all("els => els.map(el => el.dataset.id)")
        self.assertEqual(ids, [n["id"] for n in self.call("find_notes", scope="visible")["notes"]])
        return ids

    def toggle(self, owner):
        self.page.locator(f'.note[data-id="{owner}"] .detail-toggle').click()

    def test_multiple_parents_cycles_and_hidden_selection(self):
        before = self.call("export_board")
        self.page.locator('[data-id="b"] h1').click()
        changes = [dict(op="assign_details", ownerId="a", noteIds=["b", "c"]),
                   dict(op="assign_details", ownerId="b", noteIds=["c"])]
        self.assertTrue(self.batch(*changes)["changed"])
        self.assertEqual(self.shown(), ["a"])
        self.assertEqual(self.call("get_board_context")["selectionCount"], 0)
        self.assertFalse(self.page.locator("#inspector").is_visible())
        after = self.call("export_board")
        self.assertEqual(before["edges"], after["edges"])
        for owner in ("a", "c"):
            result = self.batch(dict(op="assign_details", ownerId=owner, noteIds=["a"]), key=owner)
            self.assertEqual(result["code"], "invalid_context")
            self.assertEqual(after, self.call("export_board"))
        self.toggle("a")
        self.toggle("b")
        self.toggle("b")
        self.assertEqual(self.shown(), ["a", "b", "c"])
        self.toggle("a")
        self.assertEqual(self.shown(), ["a"])
        self.page.locator("#undo").click()
        self.assertEqual(before, self.call("export_board"))

    def test_lens_semantics_stale_view_and_replay(self):
        changes = [dict(op="create_layer", name=ref, ref="$"+ref) for ref in ("Overview", "Balance", "Later")]
        for name, ids in [("Overview", ["a", "b"]), ("Balance", ["a", "c"]), ("Later", ["c"])]:
            changes.append(dict(op="set_membership", layerId="$"+name, noteIds=ids, member=True))
        changes += [dict(op="assign_details", ownerId="a", noteIds=["c"]),
                    dict(op="create_lens", name="Intersection", anyOf=["$Overview"], allOf=["$Balance"], exclude=["$Later"])]
        pin = self.call("get_board_context")
        result = self.batch(*changes, pin=pin)
        self.assertTrue(result["changed"])
        self.assertTrue(self.batch(*changes, pin=pin)["replayed"])
        self.assertEqual(self.shown(), ["a", "b"])
        old = self.call("get_board_context")
        self.page.select_option("#lens-picker", label="Intersection")
        self.toggle("a")
        self.assertEqual(self.shown(), ["a"])
        self.assertEqual(self.call("find_notes")["matches"], 3)
        self.assertEqual(self.call("get_board_context")["revision"], old["revision"])
        self.assertEqual(self.batch(dict(op="delete_note", id="a"), key="stale", pin=old)["code"], "view_conflict")
        self.assertEqual(self.call("find_notes", scope="visible", viewRevision=old["viewRevision"])["code"], "view_conflict")
        self.page.reload()
        self.assertEqual(self.shown(), ["a"])
        self.assertEqual(self.call("get_board_context")["expandedNoteIds"], ["a"])
        self.assertEqual(self.call("list_contexts", limit=2)["nextOffset"], 2)
        self.page.select_option("#lens-picker", value="all")
        self.assertEqual(self.shown(), ["a", "b", "c"])

    def test_detail_creation_rename_orphan_and_undo(self):
        p = self.page
        p.locator('[data-id="a"] h1').click()
        p.click("#add-detail")
        p.fill("#note-title", "Difficulty")
        p.click("#add-detail")
        p.fill("#note-title", "Scaling curves")
        p.click("#close-inspector")
        board = self.call("export_board")
        self.assertEqual(len(board["layers"]), 2)
        child, grandchild = [n["id"] for n in board["notes"][-2:]]
        self.assertEqual([(e["source"], e["destination"]) for e in board["edges"][-2:]], [("a", child), (child, grandchild)])
        self.assertEqual(len(self.shown()), 5)
        self.toggle("a")
        self.assertEqual(self.shown(), ["a", "b", "c"])
        self.toggle("a")
        self.assertEqual(len(self.shown()), 5)
        self.batch(dict(op="update_note", id=child, title="Balance"))
        notes = self.call("read_notes", ids=[child, grandchild], fields=["layers", "details"])["notes"]
        self.assertEqual(notes[0]["details"]["items"][0]["id"], grandchild)
        self.assertEqual(notes[1]["layers"][0]["name"], "Balance")
        self.batch(dict(op="delete_note", id=child), key="delete")
        self.assertEqual(self.shown(), ["a", "b", "c", grandchild])
        self.assertEqual(self.call("list_contexts")["total"], 0)
        p.click("#undo")
        self.assertEqual(len(self.call("export_board")["layers"]), 2)

    def test_create_and_edit_filters_on_canvas(self):
        p = self.page
        p.locator('[data-id="a"] h1').click()
        p.click("#manage-layers")
        p.click("#new-layer")
        p.fill("#context-name", "Gameplay")
        p.click("#context-form button[type=submit]")
        p.locator("#layer-list input").check()
        p.locator("#layer-list select").select_option("anyOf")
        self.assertEqual(self.shown(), ["a"])
        p.click("#save-lens")
        p.fill("#context-name", "MVP")
        p.click("#context-form button[type=submit]")
        p.locator("#layer-list select").select_option("exclude")
        self.assertEqual(self.shown(), ["b", "c"])
        p.click("#discard-lens")
        self.assertEqual(self.shown(), ["a"])
        p.locator("#layer-list select").select_option("exclude")
        p.click("#update-lens")
        p.reload()
        self.assertEqual(self.shown(), ["b", "c"])
        p.click("#contexts-toggle")
        p.locator("#layer-list .icon-button").click()
        p.fill("#context-name", "Balance")
        p.click("#context-form button[type=submit]")
        self.assertEqual(self.call("list_contexts")["items"][0]["name"], "Balance")
        p.locator("#layer-list .icon-button").click()
        p.click("#context-delete")
        self.assertEqual(self.shown(), ["a", "b", "c"])
        p.click("#undo")
        self.assertEqual(self.shown(), ["b", "c"])

    def test_filtered_marquee_and_fit(self):
        p = self.page
        self.batch(dict(op="assign_details", ownerId="c", noteIds=["b"]))
        before = self.call("export_board")
        self.assertEqual(self.shown(), ["a", "c"])
        p.click("#fit")
        self.assertEqual(p.locator(".edge-control").count(), 0)
        def point(x, y):
            return p.locator("#world").evaluate("""(el, pt) => {
              const box = el.getBoundingClientRect()
              const scale = new DOMMatrix(getComputedStyle(el).transform).a
              return [box.x+pt[0]*scale,box.y+pt[1]*scale]
            }""", (x, y))
        p.keyboard.down("Control")
        p.mouse.move(*point(850, 90))
        p.mouse.down()
        p.mouse.move(*point(-20, -25), steps=5)
        p.mouse.up()
        p.keyboard.up("Control")
        self.assertEqual(p.locator(".note.selected").count(), 1)
        p.mouse.move(*point(30, 20))
        p.mouse.down()
        p.mouse.move(*point(70, 40), steps=5)
        p.mouse.up()
        moved = self.call("export_board")
        self.assertEqual(moved["notes"][1:], before["notes"][1:])
        self.assertEqual(moved["edges"], before["edges"])
        p.locator("#canvas").press("Delete")
        self.assertEqual([n["id"] for n in self.call("export_board")["notes"]], ["b", "c"])

    def test_import_migration_and_workspace_isolation(self):
        p = self.page
        self.batch(dict(op="create_detail", ownerId="a", title="Nested", ref="$n"),
                   dict(op="create_layer", name="Free", ref="$l"),
                   dict(op="set_membership", layerId="$l", noteIds=["$n"], member=True),
                   dict(op="create_lens", name="Focus", anyOf=["$l"]))
        original = self.call("export_board")
        self.assertEqual(original["schemaVersion"], 3)
        p.select_option("#lens-picker", label="Focus")
        self.assertEqual(len(self.shown()), 1)
        p.click("#workspace-toggle")
        p.click("#add-workspace")
        def upload(snapshot):
            p.set_input_files("#board-file", {"name":"map.json", "mimeType":"application/json",
                                             "buffer":json.dumps(snapshot).encode()})
            p.locator("#board-dialog").wait_for()
        upload(original)
        p.click("#replace-board")
        self.assertEqual(self.call("export_board"), original)
        self.assertEqual(self.shown(), ["a", "b", "c"])
        broken = self.call("export_board")
        broken["notes"][0]["layerIds"] = ["missing"]
        upload(broken)
        self.assertFalse(p.is_visible("#replace-board"))
        p.locator("#board-dialog button[value=cancel]").click()
        self.assertEqual(self.call("export_board"), original)
        p.click("#workspace-toggle")
        p.locator("#workspace-list button").first.click()
        self.assertEqual(len(self.shown()), 1)

    def test_detail_bulk_assignment_and_layer_toggle(self):
        p = self.page
        before = self.call("export_board")
        world = p.locator("#world").bounding_box()
        p.keyboard.down("Control")
        p.mouse.move(world["x"]+740, world["y"]+130)
        p.mouse.down()
        p.mouse.move(world["x"]-15, world["y"]-24, steps=6)
        p.mouse.up()
        p.keyboard.up("Control")
        self.assertEqual(self.call("get_board_context")["selectionCount"], 3)
        p.click("#contexts-toggle")
        p.select_option("#detail-owner", value="c")
        p.click("#assign-detail")
        self.assertEqual(self.call("export_board")["edges"], before["edges"])
        self.assertEqual(self.shown(), ["c"])
        p.select_option("#lens-picker", value="all")
        p.locator('[data-id="a"] h1').click()
        p.click("#layer-summary")
        p.locator("#layer-links input").uncheck()
        p.select_option("#lens-picker", value="default")
        self.assertEqual(self.shown(), ["a", "c"])
        self.assertEqual(self.call("export_board")["edges"], before["edges"])

    def test_tabs_share_content_but_keep_their_own_current_view(self):
        p = self.page
        other = self.context.new_page()
        other.goto(EDITOR)
        other.select_option("#lens-picker", value="all")
        self.batch(dict(op="assign_details", ownerId="a", noteIds=["b"]))
        other.wait_for_selector(".detail-toggle", timeout=3500)
        self.assertEqual(self.shown(), ["a", "c"])
        self.assertEqual(other.locator(".note").count(), 3)
        self.assertEqual(other.locator("#lens-picker").input_value(), "all")
        self.assertEqual(p.locator("#lens-picker").input_value(), "default")

    def test_touch_layers_and_details(self):
        self.start(mobile=True)
        p = self.page
        self.batch(dict(op="assign_details", ownerId="a", noteIds=["b"]))
        p.locator(".detail-toggle").tap()
        self.assertEqual(self.shown(), ["a", "b", "c"])
        p.tap("#contexts-toggle")
        p.tap("#detail-list .layer-name")
        self.assertEqual(self.shown(), ["b"])
        p.tap("#close-contexts")
        self.assertTrue(p.evaluate("document.body.scrollWidth <= innerWidth"))
        box = p.locator(".note").bounding_box()
        self.assertGreaterEqual(box["x"], 0)
        self.assertLessEqual(box["x"] + box["width"], 390)
