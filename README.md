# Threadline

Threadline is a standalone mind-map editor with Markdown notes and connections. Open `dist/index.html` in a browser to use it locally. Workspaces are saved in that browser profile for the address where you opened the editor.

## Work with your map

Select one note to resize it using any of its four sides or corners. Its connections follow the new outline. The floating editor has the same eight grips. A focused grip also responds to arrow keys. Each connection receives a persistent color shared by its line and arrowhead. Board exports include these colors and resized card dimensions.

- Click the **Threadline** logo or name to switch workspaces or create an empty one. Rename the active workspace in the top bar. The last active workspace reopens on reload. An existing single-board installation opens its saved map as the first workspace.
- A note shows its title and optional one-line description. Click it to edit those fields and the Markdown body in the right-hand panel. **Preview** renders the Markdown. **Details** lists the note ID and incoming and outgoing connections.
- Double-click a note to float the same editor above the map. Drag its title bar to move it, drag its lower-right corner to resize it, or use the dock button to return it to the right. Panning or zooming the map keeps the floating editor in place.
- Drag the background to pan. Hold **Ctrl** (or **Command** on macOS) and drag the background to box-select intersecting notes and connection curves. Drag any selected item to move the group. A connection between two selected notes keeps its shape. Dragging a selected line with an unselected endpoint moves its bends and keeps that endpoint attached to its note.
- Press **Delete** with the map focused to remove selected items. Deleting a note also removes its connections. Undo or redo each group move or deletion in one step. Each workspace has its own editing history for the current session.

## Explore a map at different levels of detail

Select a note and choose **Add detail**. A new note appears nearby with a connection from its owner. The owner's **+** and **−** control shows the number of direct details. Nested groups can expand independently. The group follows its owner's title, even when two owners have the same title.

To group existing notes, select them, open **Layers**, choose **As details of…** and click **Assign**. Existing connections keep their direction and shape. A note can belong to several groups. Circular detail membership is rejected. Removing the last member dissolves a detail group. Ungrouping preserves notes and connections. Deleting an owner keeps its detail notes and removes the owner's own connections.

- **Default** starts with notes that do not belong to a detail group. Expand a note to reveal its details. Collapsing one group leaves notes visible if another open group or filter still includes them.
- **Show all** displays the entire map. The layout is shared across views. **Fit notes to view** uses visible notes and connections only.
- Choose **Layers** → **New layer** to create a named, colored group. With one or more notes selected, check boxes to add them to layers. Individual notes also have a **Layers** section in the editor.
- Click a layer name to preview it or set its menu to **Any of**, **All of**, or **Exclude**. A note must match at least one active Any filter (when present) and every All filter. With neither, the starting set is Default. Exclusions also apply to expanded details. Connections appear when both ends are visible.
- Use **Save as** to name a lens. Pick a saved lens in the top bar, adjust the filters and choose **Update**, **Save as** or **Discard**. The browser remembers the last chosen lens and expanded notes per workspace. Unsaved filter previews are temporary.

For example, set both *MVP* and *Balancing* to **All of** and *Later* to **Exclude**. Save the result as *Balance review*. A normal **New note** in a filtered view joins all required layers and the first allowed Any layer. **Add detail** creates a member of its owner's group instead.

Switching lenses or opening and closing groups leaves undo history intact. Edits to groups, membership and saved lenses can be undone. Filtering is a viewing aid. The full graph remains available to exports and workspace tools.

## Move a board

Choose **Export** to download the active workspace as a local `.threadline.json` snapshot. Choose **Import** and review the title and counts before replacing the active map. Undo restores its previous contents during the same session. To keep both maps, create a new workspace and import into it.

Version 3 snapshots include the full map with board ID, titles, descriptions, Markdown, layout, connection geometry, layer memberships, detail groups and saved lenses. The current view stays local. Version 2, version 1 and unversioned boards open with no layer assignments. For older boards without explicit titles, the first Markdown heading or first nonempty line becomes the title. Original Markdown and existing IDs are preserved. Reload older editor tabs before editing an upgraded board. Keep real exports outside your source checkout.

## Work on the open board with an agent

Open Threadline in a browser with website tools enabled. Select a note and ask, for example, “Add three steps under the selected note, connect each one to it and give each step a one-line description.” The changes appear on the map. One **Undo** reverses the batch. The tools work on the workspace open in that tab and use its browser-local storage. Different browser profiles have their own boards.

