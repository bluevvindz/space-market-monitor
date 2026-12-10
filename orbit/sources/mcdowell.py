"""Jonathan McDowell's independent count of active satellites (planet4589.org/space/stats/active.html).

Hand-curated by the leading independent tracker and updated every week or two. We use it only as a
cross-check on the CelesTrak count shown in the headline: two independent counts that agree are stronger
than either alone. Two numbers and a date are kept, credited on the page.
"""
from __future__ import annotations

import datetime as dt
import html
import re

import pandas as pd

from orbit.core import SourceError, SourceResult, raw_dir, utcnow, write_parquet

URL = "https://www.planet4589.org/space/stats/active.html"


def parse(page: str) -> dict:
    text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", page)))
    m_date = re.search(r"Data as of\s*:?\s*(\d{4} [A-Z][a-z]{2} \d{1,2})", text)
    m_act = re.search(r"Active satellites\s*:\s*([\d,]+)", text)
    m_sl = re.search(r"Active Starlinks, orbit\s*:\s*([\d,]+)", text)
    if not (m_date and m_act and m_sl):
        raise SourceError("McDowell active-satellite page changed layout: could not find date, total or Starlink count")
    return {"as_of": dt.datetime.strptime(m_date.group(1), "%Y %b %d").date().isoformat(),
            "active": int(m_act.group(1).replace(",", "")), "starlink": int(m_sl.group(1).replace(",", "")),
            "fetched_at": utcnow().isoformat()}


def run(cfg: dict, http) -> SourceResult:
    row = parse(http.get(URL, retries=2, timeout=60).text)
    if not (5_000 < row["active"] < 100_000) or not (0 < row["starlink"] < row["active"]):
        raise SourceError(f"implausible McDowell counts: {row}")
    write_parquet(pd.DataFrame([row]), raw_dir("mcdowell_active") / "data.parquet")
    return SourceResult(rows=1, detail=row)
