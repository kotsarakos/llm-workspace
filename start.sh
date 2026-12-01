#!/usr/bin/env bash
# Start llm-workspace (slim branch): MCP servers on the host + the web UI in Docker.
#   ./start.sh            start (builds the image the first time)
#   ./start.sh --rebuild  rebuild the image from source first
set -euo pipefail
cd "$(dirname "$0")"

# Optional config: workspace.env overrides the defaults below.
if [[ -f workspace.env ]]; then set -a; . ./workspace.env; set +a; fi
# Secrets go only to the server that needs them, not to everything started from here.
nasa_api_key="${NASA_API_KEY:-}"
unset NASA_API_KEY
PORT="${LLM_WORKSPACE_PORT:-3000}"
MODEL="${LLM_MODEL:-qwen3:4b}"
OLLAMA_URL="${OLLAMA_BASE_URL:-http://host.docker.internal:11434}"
export SPOTIFY_MCP_PORT="${SPOTIFY_MCP_PORT:-8765}"
export NOTIFICATIONS_MCP_PORT="${NOTIFICATIONS_MCP_PORT:-8767}"
export PC_SPECS_MCP_PORT="${PC_SPECS_MCP_PORT:-8768}"
export WEATHER_MCP_PORT="${WEATHER_MCP_PORT:-8769}"
export FILE_FINDER_MCP_PORT="${FILE_FINDER_MCP_PORT:-8770}"
export EMAIL_MCP_PORT="${EMAIL_MCP_PORT:-8771}"
export FOCUS_MCP_PORT="${FOCUS_MCP_PORT:-8772}"
export MEDIA_CONTROL_MCP_PORT="${MEDIA_CONTROL_MCP_PORT:-8773}"
export NASA_MCP_PORT="${NASA_MCP_PORT:-8774}"
# Web UI origins allowed to read the Spotify mini player data.
export SPOTIFY_MCP_CORS_ORIGINS="${SPOTIFY_MCP_CORS_ORIGINS:-http://localhost:${PORT},http://127.0.0.1:${PORT}}"
# Own image and data, so the full version on the main branch keeps its own. Same container name and port:
# one version runs at a time, and starting one replaces the other.
IMAGE=llm-workspace-slim
VOLUME=llm-workspace-slim-data
CONTAINER=llm-workspace
RUN_DIR="$PWD/.run"

say() { printf '\033[1;35m▸\033[0m %s\n' "$*"; }
die() { printf '\033[1;31m✗ %s\033[0m\n' "$*" >&2; exit 1; }
need() { command -v "$1" >/dev/null 2>&1 || die "$1 is required. Install: $2"; }

