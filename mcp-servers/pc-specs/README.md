# PC specs MCP server

Lets llm-workspace's model answer questions about your computer: _"How much RAM do I have?"_, _"How is my battery?"_. **Read-only: it cannot change anything.**

No account, API key or configuration needed. Under WSL it reads the real Windows hardware (Linux inside WSL only sees the share it was given). On native Linux it reads a smaller set from `/proc` and `/sys` (tested with sample files, not on a real Linux laptop).

## Tool

`get_pc_specs(part)`

| `part`    | What it reads                                       |
| --------- | --------------------------------------------------- |
| `memory`  | RAM size, type, speed, maker, free now              |
| `cpu`     | Processor, cores, threads, load, NPU                |
| `gpu`     | Graphics card, driver, dedicated memory             |
| `storage` | Disks, type, health, free space                     |
| `battery` | Charge, state, time left, capacity, cycles, health  |
| `display` | Resolution, refresh rate, size                      |
| `system`  | Model, Windows version, BIOS version, uptime        |
| `all`     | Everything (about 7 seconds; one part takes 1 to 5) |

Battery health needs the original capacity, which Windows often gives to administrators only. In that case the answer says _unknown_ and does not guess.

## Run

From the repo root, `./start.sh` starts this server. On its own:

```bash
cd mcp-servers/pc-specs
uv run pc-specs-mcp    # http://127.0.0.1:8768/mcp
```

## Connect it

A fresh install is connected automatically. On an existing install, add it once in **Admin Panel → Settings → Integrations → External Tool Servers → Add Connection**:

| Field     | Value                                      |
| --------- | ------------------------------------------ |
| Type      | click **OpenAPI** so it changes to **MCP** |
| Name / ID | `PC Specs` / `pc-specs`                    |
| URL       | `http://host.docker.internal:8768/mcp`     |
| Auth      | **None**                                   |

Then turn on **PC Specs** in the tools menu of a chat.

## Safety and privacy

- The queries are fixed and use read commands only (`Get-*`); a test fails if any other kind is added. The model can only pick a `part` from the list, and no text from it reaches PowerShell.
- Serial numbers, product keys, user names, computer name and network addresses are never requested.
- Listens on `127.0.0.1` only, with DNS-rebinding protection. The log records the part that was read, not the values.
- With a cloud model, the answer is sent to that model's provider like any other tool result.

## Configuration

| Variable            | Default     |
| ------------------- | ----------- |
| `PC_SPECS_MCP_HOST` | `127.0.0.1` |
| `PC_SPECS_MCP_PORT` | `8768`      |

## Tests

```bash
uv run pytest
```
