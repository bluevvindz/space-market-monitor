"""GCAT (J. McDowell, planet4589.org/space/gcat), CC BY 4.0: the launch log, organizations, sites and
the catalog of every object (used for how many satellites are in orbit at the end of each year).

Every file is the whole catalog, re-sent each time, so each table is replaced, not upserted.
"""
from __future__ import annotations

import io

import pandas as pd

from orbit.core import SourceError, SourceResult, raw_dir, write_parquet

BASE = "https://planet4589.org/space/gcat/tsv"
FILES = {"gcat_launchlog": f"{BASE}/derived/launchlog.tsv", "gcat_orgs": f"{BASE}/tables/orgs.tsv",
         "gcat_sites": f"{BASE}/tables/sites.tsv", "gcat_satcat": f"{BASE}/cat/satcat.tsv"}
NEED = {"gcat_launchlog": {"Launch_Tag", "Launch_Date", "Type", "Name", "LV_Type", "Flight_ID", "Launch_Site",
                           "Agency", "LVState", "Launch_Code"},
        "gcat_orgs": {"Code", "StateCode", "Class", "ShortName"},
        "gcat_sites": {"Site", "Longitude", "Latitude", "ShortName"},
        "gcat_satcat": {"JCAT", "Type", "LDate", "DDate", "Primary", "Status"}}
MIN_ROWS = {"gcat_launchlog": 25_000, "gcat_orgs": 2_000, "gcat_sites": 300, "gcat_satcat": 50_000}


def parse(text: str) -> pd.DataFrame:
    df = pd.read_csv(io.StringIO(text), sep="\t", dtype=str, comment=None, low_memory=False, on_bad_lines="skip")
    df.columns = [c.lstrip("#").strip() for c in df.columns]
    first = df.columns[0]
    df = df[~df[first].fillna("").str.startswith("#")]   # "# Updated ..." line
    return df.apply(lambda s: s.str.strip())


def run(cfg: dict, http) -> SourceResult:
    detail, rows, updated = {}, 0, None
    for table, url in FILES.items():
        text = http.get(url, timeout=180).text
        if "# Updated" in text[:2000]:
            updated = text[:2000].split("# Updated", 1)[1].splitlines()[0].strip()
        df = parse(text)
        missing = NEED[table] - set(df.columns)
        if missing:
            raise SourceError(f"{table}: GCAT layout changed, missing columns {sorted(missing)}")
        if len(df) < MIN_ROWS[table]:
            raise SourceError(f"{table}: only {len(df)} rows (expected at least {MIN_ROWS[table]})")
        write_parquet(df, raw_dir(table) / "data.parquet")
        detail[table] = len(df)
        rows += len(df)
    detail["gcat_updated"] = updated
    return SourceResult(rows=rows, detail=detail, last_data_date=updated)
