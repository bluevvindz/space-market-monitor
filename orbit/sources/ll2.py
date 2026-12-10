"""Upcoming launches from Launch Library 2 (The Space Devs), for the "next launch" countdown.

Free tier: 15 requests an hour without a key; we make one call per run (every ~3 hours). Credited on
the page as "Upcoming launches: Launch Library 2 by The Space Devs". Non-critical: if it fails or goes
stale, the site hides the countdown and everything else keeps updating.
"""
from __future__ import annotations

import pandas as pd

from orbit.core import SourceError, SourceResult, raw_dir, utcnow, write_parquet

URLS = ["https://ll.thespacedevs.com/2.3.0/launches/upcoming/?limit=10&mode=normal",
        "https://ll.thespacedevs.com/2.2.0/launch/upcoming/?limit=10&mode=normal"]


def _rows(j: dict) -> list[dict]:
    out = []
    for r in j.get("results", []):
        pad = r.get("pad") or {}
        try:
            lat, lon = float(pad.get("latitude")), float(pad.get("longitude"))
        except (TypeError, ValueError):
            continue
        out.append({"name": r.get("name"), "net": r.get("net"),
                    "status": ((r.get("status") or {}).get("abbrev") or ""),
                    "provider": ((r.get("launch_service_provider") or {}).get("name") or ""),
                    "rocket": (((r.get("rocket") or {}).get("configuration") or {}).get("name") or ""),
                    "pad": pad.get("name") or "", "location": ((pad.get("location") or {}).get("name") or ""),
                    "lat": lat, "lon": lon, "fetched_at": utcnow().isoformat()})
    return out


def run(cfg: dict, http) -> SourceResult:
    last = None
    for url in URLS:
        try:
            rows = _rows(http.get(url, retries=1, timeout=60).json())
            if rows:
                write_parquet(pd.DataFrame(rows), raw_dir("ll2_upcoming") / "data.parquet")
                return SourceResult(rows=len(rows), detail={"next": rows[0]["name"], "net": rows[0]["net"]})
            last = SourceError(f"no upcoming launches with pad coordinates from {url}")
        except Exception as e:  # try the older API version before giving up
            last = e
    raise SourceError(f"Launch Library 2: {last}")