| Tool | What to use it for |
| --- | --- |
| `get_board_context` | Get the workspace ID, revision, view revision, lens, filters, expansions, visible and total counts, and paginated selection. |
| `list_contexts` | List free layers, detail groups with owner IDs, and saved lens rules. Page with `offset` and `limit`. |
| `find_notes` | Find notes anywhere on the open board by title or description. Enable `searchBody` for Markdown and `snippets` for a short matching passage. Omit the query to list notes. |
| `read_notes` | Read the selection or up to ten note IDs. Choose `title`, `description`, `markdown` or `relations`. Markdown and neighbor lists have independent offsets and limits. Relations include direction, connection ID and neighboring note. |
| `apply_board_changes` | Change notes, directed connections, layers, memberships and lenses in one ordered batch of up to 64 changes. Deleting a note includes its attached connections. |
| `export_board` | Get the full active workspace with Markdown, colors and geometry, equivalent to **Export**. |

Use the `workspaceId` and `revision` from a focused read for the write. Both can also pin a follow-up read or a page of results. Name each write with a unique `requestId`. Retry the same changes with that ID if a response gets lost. Threadline remembers the latest 32 receipts per workspace across reloads. A replay returns the original `appliedRevision` and the current `revision`. After a revision conflict, read the affected notes again before issuing a new edit.

For example, the following `changes` adds a note beside an existing parent and connects it in one write. Substitute the parent ID returned by a read. A `$ref` refers to a note created earlier in this batch.

```json
[
  {"op": "create_note", "ref": "$draft", "near": "parent-id", "title": "First draft", "description": "Outline the argument"},
  {"op": "create_connection", "source": "parent-id", "destination": "$draft"}
]
```

In `update_note`, use `markdown` to replace the body, `appendMarkdown` to add text, or `replacePassage: {"from": "...", "to": "..."}` to replace one exact, unique passage. Omitted fields keep their values. Use `update_connection` with its ID and a new `source`, `destination`, or both. Its ID, color, anchors and bends survive the edit. Older boards acquire connection IDs when opened or imported. A successful write returns change counts and new IDs. Invalid changes fail the entire batch.

For view-specific tasks, request `scope: "visible"` in `find_notes`. The default is `"board"`. Include the optional `viewRevision` with `workspaceId` and `revision` to detect view changes across reads or before a write. Read the current context again on `view_conflict`. In `read_notes`, request `layers` for memberships and `details` for direct children, paged with the relation controls.

Example changes for an existing note named by its ID:

```json
[
  {"op":"create_layer","ref":"$balance","name":"Balancing","color":"#9fdac0"},
  {"op":"create_detail","ref":"$curve","ownerId":"existing-id","title":"Scaling curves"},
  {"op":"set_membership","layerId":"$balance","noteIds":["existing-id","$curve"],"member":true},
  {"op":"create_lens","name":"Balance review","anyOf":["$balance"]}
]
```

Use `assign_details` with `ownerId` and `noteIds` to group existing notes without drawing edges. Set `member` to false in `set_membership` to remove assignments. Use `update_layer` or `delete_layer` with the layer ID. Detail names follow the owner. Use `update_lens` or `delete_lens` with the lens ID. Filter arrays `anyOf`, `allOf` and `exclude` contain layer IDs. Omitted arrays stay unchanged on update. An empty array clears a rule. The user chooses the active lens.

## Deploy your own private ChatGPT Site

1. Download or clone this repository. For a private GitHub copy, create a separate private repository. GitHub forks of public repositories are public.
2. Start a fresh deployment directory and copy in `dist/` and `LICENSE`. Keep your Site-specific hosting manifest in that deployment checkout.
3. Open the fresh directory in Codex, select the ChatGPT account or workspace where you want to own the Site, and ask:

   > Use @Sites to create a new private ChatGPT Site from this directory. Publish dist/index.html as a static site, save the new project ID in .openai/hosting.json, and give me the deployed URL.

4. Open your new Site and review its audience in **Share**. Keep the newly generated manifest in your own deployment checkout. For subsequent updates, ask Sites to publish the revised `dist/` to that existing project.

GitHub stores the source. Publishing a revision to ChatGPT Sites is a separate step. If you already own a Threadline Site, use its existing checkout and manifest when updating it.

[ChatGPT Sites guide](https://help.openai.com/en/articles/20001339-creating-and-using-chatgpt-sites) · [GitHub fork visibility](https://docs.github.com/en/pull-requests/reference/forks)

## Run the interaction tests

Install Python's `playwright` package and its Chromium browser (`python -m playwright install chromium`), then run `python -m unittest discover -s tests`. The tests open the standalone HTML in temporary browser contexts. To use an installed Edge browser, set `THREADLINE_BROWSER_CHANNEL` to `msedge`.
