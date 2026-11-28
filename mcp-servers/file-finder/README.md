# File finder MCP server

Lets llm-workspace's model answer _"Where is my CV?"_ or _"Which PDF did I save last week?"_. **Read-only: it lists names, sizes and dates. It cannot open, change or delete files, and never reads their contents.**

No account, API key or index needed: every search scans the disk again, so new files are found at once (about 3 seconds for 80,000 files).

## Tool

`find_file(name, kind, days)`

| Argument | Meaning                                                                                                  |
| -------- | -------------------------------------------------------------------------------------------------------- |
| `name`   | Words from the file name, in any order. Case and accents do not matter, and small typos are tolerated    |
| `kind`   | `any`, `document`, `spreadsheet`, `presentation`, `image`, `video`, `audio`, `archive`, `code`, `folder` |
| `days`   | Only files changed in the last N days (`0` = any time)                                                   |

It shows up to 10 results, best match first. Files inside git projects come after personal files.

## Where it looks

- **Windows (through WSL):** your user folder and the other folders on your fixed drives.
- **Linux / WSL:** your home folder.
- **Not searched:** hidden files and folders (such as `.ssh` and `.env`), `AppData`, Windows and program folders, other users, Python and Node libraries, network and removable drives.

Windows paths start with `%USERPROFILE%`, which works when pasted in File Explorer. Paths starting with `~` are in Linux (WSL).

## Run

From the repo root, `./start.sh` starts this server. On its own:

```bash
cd mcp-servers/file-finder
uv run file-finder-mcp    # http://127.0.0.1:8770/mcp
```

## Connect it

A fresh install is connected automatically. On an existing install, add it once in **Admin Panel → Settings → Integrations → External Tool Servers → Add Connection**:

| Field     | Value                                      |
| --------- | ------------------------------------------ |
| Type      | click **OpenAPI** so it changes to **MCP** |
| Name / ID | `File Finder` / `file-finder`              |
| URL       | `http://host.docker.internal:8770/mcp`     |
| Auth      | **None**                                   |

Then turn on **File Finder** in the tools menu of a chat.

## Safety and privacy

- The PowerShell script is fixed and takes no input: matching happens in Python, so no text from the model reaches PowerShell. Tests check that it only lists files.
- The Windows and Linux user names are left out of the paths.
- **With a cloud model, the names and paths found are sent to that model's provider.** Use a local model if your file names are private.
- **Every user of this web UI who can use the tool can search this computer's files.** Limit access in the connection settings if others have accounts.
- Listens on `127.0.0.1` only, with DNS-rebinding protection. Searches are not logged.

## Configuration

| Variable               | Default     |
| ---------------------- | ----------- |
| `FILE_FINDER_MCP_HOST` | `127.0.0.1` |
| `FILE_FINDER_MCP_PORT` | `8770`      |

## Tests

```bash
uv run pytest
```

The tests use temporary folders, so your files are not scanned.
