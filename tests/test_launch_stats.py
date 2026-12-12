"""Audit 20 (Falcon reuse scope), 25 (unmapped launches, year-specific country ranking)."""
import pandas as pd
import pytest

from orbit import compute
from orbit.core import raw_dir, write_parquet


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("ORBIT_DATA_DIR", str(tmp_path / "d"))
    monkeypatch.setenv("ORBIT_PRIVATE_DIR", str(tmp_path / "p"))
    rows = []

    def add(tag, date, lv, fid, site, state, agency="SPX", ascent="-", code="OS", n=1):
        for _k in range(n):
            rows.append({"Launch_Tag": tag, "Launch_Date": date, "Type": "P", "Name": "x", "LV_Type": lv, "Flight_ID": fid,
                         "Launch_Site": site, "Ascent_Site": ascent, "Agency": agency, "LVState": state, "Launch_Code": code,
                         "JCAT": "-"})
    add("2019-001", "2019 Jun 25", "Falcon Heavy", "003/B1057.1", "KSC", "US", n=3)   # new center, reused sides (not in data)
    add("2019-002", "2019 Jul 1", "Falcon 9 v1.2", "B1046.4", "KSC", "US", n=2)
    add("2019-003", "2019 Aug 1", "Falcon 9 v1.2", "B1056.1", "KSC", "US")
    add("2021-001", "2021 Jan 5", "Pegasus XL", "-", "VAFB", "US", agency="OSC", ascent="DROP1")
    add("2021-U01", "2021 Feb 5", "Kuaizhou", "-", "UNKNOWN", "CN", agency="CASIC")
    add("2021-002", "2021 Mar 5", "CZ-2D", "-", "JQ", "CN", agency="CALT")
    write_parquet(pd.DataFrame(rows), raw_dir("gcat_launchlog") / "data.parquet")
    write_parquet(pd.DataFrame({"Code": ["SPX"], "ShortName": ["SpaceX"]}), raw_dir("gcat_orgs") / "data.parquet")
    write_parquet(pd.DataFrame({"Site": ["KSC", "VAFB", "DROP1", "JQ"], "Longitude": ["-80.6", "-120.6", "-125.0", "100.3"],
                                "Latitude": ["28.5", "34.7", "33.0", "41.0"]}), raw_dir("gcat_sites") / "data.parquet")


def test_reuse_counts_unique_falcon9_flights_only(env):
    r = compute.launches()["reuse"]["2019"]
    assert (r["flights"], r["reflown"]) == (2, 1)        # one row per flight (dedupe on Launch_Tag), Heavy left out


def test_unmapped_launches_are_counted_and_air_launch_uses_ascent_site(env):
    L = compute.launches()
    i = 2021 - L["years"][0]
    assert L["totals"][i] == 3 and L["unmapped"][i] == 1
    assert sum(n for *_, n in L["sites"]["2021"]) + L["unmapped"][i] == L["totals"][i]
    assert [-125.0, 33.0, 1] in L["sites"]["2021"]          # Pegasus plotted at its drop point
    assert L["by_country"]["2021"][0] == ["China", 2]


def test_unreviewed_launch_state_never_changes_the_country_count(env, monkeypatch):
    rows = pd.read_parquet(raw_dir("gcat_launchlog") / "data.parquet")
    extra = rows.iloc[:1].assign(Launch_Tag="2026-300", Launch_Date="2026 Nov 1", LV_Type="Newrocket", LVState="XX")
    write_parquet(pd.concat([rows, extra]), raw_dir("gcat_launchlog") / "data.parquet")
    L = compute.launches()
    assert "XX" not in [f["code"] for f in L["first"]]
    assert L["origins_unreviewed"] == [{"code": "XX", "date": "2026-11-01", "rocket": "Newrocket"}]
    n = len(L["first"])
    real = compute.read_csv_config

    def reviewed(name):
        return real(name) + [{"code": "XX", "country": "Newland", "counts": "yes", "note": "", "reviewed": "2026-12-20"}]
    monkeypatch.setattr(compute, "read_csv_config", reviewed)
    L2 = compute.launches()
    assert len(L2["first"]) == n + 1 and L2["origins_reviewed"] == "2026-12-20" and not L2["origins_unreviewed"]


def test_successor_and_joint_codes_do_not_count(env):
    rows = pd.read_parquet(raw_dir("gcat_launchlog") / "data.parquet")
    extra = pd.concat([rows.iloc[:1].assign(Launch_Tag=f"2026-30{k}", Launch_Date="2026 Nov 1", LVState=c)
                       for k, c in enumerate(["RU", "I-ESA", "CYM"])])
    write_parquet(pd.concat([rows, extra]), raw_dir("gcat_launchlog") / "data.parquet")
    L = compute.launches()
    assert not {"RU", "I-ESA", "CYM"} & {f["code"] for f in L["first"]} and not L["origins_unreviewed"]
