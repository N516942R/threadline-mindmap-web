# Threadline

Threadline is a standalone mind-map editor with Markdown notes and connections. Open `dist/index.html` in a browser to use it locally. Workspaces are saved in that browser profile for the address where you opened the editor.

## Work with your map

Select one note to resize it using any of its four sides or corners. Its connections follow the new outline. The floating editor has the same eight grips. A focused grip also responds to arrow keys. Each connection receives a persistent color shared by its line and arrowhead. Board exports include these colors and resized card dimensions.

- Click the **Threadline** logo or name to switch workspaces or create an empty one. Rename the active workspace in the top bar. The last active workspace reopens on reload. An existing single-board installation opens its saved map as the first workspace.
- A note shows its title and optional one-line description. Click it to edit those fields and the Markdown body in the right-hand panel. **Preview** renders the Markdown. **Details** lists the note ID and incoming and outgoing connections.
- Double-click a note to float the same editor above the map. Drag its title bar to move it, drag its lower-right corner to resize it, or use the dock button to return it to the right. Panning or zooming the map keeps the floating editor in place.
- Drag the background to pan. Hold **Ctrl** (or **Command** on macOS) and drag the background to box-select intersecting notes and connection curves. Drag any selected item to move the group. A connection between two selected notes keeps its shape. Dragging a selected line with an unselected endpoint moves its bends and keeps that endpoint attached to its note.
- Press **Delete** with the map focused to remove selected items. Deleting a note also removes its connections. Undo or redo each group move or deletion in one step. Each workspace has its own editing history for the current session.

## Move a board

Choose **Export** to download the active workspace as a local `.threadline.json` snapshot. Choose **Import** and review the title and counts before replacing the active map. Undo restores its previous contents during the same session. To keep both maps, create a new workspace and import into it.

Version 2 snapshots include the board ID, note titles, descriptions, Markdown, layout, and connection geometry. Version 1 and unversioned boards can also be imported. Their note titles come from the first Markdown heading or first nonempty line, with the original Markdown preserved. Boards with an ID keep it. Older boards without an ID receive one. Keep real exports outside your source checkout.

## Work on the open board with an agent

Open Threadline in a browser with website tools enabled. Select a note and ask, for example, “Add three steps under the selected note, connect each one to it and give each step a one-line description.” The changes appear on the map. One **Undo** reverses the batch. The tools work on the workspace open in that tab and use its browser-local storage. Different browser profiles have their own boards.

| Tool | What to use it for |
| --- | --- |
| `get_board_context` | Get the workspace ID, revision, counts and selected notes or connections. Large selections are paginated. |
| `find_notes` | Find notes anywhere on the open board by title or description. Enable `searchBody` for Markdown and `snippets` for a short matching passage. Omit the query to list notes. |
| `read_notes` | Read the selection or up to ten note IDs. Choose `title`, `description`, `markdown` or `relations`. Markdown and neighbor lists have independent offsets and limits. Relations include direction, connection ID and neighboring note. |
| `apply_board_changes` | Create, edit or delete notes and directed connections in one ordered batch of up to 64 changes. Deleting a note includes its attached connections. |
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
