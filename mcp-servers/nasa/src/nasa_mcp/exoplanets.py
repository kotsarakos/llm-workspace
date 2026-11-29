"""Planets of other stars (Exoplanet Archive)."""

from __future__ import annotations

import re
from typing import Literal

from nasa_mcp.client import EXOPLANET_URL, NasaError
from nasa_mcp.common import MAX_ITEMS, Source, dicts, join, number

Table = Literal["exoplanets", "cumulative", "koi", "tce"]
_QUERY = re.compile(r"[A-Za-z0-9_ .,<>=!'%()+*/\-]{1,200}")
# table -> (name in the archive, columns, order)
_TABLES = {
    "exoplanets": (
        "pscomppars",
        "pl_name,hostname,disc_year,discoverymethod,pl_orbper,pl_rade,pl_bmasse,pl_eqt,sy_dist",
        "pl_name",
    ),
    "cumulative": (
        "cumulative",
        "kepoi_name,kepler_name,koi_disposition,koi_period,koi_prad,koi_teq,koi_steff",
        "kepoi_name",
    ),
    "tce": ("q1_q17_dr25_tce", "kepid,tce_plnt_num,tce_period,tce_prad,tce_depth", "kepid"),
}
_TABLES["koi"] = _TABLES["cumulative"]


def _planet(row: dict) -> str:
    kelvin = row.get("pl_eqt")
    distance = row.get("sy_dist")
    text = join(
        f"star {row['hostname']}" if row.get("hostname") else None,
        f"found in {row['disc_year']}" if row.get("disc_year") else None,
        f"by {str(row['discoverymethod']).lower()}" if row.get("discoverymethod") else None,
        number(row.get("pl_rade"), "{} times Earth's radius", 2),
        number(row.get("pl_bmasse"), "{} times Earth's mass", 2),
        number(row.get("pl_orbper"), "year of {} days", 1),
        number(kelvin - 273.15, "about {}°C") if isinstance(kelvin, (int, float)) else None,
        number(distance * 3.26156, "{} light years away") if isinstance(distance, (int, float)) else None,
    )
    return f"{row['pl_name']}: {text}"


def _fields(row: dict) -> str:
    return join(*(f"{key} {value}" for key, value in row.items() if value is not None))


class Exoplanets(Source):
    def exoplanets(self, query: str = "", table: str = "exoplanets") -> str:
        if table not in _TABLES:
            raise NasaError(f"Unknown table. Use one of: {', '.join(_TABLES)}.")
        source, columns, order = _TABLES[table]
        query = " ".join(query.split())
        # A read-only public database, but still: one condition, no comments and no other statements.
        if query and (not _QUERY.fullmatch(query) or "--" in query or "/*" in query or query.count("'") % 2):
            raise NasaError("The query must be a condition, e.g. pl_rade < 2 and pl_orbper > 300")
        where = f" where {query}" if query else ""
        try:
            rows = dicts(
                self._api.public(
                    EXOPLANET_URL,
                    {
                        "query": f"select top {MAX_ITEMS + 1} {columns} from {source}{where} order by {order}",
                        "format": "json",
                    },
                )
            )
        except NasaError as exc:
            if query and str(exc).startswith("NASA could not find"):
                raise NasaError(f"NASA did not accept the query. Columns to use: {columns}") from None
            raise
        if not rows:
            return "Nothing in NASA's Exoplanet Archive matches. Text must match exactly, e.g. hostname = 'TRAPPIST-1'."
        more = len(rows) > MAX_ITEMS
        lines = [f"The first {MAX_ITEMS} of more results:" if more else f"{len(rows)} found:"]
        describe = _planet if source == "pscomppars" else _fields
        lines += [f"- {describe(row)}" for row in rows[:MAX_ITEMS]]
        return "\n".join([*lines, "Source: NASA Exoplanet Archive"])
