"""An independent fix on where the ISS is right now (wheretheiss.at), fetched every run.

The publish gate compares it with where our own SGP4 math puts the ISS at the same moment, so a broken
element set or a bug in our orbit code can't reach the globe unnoticed.
"""
from __future__ import annotations

import pandas as pd

from orbit.core import SourceError, SourceResult, raw_dir, write_parquet

URL = "https://api.wheretheiss.at/v1/satellites/25544"


def run(cfg: dict, http) -> SourceResult:
    j = http.get(URL, retries=2, timeout=30).json()
    try:
        row = {"timestamp": int(j["timestamp"]), "latitude": float(j["latitude"]), "longitude": float(j["longitude"]),
               "altitude_km": float(j["altitude"])}
    except (KeyError, TypeError, ValueError) as e:
        raise SourceError(f"unexpected ISS reply: {str(j)[:200]}") from e
    write_parquet(pd.DataFrame([row]), raw_dir("iss_now") / "data.parquet")
    return SourceResult(rows=1, detail=row)
