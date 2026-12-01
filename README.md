<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/hero-dark.svg">
  <img src="docs/assets/hero-light.svg" alt="llm-workspace: a local-first AI assistant that can act on your computer" width="100%">
</picture>

<br><br>

[![MCP servers](https://github.com/kotsarakos/llm-workspace/actions/workflows/mcp-servers.yaml/badge.svg)](https://github.com/kotsarakos/llm-workspace/actions/workflows/mcp-servers.yaml)
[![Frontend build](https://github.com/kotsarakos/llm-workspace/actions/workflows/frontend.yaml/badge.svg)](https://github.com/kotsarakos/llm-workspace/actions/workflows/frontend.yaml)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![MCP](https://img.shields.io/badge/Model%20Context%20Protocol-8B5CF6)
![Ollama](https://img.shields.io/badge/Ollama-000000?logo=ollama&logoColor=white)
![Svelte](https://img.shields.io/badge/Svelte-FF3E00?logo=svelte&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)

**[Slim or full](#-slim-or-full)** · **[Tools](#-what-you-can-ask)** · **[How it works](#-how-it-works)** · **[Engineering](#-engineering-highlights)** · **[Privacy](#-privacy)** · **[Quick start](#-quick-start)** · **[Roadmap](#-roadmap)**

</div>

<br>

> [!IMPORTANT]
> **This is the slim version.** The same chat, interface and MCP servers in a **0.9 GB** Docker image instead of 6.5 GB, without the local document and speech models. The full version is on the [main branch](https://github.com/kotsarakos/llm-workspace/tree/main).

Chat with language models on your own machine and let them **do things**: play music, set reminders, find a file, check the weather, prepare an email. You write in plain English or Greek, the model picks a tool, and a small **MCP server** does the work.

Built on [Open WebUI](https://github.com/open-webui/open-webui), extended with custom MCP servers, tool calling for a model that lacks it, and a redesigned interface.

<img src="docs/assets/signin-demo.webp" alt="Animated sign-in screen" width="100%">

## 🪶 Slim or full

|                                             | Slim (this branch)                                    | [Full](https://github.com/kotsarakos/llm-workspace/tree/main) |
| ------------------------------------------- | ----------------------------------------------------- | ------------------------------------------------------------- |
| **Docker image**                            | **0.9 GB**                                            | 6.5 GB                                                        |
| **Memory after a fresh start**              | **about 340 MB**                                      | about 840 MB                                                  |
| Chat with Ollama and hosted models          | ✅                                                    | ✅                                                            |
| All 9 MCP servers and their cards           | ✅                                                    | ✅                                                            |
| The redesigned interface                    | ✅                                                    | ✅                                                            |
| Text, CSV and HTML files in the chat        | ✅ given to the model whole                           | ✅                                                            |
| PDF and Word files                          | Needs an external document extractor                  | ✅                                                            |
| Searching large documents (RAG)             | Needs PostgreSQL with pgvector and an embedding model | ✅                                                            |
| Memories shared between chats               | Off, needs PostgreSQL with pgvector                   | ✅                                                            |
| Speech to text with Whisper                 | Needs an external service, MP3 and WAV only           | ✅ local                                                      |
| DuckDuckGo web search                       | Choose another provider                               | ✅                                                            |
| Tools that install Python packages from Git | ❌                                                    | ✅                                                            |

Image and memory were measured on WSL2 and do not include Ollama and its models.

**Choose slim** to try the project quickly, or when disk space and memory are limited. **Choose full** for documents, memories and local speech.

The smaller size comes from leaving out PyTorch, the embedding and Whisper models, the local vector database (Chroma), pandoc, ffmpeg, the compilers and the source maps.

### Switch between them

```bash
git switch main && ./start.sh    # full
git switch slim && ./start.sh    # slim
```

Each version has its own image and its own data, so accounts, chats and settings are not shared. One runs at a time, on the same address. Switching replaces the running one and keeps the data of both.

## 💬 What you can ask

<table>
  <tr>
    <td width="33%" valign="top">
      <h3>🎵 <a href="mcp-servers/spotify/">Spotify</a></h3>
      <i>"Play Billie Jean"</i><br>
      <i>"Skip this song"</i><br><br>
      Opens the app, searches, plays and controls music.
    </td>
    <td width="33%" valign="top">
      <h3>⏰ <a href="mcp-servers/notifications/">Notifications</a></h3>
      <i>"Remind me in 20 minutes"</i><br>
      <i>"What reminders do I have?"</i><br><br>
      Desktop notifications and reminders that survive a restart.
    </td>
    <td width="33%" valign="top">
      <h3>💻 <a href="mcp-servers/pc-specs/">PC Specs</a></h3>
      <i>"How much RAM do I have?"</i><br>
      <i>"How is my battery?"</i><br><br>
      Live hardware information. Read-only.
    </td>
  </tr>
  <tr>
    <td width="33%" valign="top">
      <h3>🌦️ <a href="mcp-servers/weather/">Weather</a></h3>
      <i>"Will it rain tomorrow in Athens?"</i><br>
      <i>"Τι καιρό κάνει στην Πάτρα;"</i><br><br>
      Current weather and forecast, no account needed.
    </td>
    <td width="33%" valign="top">
      <h3>🔎 <a href="mcp-servers/file-finder/">File Finder</a></h3>
      <i>"Where did I save my CV?"</i><br>
      <i>"Which PDF is from last week?"</i><br><br>
      Finds files by name, type and date. Never opens them.
    </td>
    <td width="33%" valign="top">
      <h3>✉️ <a href="mcp-servers/email/">Email</a></h3>
      <i>"Write to George that I'm late"</i><br><br>
      Prepares a draft inside the chat. Only you can send it.
    </td>
  </tr>
  <tr>
    <td width="33%" valign="top">
      <h3>🎯 <a href="mcp-servers/focus/">Focus</a></h3>
      <i>"Focus for 25 minutes with jazz"</i><br><br>
      Music, a live countdown in the chat and a notification at the end. An MCP server that calls other MCP servers.
    </td>
    <td width="33%" valign="top">
      <h3>🔊 <a href="mcp-servers/media-control/">Media Control</a></h3>
      <i>"Set the volume to 30%"</i><br>
      <i>"Pause the YouTube video"</i><br><br>
      Volume and playback in any Windows app, with a volume limit.
    </td>
    <td width="33%" valign="top">
      <h3>🚀 <a href="mcp-servers/nasa/">NASA</a></h3>
      <i>"Which asteroids pass near Earth today?"</i><br>
      <i>"Show me Earth from space"</i><br><br>
      Asteroids, space weather, Mars rovers, planets of other stars and pictures. Read-only.
    </td>
  </tr>
</table>

### The model writes, you decide

Email drafts appear as an **editable card inside the chat**, built with [MCP Apps](https://modelcontextprotocol.io/specification/draft/extensions/apps). The server has no password and no code that can send.

<div align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/email-card-dark.png">
  <img src="docs/assets/email-card-light.png" alt="Editable email draft card with the buttons Open in Gmail, Open in Outlook.com and Copy text" width="680">
</picture>
</div>

## 🔧 How it works

```mermaid
flowchart LR
    U([You]) -->|plain language| W["llm-workspace<br/>web UI · Docker"]
    W <-->|chat + tool schemas| L["Local models<br/>Ollama"]
    W <-.->|optional| C["Hosted models"]
    W -->|MCP · Streamable HTTP| M["MCP servers<br/>Python · localhost"]
    M -->|Focus calls Spotify<br/>and Notifications| M
    M --> D["Your computer<br/>apps · files · notifications"]
    M -.-> A["Web APIs<br/>Spotify · Open-Meteo · NASA"]

    classDef violet fill:#7c3aed,stroke:#a78bfa,color:#fff
    classDef blue fill:#2563eb,stroke:#60a5fa,color:#fff
    classDef cyan fill:#0891b2,stroke:#22d3ee,color:#fff
    class W violet
    class L,C blue
    class M,D,A cyan
```

1. Your message goes to the model with the description of the available tools.
2. The model answers, or returns a structured call such as `play_music(query="Billie Jean")`.
3. The matching MCP server checks the arguments, does the work and returns a short result.
4. The model turns the result into a reply.

## ✨ Engineering highlights

<table>
  <tr>
    <td width="50%" valign="top">
      <h3>🛡️ Safe by design</h3>
      No free-form commands: fixed scripts, allowlisted actions and injection tests. Servers listen on localhost only, with DNS-rebinding protection.
    </td>
    <td width="50%" valign="top">
      <h3>🙋 Human in the loop</h3>
      What cannot be undone stays with you. Email is drafted, never sent. Recipients are never guessed. Specs and files are read-only.
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>🧠 Tool calling for Gemma 3</h3>
      Ollama rejects tools for stock Gemma 3. A <a href="models/gemma3-tools/Modelfile">custom chat template</a> teaches it to call functions.
    </td>
    <td width="50%" valign="top">
      <h3>🧪 Tested in CI</h3>
      Each server has unit tests with fakes, so they never touch your computer. Formatting, lint and lock files are checked on every change.
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>🎨 A redesigned interface</h3>
      Animated components, rebuilt settings and tool activity you can see. It follows light and dark mode.
    </td>
    <td width="50%" valign="top">
      <h3>📦 Clone and run</h3>
      One script checks the requirements, pulls a model, starts the servers and connects them. Every setting is optional.
    </td>
  </tr>
</table>

<table>
  <tr>
    <td><img src="docs/assets/signin-dark.png" alt="Sign-in page, dark theme"></td>
    <td><img src="docs/assets/signin-light.png" alt="Sign-in page, light theme"></td>
  </tr>
</table>

## 🔒 Privacy

With local models, your chats and tool results stay on your computer. Connecting a cloud service is your choice, and it receives the data it needs:

| You use                | What leaves your computer                                      |
| ---------------------- | -------------------------------------------------------------- |
| Local model            | Nothing from the chat itself                                   |
| Hosted model           | The chat, including tool results such as file names            |
| Spotify Web API        | Searches and playback commands                                 |
| Weather                | The place name and its coordinates                             |
| NASA                   | What the question names (date, place, planet) and your API key |
| Open in Gmail, Outlook | The draft, when you click the button                           |

> [!TIP]
> Use a local model with File Finder, Email and PC Specs when the content is private.

## 🚀 Quick start

**You need** [Docker](https://docs.docker.com/get-docker/), [Ollama](https://ollama.com) and [uv](https://docs.astral.sh/uv/) on Linux, or Windows with WSL2. Spotify desktop control and Media Control need Windows.

```bash
git clone -b slim https://github.com/kotsarakos/llm-workspace.git
cd llm-workspace
./start.sh
```

The first start builds the slim image. Open **http://localhost:3000**. The first account you create becomes the administrator. Choose a model, turn on the tools you want from the chat's tools menu, and ask.

| Command                | What it does                             |
| ---------------------- | ---------------------------------------- |
| `./start.sh`           | Start everything                         |
| `./stop.sh`            | Stop everything (your data is kept)      |
| `./start.sh --rebuild` | Rebuild the web UI from source and start |

To change ports, the model or connect the Spotify Web API: `cp workspace.env.example workspace.env`, edit it, and see each [server's guide](mcp-servers/).

## 🧰 Tech stack

| Area               | Technologies                                                                          |
| ------------------ | ------------------------------------------------------------------------------------- |
| **AI & agents**    | Ollama, Qwen 3, Gemma 3, custom Modelfile templates, Model Context Protocol, MCP Apps |
| **Tools**          | Python, MCP Python SDK, httpx, spotipy (OAuth 2.0 with PKCE), pydantic-settings, uv   |
| **Frontend**       | SvelteKit, Svelte 5, TypeScript, Tailwind CSS, WebGL                                  |
| **Quality**        | pytest, Ruff, Prettier, GitHub Actions                                                |
| **Infrastructure** | Docker (slim image), Bash, WSL2 and Windows integration                               |

## 📁 Project structure

```text
llm-workspace/
├── mcp-servers/        custom MCP servers, one folder each
│   ├── spotify/        notifications/   pc-specs/
│   ├── weather/        file-finder/     email/
│   └── focus/          media-control/   nasa/
├── models/             custom Ollama models (gemma3-tools)
├── src/  backend/      the Open WebUI application this project builds on
├── docker/             optional Docker Compose setups from Open WebUI (full version)
├── docs/               security policy, troubleshooting, images
├── start.sh  stop.sh   one-command start and stop
└── workspace.env.example
```

## 🧭 Roadmap

- [x] Custom MCP servers for music, reminders, specs, weather, files, email, focus, media and NASA data
- [x] Tool calling for Gemma 3
- [x] Interactive tool cards inside the chat
- [x] CI for the MCP servers
- [ ] Tool-calling benchmark across models
- [ ] Block private tools on cloud models
- [ ] Agentic RAG over personal documents

## 📄 License & credits

- **Open WebUI**: this project is built on [Open WebUI](https://github.com/open-webui/open-webui), created by [Timothy Jaeryang Baek](https://github.com/tjbck) and maintained by Open WebUI Inc. and its contributors. It includes code under the Open WebUI License, which requires preserving the Open WebUI branding, and prior contributions under their original licenses. See [LICENSE](./LICENSE), [LICENSE_NOTICE](./LICENSE_NOTICE) and [LICENSE_HISTORY](./LICENSE_HISTORY).
- **Svelte Bits**: animated components by [David Haz](https://github.com/DavidHDev/svelte-bits), used under the MIT + Commons Clause license. See [`LICENSE.md`](./src/lib/components/svelte-bits/LICENSE.md).
- **Open-Meteo**: weather data by [Open-Meteo.com](https://open-meteo.com/), licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- **NASA**: the NASA server is based on [nasa-mcp](https://github.com/AnCode666/nasa-mcp) by Andrés Corbal Debén ([MIT](./mcp-servers/nasa/LICENSE)) and uses [NASA Open APIs](https://api.nasa.gov).

<div align="center">
<br>
<sub>Built by <a href="https://kotsaras.dev">Konstantinos Kotsaras</a></sub>
</div>
