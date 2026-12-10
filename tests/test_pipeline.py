import datetime as dt
import json

from orbit import checks, compute
from orbit.cli import main


def test_offline_run_passes_gate(tmp_path, monkeypatch):
    monkeypatch.setenv("ORBIT_DATA_DIR", str(tmp_path / "d"))
    monkeypatch.setenv("ORBIT_PRIVATE_DIR", str(tmp_path / "p"))
    assert main(["run", "--offline", "--force"]) == 0
    rep = json.loads((tmp_path / "d" / "run_report.json").read_text())
    assert rep["gate"] == "passed" and rep["published"]
    L = json.loads((tmp_path / "d" / "public" / "v1" / "launches.json").read_text())
    assert L["years"][0] == 1957 and sum(L["totals"]) == L["total_attempts"]


def test_fast_model_tracks_sgp4():
    e = ["ISS (ZARYA)", 25544, (dt.datetime.now(dt.UTC) - dt.timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%S.%f"),
         15.498, 0.0007, 51.63, 152.36, 111.8, 248.4, 0.0001, 0.00001, 0.0]
    for h in (0, 6, 24):
        t = dt.datetime.now(dt.UTC) + dt.timedelta(hours=h)
        assert compute.great_circle_km(*compute.sgp4_latlon(e, t), *checks.fast_latlon(e, t)) < 100


def test_iss_check_flags_a_far_fix():
    assert checks.check_iss({"distance_km": 450.0, "fix_age_hours": 0.1, "ours": [0, 0], "theirs": [4, 0]})
    assert not checks.check_iss({"distance_km": 12.0, "fix_age_hours": 0.1, "ours": [0, 0], "theirs": [0, 0]})


def test_provider_names_merge_cold_war_codes():
    assert compute.provider_name("ILS-K", {}) == "ILS"
    assert compute.provider_name("XYZ", {"XYZ": "USAF SD"}) == "US Air Force"


def test_mcdowell_cross_check():
    import datetime as dt

    from orbit.checks import check_mcdowell
    from orbit.sources.mcdowell import parse
    S = {"active": 17592, "starlink": 11161}
    page = "<tr><td>Data as of</td><td>2026 Nov 26</td></tr><tr><td>Active satellites:</td><td>17316</td></tr>" \
           "<tr><td>Total all active payloads, orbit:</td><td>1</td></tr><tr><td>Active Starlinks, orbit:</td><td>11177</td></tr>"
    m = parse(page)
    assert (m["active"], m["starlink"], m["as_of"]) == (17316, 11177, "2026-11-26")
    today = dt.date.today().isoformat()
    assert check_mcdowell(None, S) == []                                                   # never fetched
    assert check_mcdowell({"as_of": today, "active": 17316, "starlink": 11177}, S) == []    # close: fine
    assert check_mcdowell({"as_of": today, "active": 12000, "starlink": 11177}, S)          # >15% apart: block
    assert check_mcdowell({"as_of": today, "active": 17316, "starlink": 5000}, S) == []     # Starlink gap: warn only
    assert check_mcdowell({"as_of": "2026-01-01", "active": 12000, "starlink": 1}, S) == [] or dt.date.today() < dt.date(2026, 3, 2)  # stale: skip
