# Media Control MCP server

Lets llm-workspace's model control the sound and playback of **any Windows app**, not only Spotify: _"Set the volume to 30%"_, _"Pause the YouTube video"_, _"Lower Chrome but leave Discord"_.

No account, API key or configuration needed. Needs Windows with WSL.

## Tools

| Tool             | Arguments                                                                     | What it does                                         |
| ---------------- | ----------------------------------------------------------------------------- | ---------------------------------------------------- |
| `now_playing`    | –                                                                             | What plays in which app, the volume, apps with sound |
| `set_volume`     | `action` (`set`, `up`, `down`, `mute`, `unmute`), `percent`, `app` (optional) | Volume of the computer or of one app                 |
| `media`          | `action` (`play`, `pause`, `next`, `previous`), `app` (optional)              | Controls what is already open                        |
| `search_youtube` | `query`                                                                       | Opens YouTube results in the browser                 |
| `lock_pc`        | –                                                                             | Locks the screen, nothing is closed                  |

## Run

From the repo root, `./start.sh` starts this server. On its own:

```bash
cd mcp-servers/media-control
uv run media-control-mcp    # http://127.0.0.1:8773/mcp
```

## Connect it

A fresh install is connected automatically. On an existing install, add it once in **Admin Panel → Settings → Integrations → External Tool Servers → Add Connection**:

| Field     | Value                                      |
| --------- | ------------------------------------------ |
| Type      | click **OpenAPI** so it changes to **MCP** |
| Name / ID | `Media Control` / `media-control`          |
| URL       | `http://host.docker.internal:8773/mcp`     |
| Auth      | **None**                                   |

Then turn on **Media Control** in the tools menu of a chat.

## How it works

One fixed PowerShell script uses the official Windows interfaces: Core Audio for the volume and System Media Transport Controls for playback, the same as the media keys. So it reads the real state and never sends a blind play/pause toggle. Each call takes one to three seconds.

## Good to know

- A website is controlled through its browser: YouTube is `chrome`, `firefox`... All tabs of a browser share one volume.
- `search_youtube` opens the results page in your default browser and you pick the video. To play a song by name, use the [Spotify](../spotify/) server.
- An app name must match one app. An unclear one is never guessed, the model asks you.
- An app appears only when it reports its media or sound to Windows.

## Configuration

Environment variables, `workspace.env` (repo root) or `mcp-servers/media-control/.env`. All optional.

| Variable                 | Default     |                                               |
| ------------------------ | ----------- | --------------------------------------------- |
| `MEDIA_CONTROL_MCP_HOST` | `127.0.0.1` |                                               |
| `MEDIA_CONTROL_MCP_PORT` | `8773`      |                                               |
| `MEDIA_MAX_VOLUME`       | `80`        | Loudest system volume the model can choose, % |

## Safety and privacy

- The script is fixed. Requests travel as base64 JSON and are used only as data (injection is covered by tests).
- It cannot shut down, restart or close anything, and the only thing it opens is a YouTube search. The script checks the address again before opening it.
- The model cannot raise the system volume above `MEDIA_MAX_VOLUME`.
- **With a cloud model, titles from `now_playing` are sent to that model's provider.** Titles come from web pages, so they are shortened to one line.
- YouTube searches go to Google, from your browser and your account there.
- Titles and searches are not logged. Listens on `127.0.0.1` only, with DNS-rebinding protection.

## Tests

```bash
uv run pytest
```

The tests use fakes, so nothing on your computer changes.
