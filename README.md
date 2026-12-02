# Threadline

Threadline is a standalone mind-map editor with Markdown notes and connections. Open `dist/index.html` in a browser to use it locally. Boards are saved in that browser profile for the address where you opened the editor. A fresh deployment starts with the example board.

## Deploy your own private ChatGPT Site

1. Download or clone this repository. For a private GitHub copy, create a separate private repository. GitHub forks of public repositories are public.
2. Start a fresh project directory and copy in `dist/` and `LICENSE`. The upstream `.openai/hosting.json` identifies the maintainer’s deployment. Leave it in the upstream checkout so your new project starts without a Site identity.
3. Open the fresh directory in Codex, select the ChatGPT account or workspace where you want to own the Site, and ask:

   > Use @Sites to create a new private ChatGPT Site from this directory. Publish dist/index.html as a static site, save the new project ID in .openai/hosting.json, and give me the deployed URL.

4. Open your new Site and review its audience in **Share**. Keep the newly generated manifest in your own deployment checkout. For subsequent updates, ask Sites to publish the revised `dist/` to that existing project.

GitHub stores the source. Publishing a revision to ChatGPT Sites is a separate step. If you already own a Threadline Site, use its existing checkout and manifest when updating it.

[ChatGPT Sites guide](https://help.openai.com/en/articles/20001339-creating-and-using-chatgpt-sites) · [GitHub fork visibility](https://docs.github.com/en/pull-requests/reference/forks)
