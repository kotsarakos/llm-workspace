# MCP servers

Custom [Model Context Protocol](https://modelcontextprotocol.io) servers that give llm-workspace's local models tools to act on your computer. `./start.sh` (repo root) starts every server. A fresh install connects them to the web UI automatically; an existing install keeps its saved connections, so add a new server once in the admin settings (see its README).

| Folder                             | MCP server                                  | Tools                                                                                                       | Port |
| ---------------------------------- | ------------------------------------------- | ----------------------------------------------------------------------------------------------------------- | ---- |
| [`spotify/`](spotify/)             | **Spotify**                                 | `open_spotify`, `close_spotify`, `restart_spotify`, `playback`, `search_music`, `play_music`, `now_playing` | 8765 |
| [`notifications/`](notifications/) | **Notifications**                           | `notify`, `set_reminder`, `list_reminders`, `cancel_reminder`                                               | 8767 |
| [`pc-specs/`](pc-specs/)           | **PC Specs** (read-only)                    | `get_pc_specs`                                                                                              | 8768 |
| [`weather/`](weather/)             | **Weather** (read-only)                     | `get_weather`                                                                                               | 8769 |
| [`file-finder/`](file-finder/)     | **File Finder** (read-only)                 | `find_file`                                                                                                 | 8770 |
| [`email/`](email/)                 | **Email** (drafts only, you send)           | `draft_email`                                                                                               | 8771 |
| [`focus/`](focus/)                 | **Focus** (calls Spotify and Notifications) | `start_focus`, `focus_status`, `stop_focus`                                                                 | 8772 |
| [`media-control/`](media-control/) | **Media Control** (Windows)                 | `now_playing`, `set_volume`, `media`, `search_youtube`, `lock_pc`                                           | 8773 |
| [`nasa/`](nasa/)                   | **NASA** (read-only)                        | 21 tools: asteroids, space weather, Earth, Mars rovers, exoplanets, picture of the day                      | 8774 |

## How it fits together

```
llm-workspace (Docker) ──MCP / Streamable HTTP──► spotify MCP server (host) ──┬─► Spotify Web API
       ▲                                                                       └─► Spotify desktop app (PowerShell)
  local model (Ollama) decides which tool to call
```

## Conventions for new servers

- **One folder per server, named after what it controls** (`spotify/`, `email/`, ...). Package `<name>_mcp`, command `<name>-mcp`.
- `server.py` only declares MCP tools; the logic lives in plain modules so it is unit-tested without MCP.
- Works with zero configuration where possible; optional settings come from env / `workspace.env`.
- Actions come from fixed allowlists, never free-form commands. Irreversible actions (e.g. sending email) require user approval.
- Bind to `127.0.0.1`. Register the server in `start.sh` (`start_mcp <name> <port>` and the `TOOL_SERVERS` list).
