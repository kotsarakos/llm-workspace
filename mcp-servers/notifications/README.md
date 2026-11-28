# Notifications MCP server

Lets llm-workspace's local model show desktop notifications and set reminders: _"Remind me in 20 minutes to check the food"_.

No account, API key or configuration needed. Uses Windows toasts (from WSL); on Linux it uses `notify-send` (not yet tested on a real Linux desktop).

## Tools

| Tool              | Arguments                                                                  | What it does               |
| ----------------- | -------------------------------------------------------------------------- | -------------------------- |
| `notify`          | `message`                                                                  | Shows a notification now   |
| `set_reminder`    | `message`, and either `in_minutes` or `at` (`HH:MM` or `YYYY-MM-DD HH:MM`) | Shows a notification later |
| `list_reminders`  | –                                                                          | Lists pending reminders    |
| `cancel_reminder` | `reminder_id`                                                              | Cancels one reminder       |

## Run

From the repo root, `./start.sh` starts this server. On its own:

```bash
cd mcp-servers/notifications
uv run notifications-mcp    # http://127.0.0.1:8767/mcp
```

## Connect it

A fresh install is connected automatically. On an existing install, add it once in **Admin Panel → Settings → Integrations → External Tool Servers → Add Connection**:

| Field     | Value                                      |
| --------- | ------------------------------------------ |
| Type      | click **OpenAPI** so it changes to **MCP** |
| Name / ID | `Notifications` / `notifications`          |
| URL       | `http://host.docker.internal:8767/mcp`     |
| Auth      | **None**                                   |

Then turn on **Notifications** in the tools menu of a chat.

## Good to know

- Reminders are saved to `~/.local/state/llm-workspace/reminders.json` and survive restarts. They only fire while the server runs; ones that came due meanwhile are shown as _Missed reminder_ on the next start.
- On Windows the notification appears under the name **Windows PowerShell**.
- A notification that cannot be shown is tried up to 5 times, 30 seconds apart.

## Configuration

Environment variables, `workspace.env` (repo root) or `mcp-servers/notifications/.env`. All optional.

| Variable                 | Default                                       |
| ------------------------ | --------------------------------------------- |
| `NOTIFICATIONS_MCP_HOST` | `127.0.0.1`                                   |
| `NOTIFICATIONS_MCP_PORT` | `8767`                                        |
| `NOTIFICATIONS_STORE`    | `~/.local/state/llm-workspace/reminders.json` |

## Safety

- The PowerShell script is fixed. Text travels base64-encoded and is added as XML text nodes, so it cannot inject commands or markup (injection is covered by tests).
- Listens on `127.0.0.1` only, with DNS-rebinding protection.
- Limits: 100 pending reminders, 300 characters each, up to one year ahead.
- The audit log records tool names and outcomes, not reminder text. The reminders file is readable only by you.

## Tests

```bash
uv run pytest
```

The tests use fakes, so no notification is shown.
