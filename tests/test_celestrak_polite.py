"""Audit 24: SATCAT is downloaded once per CelesTrak version, never re-downloaded every run."""
import pytest

from orbit import testing
from orbit.core import SourceError
from orbit.sources import celestrak


class Http:
    """CelesTrak double: serves one SATCAT version, honours If-Modified-Since, counts body downloads."""

    def __init__(self):
        self.version, self.bodies, self.gp_calls, self.fail_satcat = "Thu, 11 Dec 2026 22:04:52 GMT", 0, 0, False

    def get(self, url, headers=None, **kw):
        if "gp.php" in url:
            self.gp_calls += 1
            return testing.Resp(testing.gp())
        if self.fail_satcat:
            raise SourceError("giving up on https://celestrak.org/pub/satcat.csv: timed out")
        if (headers or {}).get("If-Modified-Since") == self.version:
            r = testing.Resp("", 304)
        else:
            self.bodies += 1
            r = testing.Resp(testing.satcat())
        r.headers = {"Last-Modified": self.version}
        return r


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("ORBIT_DATA_DIR", str(tmp_path / "d"))
    monkeypatch.setenv("ORBIT_PRIVATE_DIR", str(tmp_path / "p"))


def test_one_body_per_version_across_seven_runs(env):
    h = Http()
    for _ in range(7):
        celestrak.run({"satcat_cadence_hours": 0}, h)       # due every run: conditional request each time
    assert h.bodies == 1 and h.gp_calls == 7                # GP keeps updating independently
    h.version = "Fri, 12 Dec 2026 10:00:00 GMT"             # CelesTrak publishes a new catalog
    r = celestrak.run({"satcat_cadence_hours": 0}, h)
    assert h.bodies == 2 and r.detail["satcat"] == "downloaded"


def test_not_due_makes_no_satcat_request(env):
    h = Http()
    celestrak.run({"satcat_cadence_hours": 12}, h)
    r = celestrak.run({"satcat_cadence_hours": 12}, h)
    assert r.detail["satcat"] == "not_due" and h.bodies == 1


def test_failed_fetch_never_advances_freshness(env):
    import json
    h = Http()
    celestrak.run({"satcat_cadence_hours": 0}, h)
    before = json.loads(celestrak.satcat_meta_path().read_text())
    h.fail_satcat = True
    with pytest.raises(SourceError):
        celestrak.run({"satcat_cadence_hours": 0}, h)
    assert json.loads(celestrak.satcat_meta_path().read_text()) == before
    h.fail_satcat = False                                    # the next run retries, with one conditional request
    r = celestrak.run({"satcat_cadence_hours": 0}, h)
    assert r.detail["satcat"] == "unchanged" and h.bodies == 1
