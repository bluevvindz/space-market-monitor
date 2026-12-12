"""CelesTrak: the satellite catalog (SATCAT) and GP element sets for active satellites.

CelesTrak's usage policy: download once per update (every 2 hours), prefer CSV, and stop on a non-200
reply rather than retry (a 403 means we asked too often). So no retries here: a failed fetch fails the
source for this run and the site keeps the last good data.
"""
from __future__ import annotations

import io

import pandas as pd

from orbit.core import SourceError, SourceResult, raw_dir, write_parquet

SATCAT = "https://celestrak.org/pub/satcat.csv"
GP = "https://celestrak.org/NORAD/elements/gp.php?GROUP=active&FORMAT=csv"
SATCAT_COLS = {"OBJECT_NAME", "OBJECT_ID", "NORAD_CAT_ID", "OBJECT_TYPE", "OPS_STATUS_CODE", "OWNER", "LAUNCH_DATE", "DECAY_DATE",
               "ORBIT_CENTER", "ORBIT_TYPE"}
GP_COLS = {"OBJECT_NAME", "NORAD_CAT_ID", "EPOCH", "MEAN_MOTION", "ECCENTRICITY", "INCLINATION", "RA_OF_ASC_NODE",
           "ARG_OF_PERICENTER", "MEAN_ANOMALY", "BSTAR", "MEAN_MOTION_DOT", "MEAN_MOTION_DDOT", "ELEMENT_SET_NO",
           "REV_AT_EPOCH", "EPHEMERIS_TYPE", "CLASSIFICATION_TYPE", "OBJECT_ID"}


def _csv(http, url: str, need: set[str], min_rows: int, what: str) -> pd.DataFrame:
    text = http.get(url, retries=0, timeout=120).text
    df = pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False)
    missing = need - set(df.columns)
    if missing:
        raise SourceError(f"{what}: CelesTrak layout changed, missing columns {sorted(missing)}")
    if len(df) < min_rows:
        raise SourceError(f"{what}: only {len(df)} rows (expected at least {min_rows})")
    return df


def run(cfg: dict, http) -> SourceResult:
    sat = _csv(http, SATCAT, SATCAT_COLS, 40_000, "satcat")
    gp = _csv(http, GP, GP_COLS, 8_000, "gp active")
    write_parquet(sat, raw_dir("celestrak_satcat") / "data.parquet")
    write_parquet(gp, raw_dir("celestrak_gp") / "data.parquet")
    newest = max(gp["EPOCH"])[:10]
    return SourceResult(rows=len(sat) + len(gp), detail={"satcat": len(sat), "gp": len(gp), "newest_epoch": newest},
                        last_data_date=newest)
