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
         "gcat_sites": f"{BASE}/tables/sites.tsv", "gcat_satcat": f"{BASE}/cat/satcat.tsv",
         # GCAT's standard catalog stops at S69999; newer objects get IDs from S100000 in a second file
         # (audit 02, Dec 2026: 1,423 payloads in orbit, 606 of them Starlink, were missing without it).
         "gcat_satcat_ext": f"{BASE}/cat/satcat100k.tsv"}
NEED = {"gcat_launchlog": {"Launch_Tag", "Launch_Date", "Type", "Name", "LV_Type", "Flight_ID", "Launch_Site",
                           "Agency", "LVState", "Launch_Code"},
        "gcat_orgs": {"Code", "StateCode", "Class", "ShortName"},
        "gcat_sites": {"Site", "Longitude", "Latitude", "ShortName"},
        "gcat_satcat": {"JCAT", "Type", "LDate", "DDate", "Primary", "Status"},
        "gcat_satcat_ext": {"JCAT", "Type", "LDate", "DDate", "Primary", "Status"}}
MIN_ROWS = {"gcat_launchlog": 25_000, "gcat_orgs": 2_000, "gcat_sites": 300, "gcat_satcat": 50_000, "gcat_satcat_ext": 500}
STANDARD_LAST_ID = 69_999


def parse(text: str) -> pd.DataFrame:
    df = pd.read_csv(io.StringIO(text), sep="\t", dtype=str, comment=None, low_memory=False, on_bad_lines="skip")
    df.columns = [c.lstrip("#").strip() for c in df.columns]
    first = df.columns[0]
    df = df[~df[first].fillna("").str.startswith("#")]   # "# Updated ..." line
    return df.apply(lambda s: s.str.strip())


def run(cfg: dict, http) -> SourceResult:
    detail, rows, updated, file_updated = {}, 0, None, {}
    for table, url in FILES.items():
        # Any file failing (timeout, layout change, too few rows) fails the whole source: a missing
        # extension file is never read as "no new satellites".
        text = http.get(url, timeout=180).text
        if "# Updated" in text[:2000]:
            file_updated[table] = text[:2000].split("# Updated", 1)[1].splitlines()[0].strip()
            if table == "gcat_launchlog" or updated is None:
                updated = file_updated[table]
        df = parse(text)
        missing = NEED[table] - set(df.columns)
        if missing:
            raise SourceError(f"{table}: GCAT layout changed, missing columns {sorted(missing)}")
        if len(df) < MIN_ROWS[table]:
            raise SourceError(f"{table}: only {len(df)} rows (expected at least {MIN_ROWS[table]})")
        if table in ("gcat_satcat", "gcat_satcat_ext"):
            num = pd.to_numeric(df.JCAT.str.extract(r"^S(\d+)$")[0], errors="coerce")
            bad = (num <= STANDARD_LAST_ID) if table == "gcat_satcat_ext" else (num > STANDARD_LAST_ID)
            if bad.any():
                raise SourceError(f"{table}: {int(bad.sum())} IDs outside its range (GCAT may have reshuffled its catalog files)")
        write_parquet(df, raw_dir(table) / "data.parquet")
        detail[table] = len(df)
        rows += len(df)
    detail["gcat_updated"] = updated
    detail["file_updated"] = file_updated
    return SourceResult(rows=rows, detail=detail, last_data_date=updated)
