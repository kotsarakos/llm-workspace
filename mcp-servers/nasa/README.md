# NASA MCP server

Lets llm-workspace's model answer _"Which asteroids pass near Earth today?"_, _"Show me Earth from space"_ or _"Υπάρχει ηλιακή καταιγίδα;"_ with real NASA data.

Based on [nasa-mcp](https://github.com/AnCode666/nasa-mcp) by Andrés Corbal Debén ([MIT](LICENSE)), with the same 21 tools, rewritten for this project: HTTP transport, a protected API key, short answers, pictures that show in the chat, and working sources where NASA retired the old ones.

## Tools (all read-only)

| Tool                                                                    | What it returns                                               |
| ----------------------------------------------------------------------- | ------------------------------------------------------------- |
| `get_astronomy_picture_of_day`                                          | Picture of the day with its explanation, or random ones       |
| `get_asteroids_feed`                                                    | Asteroids passing near Earth, closest first                   |
| `get_asteroid_lookup`                                                   | Size, danger, orbit and next passes (`99942` is Apophis)      |
| `browse_asteroids`                                                      | NASA's catalogue of near-Earth asteroids                      |
| `get_coronal_mass_ejection`, `get_geomagnetic_storm`, `get_solar_flare` | Eruptions, storms (auroras) and flares                        |
| `get_solar_energetic_particle`, `get_magnetopause_crossing`             | Radiation and magnetosphere events                            |
| `get_radiation_belt_enhancement`, `get_high_speed_stream`               | Radiation belt and solar wind events                          |
| `get_wsa_enlil_simulation`, `get_notifications`                         | Solar wind simulations, overview and weekly reports           |
| `get_earth_imagery`, `get_earth_assets`                                 | Landsat picture of a place, and which days have one           |
| `get_epic_imagery`, `get_epic_imagery_by_date`, `get_epic_dates`        | Photos of the whole Earth                                     |
| `get_exoplanet_data`                                                    | Planets of other stars, with conditions such as `pl_rade < 2` |
| `get_mars_rover_photos`, `get_mars_rover_manifest`                      | Photos and mission facts of the Mars rovers                   |

Changes from the original: `get_hight_speed_stream` is spelled correctly, Perseverance was added, Opportunity and Spirit photos come from NASA's image library (no longer by sol or camera), and three options were dropped: `thumbs` (video thumbnails are always used), `cloud_score` (NASA disabled it; cloud cover is always shown) and `format` (the answer is always readable text).

> [!TIP]
> 21 tools are a lot for a small model. Use a larger one, or turn off the tools you do not need in the chat's tools menu.

## API key

Works without one, using NASA's public `DEMO_KEY` (a few requests per hour). For normal use, get a free key at [api.nasa.gov](https://api.nasa.gov) and put it in `workspace.env` (repo root, git-ignored):

```bash
NASA_API_KEY=your-key
```

## Run

From the repo root, `./start.sh` starts this server. On its own:

```bash
cd mcp-servers/nasa
uv run nasa-mcp    # http://127.0.0.1:8774/mcp
```

## Connect it

A fresh install is connected automatically. On an existing install, add it once in **Admin Panel → Settings → Integrations → External Tool Servers → Add Connection**:

| Field     | Value                                      |
| --------- | ------------------------------------------ |
| Type      | click **OpenAPI** so it changes to **MCP** |
| Name / ID | `NASA` / `nasa`                            |
| URL       | `http://host.docker.internal:8774/mcp`     |
| Auth      | **None**                                   |

Then turn on **NASA** in the tools menu of a chat.

## Configuration

Environment variables, `workspace.env` (repo root) or `mcp-servers/nasa/.env`. All optional.

| Variable        | Default                    |
| --------------- | -------------------------- |
| `NASA_MCP_HOST` | `127.0.0.1`                |
| `NASA_MCP_PORT` | `8774`                     |
| `NASA_API_KEY`  | _(empty: uses `DEMO_KEY`)_ |

## Privacy and safety

- **The key** is sent only to `api.nasa.gov`, in a header, so it is never part of a URL. NASA repeats it inside some answers; it is removed as soon as they arrive, so it never reaches the model, the chat or the log (covered by tests). `start.sh` gives it to this server only.
- **Needs internet:** what a question names (dates, coordinates, asteroid numbers, planet conditions, rovers) is sent to NASA. Nothing else is.
- Requests go to a few fixed HTTPS hosts of NASA and the Exoplanet Archive; the text of an argument cannot change where they go (covered by tests). `get_exoplanet_data` takes one condition for a public, read-only database.
- Picture links of Mars, Earth and the image library are checked or built here, so an answer cannot point to another site.
- Pictures are loaded by your browser from NASA, or for some videos from the site that hosts them.
- The picture of the day comes from the articles of science.nasa.gov, which have every day since 1995. NASA's APOD API is the fallback; when it returns a placeholder instead of a picture, the tool says so instead of showing it.
- Listens on `127.0.0.1` only, with DNS-rebinding protection. Answers are cached in memory for 10 minutes.

## Data source

Data by [NASA Open APIs](https://api.nasa.gov) (APOD, NeoWs, DONKI, EPIC), the [NASA Exoplanet Archive](https://exoplanetarchive.ipac.caltech.edu), [Mars raw images](https://mars.nasa.gov/msl/multimedia/raw-images/), [Earthdata](https://www.earthdata.nasa.gov) and the [NASA Image Library](https://images.nasa.gov). Some pictures of the day are copyrighted; the answer then names the owner. This project is not affiliated with NASA.

## Tests

```bash
uv run pytest
```

The tests use a fake service, so nothing is sent.
