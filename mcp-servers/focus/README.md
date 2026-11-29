# Focus MCP server

Focus (pomodoro) sessions from the chat: _"Focus for 25 minutes with jazz, I am writing my report"_. It plays music, shows a **live countdown card in the chat**, and when the time is up it pauses the music and shows a desktop notification.

It is an **MCP server that is also an MCP client**: it has no Spotify or notification code of its own and calls the [Spotify](../spotify/) and [Notifications](../notifications/) servers.

```
model ──start_focus──► focus ──┬─► spotify        play_music, now_playing, playback (pause)
                               └─► notifications  notify
```

## Tools

| Tool           | Arguments                                 | What it does                                        |
| -------------- | ----------------------------------------- | --------------------------------------------------- |
| `start_focus`  | `minutes`, `music`, `task` (all optional) | Starts the music and the countdown                  |
| `focus_status` | –                                         | Tells how much time is left                         |
| `stop_focus`   | `session_id` (optional, used by the card) | Stops early and pauses the music, if it was started |

`music` is searched as a playlist. Use `none` for silence. One session runs at a time, from 1 to 180 minutes.

## Run

From the repo root, `./start.sh` starts this server and the two it needs. On its own:

```bash
cd mcp-servers/focus
uv run focus-mcp    # http://127.0.0.1:8772/mcp
```

## Connect it

A fresh install is connected automatically. On an existing install, add it once in **Admin Panel → Settings → Integrations → External Tool Servers → Add Connection**:

| Field     | Value                                      |
| --------- | ------------------------------------------ |
| Type      | click **OpenAPI** so it changes to **MCP** |
| Name / ID | `Focus` / `focus`                          |
| URL       | `http://host.docker.internal:8772/mcp`     |
| Auth      | **None**                                   |

Then turn on **Focus** in the tools menu of a chat.

## Good to know

- Without Spotify or Notifications the session still starts, and the answer says what is missing.
- Music starts by itself only with the Spotify Web API connected and Premium. Otherwise Spotify opens at the search and you press play, and the session does not pause it at the end.
- Starting a session replaces the music that is playing.
- The session survives a restart of the server. If it ended meanwhile, you are told when, and the music is left alone.
- The card checks the server every 10 seconds, so it also notices a session stopped from the chat. Its **Stop** button acts at once, as long as the server ID is `focus`.
- Reopening an old chat shows _Session finished_ for every past session, also for one you stopped early.

## Configuration

Environment variables, `workspace.env` (repo root) or `mcp-servers/focus/.env`. All optional.

| Variable                                     | Default                                   |
| -------------------------------------------- | ----------------------------------------- |
| `FOCUS_MCP_HOST`                             | `127.0.0.1`                               |
| `FOCUS_MCP_PORT`                             | `8772`                                    |
| `FOCUS_DEFAULT_MINUTES`                      | `25`                                      |
| `FOCUS_DEFAULT_MUSIC`                        | `lofi beats`                              |
| `FOCUS_STORE`                                | `~/.local/state/llm-workspace/focus.json` |
| `SPOTIFY_MCP_PORT`, `NOTIFICATIONS_MCP_PORT` | `8765`, `8767`                            |

## Safety

- Only four fixed calls to the other servers are possible, always on this computer.
- It pauses only music that it started, and only when Spotify reports that something is playing.
- The card runs in the sandbox of Open WebUI without network access, and shows text from the model as plain text.
- The task is not logged. The session file is readable only by you and is removed when the session ends.
- Listens on `127.0.0.1` only, with DNS-rebinding protection.

## Tests

```bash
uv run pytest
```

The tests use fakes, so nothing is played or shown.
