# Weather MCP server

Lets llm-workspace's model answer _"What's the weather in Athens?"_ or _"Θα βρέξει αύριο στη Θεσσαλονίκη;"_ with real data. No account or API key needed.

## Tool

`get_weather(city, when)`

| `when`               | What it returns                      |
| -------------------- | ------------------------------------ |
| `now`                | Current weather and today's forecast |
| `today` / `tomorrow` | Forecast for that day                |
| `week`               | Next 7 days                          |

`city` works in English or Greek. Add a country or region when the name is common: `Paris, Texas`. Greek names must be in the nominative (`Αθήνα`, not `Αθήνας`); the model normally does this. The answer always states which place was used.

## Run

From the repo root, `./start.sh` starts this server. On its own:

```bash
cd mcp-servers/weather
uv run weather-mcp    # http://127.0.0.1:8769/mcp
```

## Connect it

A fresh install is connected automatically. On an existing install, add it once in **Admin Panel → Settings → Integrations → External Tool Servers → Add Connection**:

| Field     | Value                                      |
| --------- | ------------------------------------------ |
| Type      | click **OpenAPI** so it changes to **MCP** |
| Name / ID | `Weather` / `weather`                      |
| URL       | `http://host.docker.internal:8769/mcp`     |
| Auth      | **None**                                   |

Then turn on **Weather** in the tools menu of a chat.

## Configuration

Environment variables, `workspace.env` (repo root) or `mcp-servers/weather/.env`. All optional.

| Variable               | Default                              |
| ---------------------- | ------------------------------------ |
| `WEATHER_MCP_HOST`     | `127.0.0.1`                          |
| `WEATHER_MCP_PORT`     | `8769`                               |
| `WEATHER_DEFAULT_CITY` | _(empty: the model asks which city)_ |

## Privacy and safety

- **Needs internet:** the place name and its coordinates are sent to Open-Meteo. Nothing else is, and your location is never detected.
- Requests go to two fixed HTTPS hosts only; the text of `city` cannot change where they go (covered by tests).
- Listens on `127.0.0.1` only, with DNS-rebinding protection. The log does not record the place.
- Answers are cached in memory for 10 minutes.

## Data source

Weather data by [Open-Meteo.com](https://open-meteo.com/), licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The free service is for non-commercial use; see [its terms](https://open-meteo.com/en/terms).

## Tests

```bash
uv run pytest
```

The tests use a fake service, so nothing is sent.