port_open() { (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null; }

# --- 1. prerequisites ------------------------------------------------------
need docker "https://docs.docker.com/get-docker/"
need ollama "https://ollama.com/download"
need uv "curl -LsSf https://astral.sh/uv/install.sh | sh"
docker info >/dev/null 2>&1 || die "Docker is not running. Start Docker Desktop and try again."
ollama list >/dev/null 2>&1 || die "Ollama is not running. Start it (e.g. 'ollama serve') and try again."

# --- 2. model ----------------------------------------------------------------
if [[ "${SKIP_MODEL_PULL:-0}" != 1 ]] && ! ollama list | awk 'NR>1 {print $1}' | grep -qx "$MODEL"; then
  say "Pulling model $MODEL (first run only)..."
  ollama pull "$MODEL"
fi

# Tool-enabled variants of models that lack tool calling (see models/).
for dir in models/*/; do
  name=$(basename "$dir")
  base=$(awk '/^FROM/ {print $2; exit}' "$dir/Modelfile")
  if ollama list | awk 'NR>1 {print $1}' | grep -qx "$base" && ! ollama list | awk 'NR>1 {print $1}' | grep -q "^$name:"; then
    say "Creating $name from $base..."
    ollama create "$name" -f "$dir/Modelfile" >/dev/null
  fi
done

# --- 3. MCP servers ----------------------------------------------------------
mkdir -p "$RUN_DIR"
start_mcp() {  # name port
  local name=$1 port=$2
  if port_open "$port"; then say "MCP server '$name' already running on :$port"; return; fi
  say "Starting MCP server '$name' on :$port..."
  (cd "mcp-servers/$name" && uv sync -q) || die "Could not install MCP server '$name'"
  # Own process group, so ./stop.sh can stop uv and the server together.
  setsid nohup bash -c "cd 'mcp-servers/$name' && exec uv run '$name-mcp'" >"$RUN_DIR/$name.log" 2>&1 </dev/null &
  for _ in $(seq 1 60); do
    if port_open "$port"; then
      # Record the server's process group (used by ./stop.sh).
      local pid; pid=$(ss -ltnp 2>/dev/null | grep ":$port " | grep -o 'pid=[0-9]*' | head -1 | cut -d= -f2)
      [[ -n "$pid" ]] && ps -o pgid= -p "$pid" | tr -d ' ' >"$RUN_DIR/$name.pid"
      return 0
    fi
    sleep 0.5
  done
  die "MCP server '$name' did not start. See .run/$name.log"
}
# All at once: each takes about a second, mostly to load Python.
start_mcp spotify "$SPOTIFY_MCP_PORT" &
start_mcp notifications "$NOTIFICATIONS_MCP_PORT" &
start_mcp pc-specs "$PC_SPECS_MCP_PORT" &
start_mcp weather "$WEATHER_MCP_PORT" &
start_mcp file-finder "$FILE_FINDER_MCP_PORT" &
start_mcp email "$EMAIL_MCP_PORT" &
start_mcp focus "$FOCUS_MCP_PORT" &
start_mcp media-control "$MEDIA_CONTROL_MCP_PORT" &
NASA_API_KEY="$nasa_api_key" start_mcp nasa "$NASA_MCP_PORT" &
failed=0
for job in $(jobs -p); do wait "$job" || failed=1; done
((failed == 0)) || die "An MCP server did not start, see above."

# Tool servers llm-workspace connects to automatically (applied on first start of a fresh install).
TOOL_SERVERS=$(cat <<JSON
[{"type":"mcp","url":"http://host.docker.internal:${SPOTIFY_MCP_PORT}/mcp","path":"","auth_type":"none","key":"",
  "config":{"enable":true},"info":{"id":"spotify","name":"Spotify","description":"Open, control and search Spotify"}},
 {"type":"mcp","url":"http://host.docker.internal:${NOTIFICATIONS_MCP_PORT}/mcp","path":"","auth_type":"none","key":"",
  "config":{"enable":true},"info":{"id":"notifications","name":"Notifications","description":"Desktop notifications and reminders"}},
 {"type":"mcp","url":"http://host.docker.internal:${PC_SPECS_MCP_PORT}/mcp","path":"","auth_type":"none","key":"",
  "config":{"enable":true},"info":{"id":"pc-specs","name":"PC Specs","description":"Read the specs of this computer"}},
 {"type":"mcp","url":"http://host.docker.internal:${WEATHER_MCP_PORT}/mcp","path":"","auth_type":"none","key":"",
  "config":{"enable":true},"info":{"id":"weather","name":"Weather","description":"Current weather and forecast"}},
 {"type":"mcp","url":"http://host.docker.internal:${FILE_FINDER_MCP_PORT}/mcp","path":"","auth_type":"none","key":"",
  "config":{"enable":true},"info":{"id":"file-finder","name":"File Finder","description":"Find where files are saved"}},
 {"type":"mcp","url":"http://host.docker.internal:${EMAIL_MCP_PORT}/mcp","path":"","auth_type":"none","key":"",
  "config":{"enable":true},"info":{"id":"email","name":"Email","description":"Prepare email drafts for you to review and send"}},
 {"type":"mcp","url":"http://host.docker.internal:${FOCUS_MCP_PORT}/mcp","path":"","auth_type":"none","key":"",
  "config":{"enable":true},"info":{"id":"focus","name":"Focus","description":"Focus sessions with music and a countdown"}},
 {"type":"mcp","url":"http://host.docker.internal:${MEDIA_CONTROL_MCP_PORT}/mcp","path":"","auth_type":"none","key":"",
  "config":{"enable":true},"info":{"id":"media-control","name":"Media Control","description":"Volume, playback in any app and screen lock"}},
 {"type":"mcp","url":"http://host.docker.internal:${NASA_MCP_PORT}/mcp","path":"","auth_type":"none","key":"",
  "config":{"enable":true},"info":{"id":"nasa","name":"NASA","description":"Asteroids, space weather, Mars, planets and pictures from NASA"}}]
JSON
)

# --- 4. web UI ---------------------------------------------------------------
if [[ "${1:-}" == "--rebuild" ]] || ! docker image inspect "$IMAGE" >/dev/null 2>&1; then
  say "Building the $IMAGE image (about 10 minutes the first time)..."
  docker build --build-arg USE_SLIM=true -t "$IMAGE" .
fi

say "Starting the web UI..."
# WEBUI_SECRET_KEY_FILE: keep the generated key with the data. Otherwise every start makes a new one, which
# logs everyone out and breaks the interactive cards in older chats.
# The slim image has no vector database. ENABLE_MEMORIES=False: hide memories, which need one.
# BYPASS_EMBEDDING_AND_RETRIEVAL=True: give text files to the model whole instead of indexing them.
docker rm -f "$CONTAINER" >/dev/null 2>&1 || true
docker run -d --name "$CONTAINER" \
  -p "127.0.0.1:${PORT}:8080" \
  -v "$VOLUME":/app/backend/data \
  -e OLLAMA_BASE_URL="$OLLAMA_URL" \
  -e TOOL_SERVER_CONNECTIONS="$TOOL_SERVERS" \
  -e WEBUI_SECRET_KEY_FILE=/app/backend/data/.webui_secret_key \
  -e ENABLE_MEMORIES=False \
  -e BYPASS_EMBEDDING_AND_RETRIEVAL=True \
  -e SPOTIFY_NOW_PLAYING_URL="http://localhost:${SPOTIFY_MCP_PORT}/now-playing" \
  -e ENABLE_TAGS_GENERATION=False \
  -e ENABLE_FOLLOW_UP_GENERATION=False \
  -e DEFAULT_MODEL_PARAMS='{"keep_alive":"30m"}' \
  -e DEFAULT_MODEL_METADATA='{"toolIds":["server:mcp:spotify"]}' \
  --add-host host.docker.internal:host-gateway \
  --restart unless-stopped \
  "$IMAGE" >/dev/null

for _ in $(seq 1 120); do
  if curl -fs "http://127.0.0.1:${PORT}/health" >/dev/null 2>&1; then
    say "Ready: http://localhost:${PORT}"
    exit 0
  fi
  sleep 2
done
die "The web UI did not become healthy. Check: docker logs $CONTAINER"
