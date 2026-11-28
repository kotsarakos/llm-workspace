<div align="center">

# llm-workspace

### A local-first AI assistant that runs on your computer and can act on it.

Chat with local LLMs, give them tools through the **Model Context Protocol (MCP)**, and control apps like Spotify in plain English or Greek. With local models your chats stay on your machine and there are no API bills. Cloud services are optional: connecting one, such as the Spotify Web API or a hosted model, sends it the data it needs.

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![MCP](https://img.shields.io/badge/MCP-Python%20SDK-8B5CF6)
![Ollama](https://img.shields.io/badge/Ollama-local%20LLMs-000000?logo=ollama&logoColor=white)
![Svelte](https://img.shields.io/badge/Svelte%205-SvelteKit-FF3E00?logo=svelte&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-ready-2496ED?logo=docker&logoColor=white)
![Tests](https://img.shields.io/badge/tests-41%20passing-22C55E)

<img src="docs/assets/signin-demo.gif" alt="Animated sign-in screen of llm-workspace" width="860">

</div>

---

## In 30 seconds

|                    |                                                                                                                                                                     |
| ------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **What it is**     | A self-hosted AI workspace built on [Open WebUI](https://github.com/open-webui/open-webui), extended into a **local AI agent** that can use tools.                  |
| **What it does**   | You type _"Play Billie Jean"_ and a small model running on your CPU picks the right tool, calls a custom **MCP server**, and the song starts on your computer.      |
| **Why it matters** | It covers the full path of a production AI agent: **model selection, tool design, MCP integration, safety guardrails, testing and evaluation**, on modest hardware. |
| **How to try it**  | `git clone` → `./start.sh` → open `localhost:3000`.                                                                                                                 |

---

## Highlights

### 🤖 A local AI agent with MCP tools

A custom **Spotify MCP server** gives the model 7 tools. It is connected automatically on start.

> **You:** _Άλλαξε τραγούδι, βάλε Thriller_
> **Model:** calls `play_music(query="Thriller")` → **Playing Thriller — Michael Jackson on My-PC.**

| Tool                                                 | What you can say                                      |
| ---------------------------------------------------- | ----------------------------------------------------- |
| `play_music`                                         | "Play Bohemian Rhapsody", "Put on something by Queen" |
| `playback`                                           | "Pause", "Skip this song", "Restart this song"        |
| `search_music`                                       | "Find songs by Sakis Rouvas"                          |
| `now_playing`                                        | "What's playing right now?"                           |
| `open_spotify` · `close_spotify` · `restart_spotify` | "Open Spotify", "Close Spotify"                       |

**Built like production software:**

- **Two backends, one interface.** Uses the Spotify Web API (OAuth 2.0 with PKCE, so no client secret anywhere) and falls back to controlling the desktop app from WSL when the API can't help. Works with any account out of the box.
- **Safe by design.** No free-form commands ever reach the shell; user text is percent-encoded into `spotify:` URIs (covered by injection tests). The server binds to localhost only, has DNS-rebinding protection, and keeps an audit log of every tool call.
- **Robust behaviour.** Never toggles play/pause blindly (it checks the player state first), and when no device is active it finds your computer and plays there.
- **41 unit tests** with fakes for Spotify and Windows, so the suite never touches your machine.

### 🧠 Tool calling for models that don't support it

Gemma 3 is rejected by Ollama for tool use (_"does not support tools"_). I wrote a custom chat template ([`models/gemma3-tools`](models/gemma3-tools/Modelfile)) that teaches it to call functions, then iterated on it against a tool-selection test set:

| Version            | Correct tool calls                      |
| ------------------ | --------------------------------------- |
| Stock `gemma3:4b`  | ❌ rejected by Ollama                   |
| First template     | 4 / 7                                   |
| **Final template** | **5 / 7**, every action request correct |

### ⚡ Tuned for CPU inference

Profiling showed replies were slow because every message also triggered hidden background generations (tags, follow-up questions), queued behind the answer on a single CPU worker. Turning them off removes two extra model calls from every message, and models now stay loaded between chats instead of reloading. The fastest tool-capable model, `gemma3-tools`, answers a greeting in **≈ 4 s** on a laptop CPU.

### 🎨 Redesigned, animated interface

A consistent blue, violet and cyan theme built from WebGL and CSS components ([Svelte Bits](https://github.com/DavidHDev/svelte-bits)): an aurora sign-in, an animated app backdrop, glowing composer, click sparks and a rebuilt, more readable settings window. Every effect follows light/dark mode and respects _reduce motion_.

<table>
  <tr>
    <td><img src="docs/assets/signin-dark.png" alt="Sign-in page, dark theme"></td>
    <td><img src="docs/assets/signin-light.png" alt="Sign-in page, light theme"></td>
  </tr>
  <tr>
    <td align="center"><sub>Dark theme</sub></td>
    <td align="center"><sub>Light theme</sub></td>
  </tr>
</table>

<!--
More media (save the files in docs/assets/ and uncomment):
![Asking the assistant to play a song](docs/assets/spotify-demo.gif)
![Chat](docs/assets/chat.png)
![Settings](docs/assets/settings.png)
-->

### 🧹 A leaner codebase

Removed **65 unreachable frontend files** (found with a custom import-graph analysis, each verified before deletion), **15 unused npm packages** and upstream release pipelines that don't apply here.

---

## How it works

```mermaid
flowchart LR
    U([You]) -->|"Play Billie Jean"| W["llm-workspace<br/>web UI · Docker"]
    W <-->|chat + tool schemas| O["Ollama<br/>qwen3 · gemma3-tools"]
    W -->|"MCP · Streamable HTTP"| M["Spotify MCP server<br/>Python · localhost:8765"]
    M -->|"OAuth PKCE"| A[(Spotify Web API)]
    M -->|"PowerShell from WSL"| D[Spotify desktop app]
```

1. You send a message; the web UI passes it to the local model together with the tools the MCP server exposes.
2. The model decides whether a tool is needed and returns a structured call, e.g. `play_music(query="Billie Jean")`.
3. The web UI forwards the call to the MCP server, which uses the Spotify API or the desktop app and returns a short result.
4. The model turns the result into a reply.

---

## Tech stack

| Area                | Technologies                                                                                              |
| ------------------- | --------------------------------------------------------------------------------------------------------- |
| **AI & agents**     | Ollama, Qwen 3, Gemma 3, custom Modelfile templates, Model Context Protocol (Python SDK, Streamable HTTP) |
| **Backend & tools** | Python 3.13, FastAPI, spotipy (Spotify Web API, OAuth 2.0 PKCE), pydantic-settings, uv                    |
| **Frontend**        | SvelteKit, Svelte 5, TypeScript, Tailwind CSS v4, WebGL2                                                  |
| **Quality**         | pytest (41 tests), tool-calling evaluation probes, security checks for injection and secrets              |
| **Infrastructure**  | Docker, Bash automation, WSL2 ↔ Windows integration                                                       |

---

## Quick start

**You need:** [Docker](https://docs.docker.com/get-docker/), [Ollama](https://ollama.com) and [uv](https://docs.astral.sh/uv/) (`curl -LsSf https://astral.sh/uv/install.sh | sh`).

```bash
git clone https://github.com/kotsarakos/llm-workspace.git
cd llm-workspace
./start.sh
```

Open **http://localhost:3000**. The first account you create becomes the administrator. Then pick `qwen3:4b` or `gemma3-tools` and ask _"Open Spotify"_.

`start.sh` checks the prerequisites, pulls the default model on first run, builds the custom models, starts the MCP servers and the web UI, and connects them.

| Command                | What it does                               |
| ---------------------- | ------------------------------------------ |
| `./start.sh`           | Start everything                           |
| `./stop.sh`            | Stop everything (your data is kept)        |
| `./start.sh --rebuild` | Rebuild the web UI from source, then start |

Everything works with defaults. To change the port or model, or to connect the Spotify Web API for search results and direct playback: `cp workspace.env.example workspace.env`, edit it, and see the [Spotify server guide](mcp-servers/spotify/README.md).

---

## Project structure

| Path                                                       | What's inside                                                                                  |
| ---------------------------------------------------------- | ---------------------------------------------------------------------------------------------- |
| [`mcp-servers/`](mcp-servers/)                             | Custom MCP servers, one folder per server                                                      |
| [`mcp-servers/spotify/`](mcp-servers/spotify/)             | Spotify MCP server: tools, Web API client, desktop control, tests                              |
| [`mcp-servers/notifications/`](mcp-servers/notifications/) | Notifications MCP server: desktop notifications and reminders, tests                           |
| [`mcp-servers/pc-specs/`](mcp-servers/pc-specs/)           | PC specs MCP server: reads RAM, processor, disks, battery and more, tests                      |
| [`mcp-servers/weather/`](mcp-servers/weather/)             | Weather MCP server: current weather and 7-day forecast, tests                                  |
| [`mcp-servers/file-finder/`](mcp-servers/file-finder/)     | File finder MCP server: finds where files are saved, tests                                     |
| [`mcp-servers/email/`](mcp-servers/email/)                 | Email MCP server: prepares drafts that you review and send, tests                              |
| [`models/`](models/)                                       | Custom Ollama models (`gemma3-tools`)                                                          |
| [`docker/`](docker/)                                       | Optional Docker Compose setups from Open WebUI (GPU, monitoring); `start.sh` does not use them |
| [`docs/`](docs/)                                           | Security policy, troubleshooting, code of conduct, README media                                |
| `start.sh` · `stop.sh`                                     | One-command start and stop                                                                     |
| `workspace.env.example`                                    | All optional settings                                                                          |
| `src/lib/components/svelte-bits/`                          | Animated UI components and the shared theme                                                    |
| `src/`, `backend/`                                         | The Open WebUI application this project builds on                                              |

---

## Roadmap

- [x] Local agent with a Spotify MCP server
- [x] Desktop notifications and reminders MCP server
- [x] Read-only PC specs MCP server
- [x] Weather MCP server
- [x] Read-only file finder MCP server
- [x] Email MCP server with human review
- [x] Tool calling for Gemma 3
- [x] One-command setup
- [ ] Tool-calling benchmark across models (accuracy and latency)
- [ ] More MCP servers: calendar
- [ ] Agentic RAG over personal documents (multi-agent, LangGraph)
- [ ] CI pipeline with tests and evaluations

---

## License & credits

- **Open WebUI**: this project is built on [Open WebUI](https://github.com/open-webui/open-webui), created by [Timothy Jaeryang Baek](https://github.com/tjbck) and maintained by Open WebUI Inc. and its contributors. It includes code under the Open WebUI License, which requires preserving the Open WebUI branding, and prior contributions under their original licenses. See [LICENSE](./LICENSE), [LICENSE_NOTICE](./LICENSE_NOTICE) and [LICENSE_HISTORY](./LICENSE_HISTORY).
- **Svelte Bits**: animated components by [David Haz](https://github.com/DavidHDev/svelte-bits), used under the MIT + Commons Clause license. See [`src/lib/components/svelte-bits/LICENSE.md`](./src/lib/components/svelte-bits/LICENSE.md).

<div align="center"><sub>Built by <a href="https://kotsaras.dev">Konstantinos Kotsaras</a> · AI engineering, agents and test automation</sub></div>
