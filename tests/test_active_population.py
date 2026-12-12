"""Audit 08: the headline counts CelesTrak-listed active payloads in Earth orbit, nothing else."""
import json

from orbit.cli import main


def test_population_excludes_non_earth_and_rocket_bodies(tmp_path, monkeypatch):
    monkeypatch.setenv("ORBIT_DATA_DIR", str(tmp_path / "d"))
    monkeypatch.setenv("ORBIT_PRIVATE_DIR", str(tmp_path / "p"))
    assert main(["run", "--offline", "--force"]) == 0
    S = json.loads((tmp_path / "d" / "public" / "v1" / "satellites.json").read_text())
    pop = S["population"]
    assert pop["docked"] == 1                                   # Progress on the ISS; not the one on a decayed parent
    assert pop["excluded_not_payload"] == 1                     # Fregat R/B
    assert pop["excluded_not_earth_orbit"] == 3                 # Voyager 1, LRO, docked to a decayed parent
    assert S["active"] == pop["independent"] + pop["docked"]
    assert {"VOYAGER 1", "LRO", "FREGAT R/B"} <= set(pop["excluded_sample"])
    assert S["definition"] == "CelesTrak-listed active payloads in Earth orbit"
    # the globe's element list is reported against the population, never forced to match it
    assert pop["globe_records"] == S["gp_count"] and pop["globe_in_population"] <= S["active"]


def test_population_parts_must_add_up():
    from orbit.checks import check_sats
    S = {"active": 100, "population": {"independent": 90, "docked": 5, "excluded_not_earth_orbit": 0}, "starlink_share": 0.6,
         "gp_count": 100, "epoch_age_days_median": 1}
    assert any("do not add" in p for p in check_sats(S))


def test_docked_parent_ids_are_normalised_and_unresolved_ones_block():
    import pandas as pd

    from orbit.checks import check_sats
    from orbit.compute import active_population
    cols = ["OBJECT_NAME", "NORAD_CAT_ID", "OBJECT_TYPE", "OPS_STATUS_CODE", "DECAY_DATE", "ORBIT_CENTER", "ORBIT_TYPE"]
    sat = pd.DataFrame([["ISS", "25544", "PAY", "+", "", "EA", "ORB"],
                        ["PROGRESS", "90001", "PAY", "+", "", "025544", "DOC"],     # zero-padded parent id
                        ["GHOST", "90002", "PAY", "+", "", "99999", "DOC"]], columns=cols)
    act, pop = active_population(sat)
    assert pop["docked"] == 1 and pop["docked_unresolved"] == 1 and len(act) == 2
    S = {"active": 2, "population": pop, "starlink_share": 0.6, "gp_count": 2, "epoch_age_days_median": 1}
    assert any("not in the catalog" in p for p in check_sats(S))
