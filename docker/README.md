# Docker extras

Optional Docker Compose setups that come from Open WebUI. **llm-workspace does not use them: run [`./start.sh`](../start.sh).** They start the web UI without the MCP servers, and use their own data volumes. The main `Dockerfile` stays at the repo root.

| File in `compose/`               | What it adds                               |
| -------------------------------- | ------------------------------------------ |
| `docker-compose.yaml`            | Base: web UI and Ollama in containers      |
| `docker-compose.gpu.yaml`        | NVIDIA GPU                                 |
| `docker-compose.amdgpu.yaml`     | AMD GPU                                    |
| `docker-compose.api.yaml`        | Opens Ollama's port on this computer       |
| `docker-compose.data.yaml`       | Keeps Ollama's data in a folder            |
| `docker-compose.playwright.yaml` | Playwright for reading web pages           |
| `docker-compose.otel.yaml`       | On its own: web UI with Grafana monitoring |
| `docker-compose-launcher.sh`     | Interactive launcher for the files above   |

Run from the repo root. Stop llm-workspace first (`./stop.sh`), because both use port 3000:

```bash
docker compose -f docker/compose/docker-compose.yaml -f docker/compose/docker-compose.gpu.yaml up -d --build
```

Ports are opened on `127.0.0.1` only. Grafana is on http://localhost:3001.
