"""CelesTrak: the satellite catalog (SATCAT) and GP element sets for active satellites.

CelesTrak's usage policy: download once per update (every 2 hours), prefer CSV, and stop on a non-200
reply rather than retry (a 403 means we asked too often). So no retries here: a failed fetch fails the
source for this run and the site keeps the last good data.

The element sets (GP) change every couple of hours and are fetched every run that is due. The catalog
(SATCAT) is maintained by hand and changes about once or twice a day, so it is checked at most every
`satcat_cadence_hours`, with a conditional request: an unchanged file comes back as 304 with no body, and
is downloaded only when CelesTrak has published a new version (audit 24: seven full SATCAT downloads were
logged on Dec 11). Its version and fetch times are recorded only after a successful download or 304.
"""
from __future__ import annotations

import datetime as dt
import io
import json

import pandas as pd

from orbit.core import SourceError, SourceResult, raw_dir, utcnow, write_parquet

SATCAT = "https://celestrak.org/pub/satcat.csv"
GP = "https://celestrak.org/NORAD/elements/gp.php?GROUP=active&FORMAT=csv"
SATCAT_COLS = {"OBJECT_NAME", "OBJECT_ID", "NORAD_CAT_ID", "OBJECT_TYPE", "OPS_STATUS_CODE", "OWNER", "LAUNCH_DATE", "DECAY_DATE",
               "ORBIT_CENTER", "ORBIT_TYPE"}
GP_COLS = {"OBJECT_NAME", "NORAD_CAT_ID", "EPOCH", "MEAN_MOTION", "ECCENTRICITY", "INCLINATION", "RA_OF_ASC_NODE",
           "ARG_OF_PERICENTER", "MEAN_ANOMALY", "BSTAR", "MEAN_MOTION_DOT", "MEAN_MOTION_DDOT", "ELEMENT_SET_NO",
           "REV_AT_EPOCH", "EPHEMERIS_TYPE", "CLASSIFICATION_TYPE", "OBJECT_ID"}


def _parse(text: str, need: set[str], min_rows: int, what: str) -> pd.DataFrame:
    df = pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False)
    missing = need - set(df.columns)
    if missing:
        raise SourceError(f"{what}: CelesTrak layout changed, missing columns {sorted(missing)}")
    if len(df) < min_rows:
        raise SourceError(f"{what}: only {len(df)} rows (expected at least {min_rows})")
    return df


def _csv(http, url: str, need: set[str], min_rows: int, what: str) -> pd.DataFrame:
    return _parse(http.get(url, retries=0, timeout=120).text, need, min_rows, what)


def satcat_meta_path():
    return raw_dir("celestrak_satcat") / "version.json"


def fetch_satcat(http, cfg: dict) -> dict:
    """Download SATCAT only when due and changed. Returns what happened, for the run report."""
    meta_p, data_p = satcat_meta_path(), raw_dir("celestrak_satcat") / "data.parquet"
    meta = json.loads(meta_p.read_text()) if meta_p.exists() else {}
    now = utcnow()
    if data_p.exists() and meta.get("checked_at"):
        since = (now - dt.datetime.fromisoformat(meta["checked_at"])).total_seconds() / 3600
        if since < float(cfg.get("satcat_cadence_hours", 12)):
            return {"satcat": "not_due", **{k: meta.get(k) for k in ("last_modified", "fetched_at")}}
    headers = {}
    if data_p.exists():
        if meta.get("etag"):
            headers["If-None-Match"] = meta["etag"]
        if meta.get("last_modified"):
            headers["If-Modified-Since"] = meta["last_modified"]
    r = http.get(SATCAT, retries=0, timeout=120, headers=headers, ok_statuses=(200, 304))
    rh = getattr(r, "headers", {}) or {}
    if r.status_code == 304:
        meta["checked_at"] = now.isoformat()
        meta_p.write_text(json.dumps(meta))
        return {"satcat": "unchanged", **{k: meta.get(k) for k in ("last_modified", "fetched_at")}}
    sat = _parse(r.text, SATCAT_COLS, 40_000, "satcat")
    write_parquet(sat, data_p)
    meta = {"etag": rh.get("ETag"), "last_modified": rh.get("Last-Modified"), "fetched_at": now.isoformat(),
            "checked_at": now.isoformat(), "rows": len(sat)}
    meta_p.write_text(json.dumps(meta))
    return {"satcat": "downloaded", "rows": len(sat), "last_modified": meta["last_modified"], "fetched_at": meta["fetched_at"]}


def run(cfg: dict, http) -> SourceResult:
    gp = _csv(http, GP, GP_COLS, 8_000, "gp active")
    sc = fetch_satcat(http, cfg)   # GP first: a SATCAT failure still fails the whole source (nothing written for GP)
    write_parquet(gp, raw_dir("celestrak_gp") / "data.parquet")
    newest = max(gp["EPOCH"])[:10]
    return SourceResult(rows=len(gp) + int(sc.get("rows") or 0), detail={**sc, "gp": len(gp), "newest_epoch": newest},
                        last_data_date=newest)
