"""Audit 02: GCAT's standard catalog stops at S69999; newer objects live in satcat100k.tsv."""
import pandas as pd
import pytest

from orbit import compute, testing
from orbit.core import SourceError, raw_dir, write_parquet
from orbit.sources import gcat

COLS = ["JCAT", "Name", "Type", "LDate", "DDate", "Primary", "Status"]


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("ORBIT_DATA_DIR", str(tmp_path / "d"))
    monkeypatch.setenv("ORBIT_PRIVATE_DIR", str(tmp_path / "p"))
    log = pd.DataFrame([{"Launch_Tag": "2026-001", "Launch_Date": "2026 Dec  9 2327", "Type": "P", "JCAT": "S100002",
                         "Launch_Code": "OS", "Name": "x"}])
    write_parquet(log, raw_dir("gcat_launchlog") / "data.parquet")


def _cat(table, rows):
    write_parquet(pd.DataFrame(rows, columns=COLS), raw_dir(table) / "data.parquet")


def test_union_counts_both_files_once_with_end_dates(env):
    _cat("gcat_satcat", [["S69999", "x", "P", "2019 Mar  1", "-", "Earth", "O"],            # boundary, in orbit
                         ["S00001", "x", "P", "1957 Oct  4", "1958 Jan  4", "Earth", "R"],   # decayed
                         ["S00002", "x", "P", "2010 Jan  1", "2015 ?", "Earth", "R"],        # ended, date unknown: never counted
                         ["S00003", "x", "P", "2010 Jan  1", "-", "Sun", "O"]])              # not Earth
    _cat("gcat_satcat_ext", [["S100000", "x", "P", "2026 Jun  1", "-", "Earth", "O"],       # boundary
                             ["S100001", "x", "P", "2026 Jun  1", "2026 Nov  1", "Earth", "R"],   # acquired an end date
                             ["S100002", "x", "P", "2026 Dec  9", "-", "Earth", "O"],
                             ["S100002", "x", "P", "2026 Dec  9", "-", "Earth", "O"]])       # duplicate row
    o = compute.in_orbit()
    assert o["payloads_in_orbit"][o["years"].index(2019)] == 1
    assert o["payloads_in_orbit"][-1] == 3
    assert (o["now_standard"], o["now_extended"]) == (1, 2)
    assert o["coverage"]["missing"] == 0


def test_missing_extension_refuses_to_count(env):
    _cat("gcat_satcat", [["S69999", "x", "P", "2019 Mar  1", "-", "Earth", "O"]])
    with pytest.raises(FileNotFoundError):
        compute.in_orbit()


def test_coverage_flags_new_ids_in_neither_file(env):
    from orbit import checks
    _cat("gcat_satcat", [["S69999", "x", "P", "2019 Mar  1", "-", "Earth", "O"]])
    _cat("gcat_satcat_ext", [["S100000", "x", "P", "2026 Jun  1", "-", "Earth", "O"]])
    log = pd.DataFrame([{"Launch_Tag": "2026-001", "Launch_Date": "2026 Dec  9", "Type": "P", "JCAT": f"S1{k:05d}",
                         "Launch_Code": "OS", "Name": "x"} for k in range(1, 40)])
    write_parquet(log, raw_dir("gcat_launchlog") / "data.parquet")
    o = compute.in_orbit()
    assert o["coverage"]["missing"] == 39
    assert any("in neither catalog file" in p for p in checks.check_in_orbit(o, {"active": o["payloads_in_orbit"][-1]}))


class _Http:
    def __init__(self, ext):
        self.ext = ext

    def get(self, url, **kw):
        if "satcat100k" in url:
            if isinstance(self.ext, Exception):
                raise self.ext
            return testing.Resp(self.ext)
        return testing.FixtureHttp().get(url)


def test_extension_failure_fails_the_source_never_empty(env):
    with pytest.raises(TimeoutError):
        gcat.run({}, _Http(TimeoutError("planet4589.org timed out")))


def test_extension_schema_drift_and_range(env):
    good = testing.gcat_satcat_ext()
    with pytest.raises(SourceError, match="missing columns"):
        gcat.run({}, _Http(good.replace("DDate", "D_Date")))
    with pytest.raises(SourceError, match="outside its range"):
        gcat.run({}, _Http(good.replace("S100005\t", "S69000\t")))
    with pytest.raises(SourceError, match="rows"):
        gcat.run({}, _Http("\n".join(good.splitlines()[:50])))
    r = gcat.run({}, _Http(good))
    assert r.detail["gcat_satcat_ext"] == 600 and "gcat_satcat_ext" in r.detail["file_updated"]
