# Threadline

Threadline is a standalone mind-map editor with Markdown notes and connections. Open `dist/index.html` in a browser to use it locally. Workspaces are saved in that browser profile for the address where you opened the editor.

## Work with your map

Select one note to resize it using any of its four sides or corners. Its connections follow the new outline. The floating editor has the same eight grips. A focused grip also responds to arrow keys. Each connection receives a persistent color shared by its line and arrowhead. Board exports include these colors and resized card dimensions.

- Click the **Threadline** logo or name to switch workspaces or create an empty one. Rename the active workspace in the top bar. The last active workspace reopens on reload. An existing single-board installation opens its saved map as the first workspace.
- A note shows its title and optional one-line description. Click it to edit those fields and the Markdown body in the right-hand panel. **Preview** renders the Markdown. **Details** lists the note ID and incoming and outgoing connections.
- Double-click a note to float the same editor above the map. Drag its title bar to move it, drag its lower-right corner to resize it, or use the dock button to return it to the right. Panning or zooming the map keeps the floating editor in place.
- Drag the background to pan. Hold **Ctrl** (or **Command** on macOS) and drag the background to box-select intersecting notes and connection curves. Drag any selected item to move the group. A connection between two selected notes keeps its shape. Dragging a selected line with an unselected endpoint moves its bends and keeps that endpoint attached to its note.
- Press **Delete** with the map focused to remove selected items. Deleting a note also removes its connections. Undo or redo each group move or deletion in one step. Each workspace has its own editing history for the current session.

## Move a board or read it with an agent

Choose **Export** to download the active workspace as a local `.threadline.json` snapshot. Choose **Import** and review the title and counts before replacing the active map. Undo restores its previous contents during the same session. To keep both maps, create a new workspace and import into it.

Version 2 snapshots include the board ID, note titles, descriptions, Markdown, layout, and connection geometry. Version 1 and unversioned boards can also be imported. Their note titles come from the first Markdown heading or first nonempty line, with the original Markdown preserved. Boards with an ID keep it. Older boards without an ID receive one. Keep real exports outside your source checkout.

With the editor open in a WebMCP-enabled browser, ask your agent to read the current board with `export_board` and input `{}`. For example, “Which notes connect to the writing step?” The tool returns the same board data as the file export, including text currently being edited. The editor uses browser-local storage and requires no API key.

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
