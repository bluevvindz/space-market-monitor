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
