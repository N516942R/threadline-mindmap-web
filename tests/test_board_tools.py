"""Board-tool contracts exercised against the same editor and history as the UI."""

from test_editor import BrowserCase, EDITOR, old_board


REGISTRY = """Object.defineProperty(document, 'modelContext', {
    value: {registerTool(tool) { (window.boardTools ??= {})[tool.name] = tool }}
})"""


class BoardToolTests(BrowserCase):
    def setUp(self):
        self.context = self.browser.new_context(viewport={"width": 1440, "height": 900})
        self.addCleanup(self.context.close)
        self.context.add_init_script(REGISTRY)
        self.page = self.context.new_page()
        self.page.goto(EDITOR)
        self.page.evaluate("""board => {
            localStorage.clear()
            localStorage.setItem('threadline.board.v1', JSON.stringify(board))
        }""", old_board())
        self.page.reload()

    def call(self, name, args=None, page=None):
        return (page or self.page).evaluate("([name, args]) => boardTools[name].execute(args)", [name, args or {}])

    def pin(self):
        result = self.call("get_board_context")
        return {key: result[key] for key in ("workspaceId", "revision")}

    def batch(self, changes, request="test", pin=None):
        return self.call("apply_board_changes", {**(pin or self.pin()), "requestId": request, "changes": changes})

    def test_scoped_reads_and_pagination(self):
        flags = self.page.evaluate("Object.fromEntries(Object.values(boardTools).map(t => [t.name, t.annotations.readOnlyHint]))")
        self.assertEqual(flags, {key: key != "apply_board_changes" for key in
                         ["list_contexts", "export_board", "get_board_context", "find_notes", "read_notes", "apply_board_changes"]})
        self.page.locator('.note[data-id="a"] h1').click()
        context = self.call("get_board_context")
        self.assertEqual(context["selection"], [{"type": "note", "id": "a", "title": "Alpha"}])
        self.assertEqual((context["noteCount"], context["connectionCount"]), (3, 2))
        first = self.call("find_notes", {"limit": 1})
        self.assertEqual(first["notes"], [{"id": "a", "title": "Alpha"}])
        self.assertEqual(self.call("find_notes", {"offset": first["nextOffset"]})["notes"][0]["id"], "b")
        self.assertFalse(self.call("find_notes", {"query": "preface"})["notes"])
        match = self.call("find_notes", {"query": "preface", "searchBody": True, "snippets": True})
        self.assertEqual(match["notes"][0]["match"]["field"], "markdown")
        self.assertEqual(self.call("read_notes")["notes"], [{"id": "a", "title": "Alpha", "description": ""}])
        note = self.call("read_notes", {"fields": ["markdown", "relations"], "markdownLength": 5})["notes"][0]
        self.assertEqual((note["markdown"]["text"], note["markdown"]["nextOffset"]), ("Prefa", 5))
        self.assertEqual(note["relations"]["items"][0]["direction"], "outgoing")
        neighbors = self.call("read_notes", {"ids": ["b"], "fields": ["relations"], "relationLimit": 1,
                                             "relationOffset": 1})["notes"][0]["relations"]
        self.assertEqual((neighbors["items"][0]["noteId"], neighbors["nextOffset"]), ("c", None))
        self.assertEqual(self.call("read_notes", {"ids": ["missing"]})["code"], "not_found")
        self.assertEqual(self.call("find_notes", {"workspaceId": "other"})["code"], "workspace_changed")
        self.assertEqual(self.call("read_notes", {"markdownLength": 0})["code"], "invalid_input")
        self.assertEqual(self.call("get_board_context", {"extra": True})["code"], "invalid_input")

    def test_batch_placement_idempotency_history_and_reload(self):
        before = self.call("export_board")
        pin = self.pin()
        changes = [{"op": "create_note", "ref": "$first", "title": "First", "near": "a", "markdown": "some body"},
                   {"op": "create_note", "ref": "$next", "title": "Next", "near": "a"},
                   {"op": "create_connection", "source": "a", "destination": "$first"},
                   {"op": "create_connection", "source": "$first", "destination": "$next"}]
        result = self.batch(changes, pin=pin)
        self.assertEqual(result["counts"], {"createdNotes": 2, "createdConnections": 2})
        after = self.call("export_board")
        self.assertNotIn("_agentReceipts", after)
        self.assertTrue(all(item["id"] for item in result["created"]))
        boxes = self.page.locator(".note").evaluate_all("els => els.map(el => el.getBoundingClientRect().toJSON())")
        for i in [3, 4]:
            for other in boxes[:i]:
                a = boxes[i]
                self.assertTrue(a["right"] <= other["left"] or a["left"] >= other["right"]
                                or a["bottom"] <= other["top"] or a["top"] >= other["bottom"])
        self.assertTrue(self.batch(changes, pin=pin)["replayed"])
        self.assertEqual(self.batch([{"op": "delete_note", "id": "a"}])["code"], "request_id_conflict")
        self.page.locator("#undo").click()
        self.assertEqual(self.call("export_board"), before)
        self.assertTrue(self.page.locator("#undo").is_disabled())
        self.assertTrue(self.batch(changes, pin=pin)["replayed"])
        self.page.locator("#redo").click()
        self.assertEqual(self.call("export_board"), after)
        self.page.reload()
        self.assertTrue(self.batch(changes, pin=pin)["replayed"])
        self.assertEqual(self.call("export_board"), after)

    def test_atomic_failures_and_noop_leave_history_intact(self):
        before = self.call("export_board")
        pin = self.pin()
        prefix = {"op": "update_note", "id": "a", "title": "Would rename"}
        cases = [
            ({"op": "create_connection", "source": "a", "destination": "b"}, "duplicate_connection"),
            ({"op": "create_connection", "source": "a", "destination": "a"}, "self_connection"),
            ({"op": "delete_connection", "id": "absent"}, "not_found"),
            ({"op": "update_note", "id": "a", "x": 40}, "invalid_input"),
            ({"op": "update_note", "id": "a", "replacePassage": {"from": "absent", "to": "x"}}, "passage_conflict"),
            ({"op": "update_note", "id": "a", "replacePassage": {"from": "a", "to": "x"}}, "passage_conflict"),
        ]
        for invalid, code in cases:
            with self.subTest(code=code):
                self.assertEqual(self.batch([prefix, invalid], pin=pin)["code"], code)
        self.assertFalse(self.batch([{"op": "update_note", "id": "a", "title": "Alpha"}])["changed"])
        self.page.evaluate("() => { Storage.prototype.setItem = () => { throw Error('quota') } }")
        self.assertEqual(self.batch([prefix], "quota")["code"], "storage_unavailable")
        self.assertTrue(self.page.locator("#undo").is_disabled())
        self.assertEqual(self.call("export_board"), before)
        self.assertEqual(self.pin(), pin)

    def test_rewire_delete_cascade_and_precise_markdown(self):
        before = self.call("export_board")
        edge = before["edges"][0]
        changes = [{"op": "update_connection", "id": edge["id"], "destination": "c"},
                   {"op": "update_note", "id": "a", "description": "Summary", "appendMarkdown": " More."},
                   {"op": "update_note", "id": "a", "replacePassage": {"from": "Full body.", "to": "Revised."}}]
        result = self.batch(changes)
        self.assertEqual(result["counts"], {"updatedNotes": 1, "updatedConnections": 1})
        after = self.call("export_board")
        self.assertEqual(after["edges"][0], {**edge, "destination": "c"})
        self.assertTrue(after["notes"][0]["text"].endswith("Revised. More."))
        deleted = self.batch([{"op": "delete_connection", "id": edge["id"]},
                              {"op": "delete_note", "id": "c"}], "delete")
        self.assertEqual(deleted["counts"], {"deletedNotes": 1, "deletedConnections": 2, "cascadeDeletedConnections": 1})
        self.page.locator("#undo").click()
        self.assertEqual(self.call("export_board"), after)

    def test_manual_edit_conflict_focus_draft_and_workspace_switch(self):
        self.page.locator('.note[data-id="a"] h1').dblclick()
        pin = self.pin()
        body = self.page.locator("#note-body")
        body.fill("My draft")
        body.press("Home")
        update = [{"op": "update_note", "id": "b", "title": "Renamed"}]
        self.assertEqual(self.batch(update, pin=pin)["code"], "revision_conflict")
        self.assertTrue(self.batch(update)["changed"])
        self.assertTrue(body.evaluate("el => el === document.activeElement && el.selectionStart === 0"))
        self.assertTrue(self.page.locator("#inspector.floating").is_visible())
        self.assertEqual(body.input_value(), "My draft")
        self.page.locator("#undo").click()
        self.assertEqual(self.call("export_board")["notes"][0]["text"], "My draft")
        self.page.locator("#undo").click()
        self.assertEqual(self.call("export_board")["notes"][0]["text"], old_board()["notes"][0]["text"])
        old = self.pin()
        self.page.locator("#workspace-toggle").click()
        self.page.locator("#add-workspace").click()
        self.assertEqual(self.batch(update, pin=old)["code"], "workspace_changed")
        self.assertFalse(self.call("find_notes", {"query": "Alpha"})["notes"])
        self.page.locator("#workspace-toggle").click()
        self.page.get_by_role("button", name="Original", exact=True).click()
        self.assertEqual(self.batch(update, "switched", old)["code"], "revision_conflict")

    def test_two_tabs_detect_concurrent_change_and_retry(self):
        other = self.context.new_page()
        other.goto(EDITOR)
        other_pin = self.call("get_board_context", page=other)
        pin = self.pin()
        writes = [{"op": "update_note", "id": "a", "title": "From first tab"}]
        applied = self.batch(writes, "cross-tab", pin)
        other.wait_for_function("document.querySelector('[data-id=a] h1').textContent === 'From first tab'")
        args = {"workspaceId": other_pin["workspaceId"], "revision": other_pin["revision"]}
        replay = self.call("apply_board_changes", {**args, "requestId": "cross-tab", "changes": writes}, other)
        self.assertEqual(replay["appliedRevision"], applied["revision"])
        self.assertTrue(replay["replayed"])
        conflict = self.call("apply_board_changes", {**args, "requestId": "different", "changes": writes}, other)
        self.assertEqual(conflict["code"], "revision_conflict")
