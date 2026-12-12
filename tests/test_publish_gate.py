"""Audit 03 (Dec 11 2026): a failed or skipped required step must never move what the site shows."""
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from orbit import testing
from orbit.cli import main

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def dirs(tmp_path, monkeypatch):
    monkeypatch.setenv("ORBIT_DATA_DIR", str(tmp_path / "d"))
    monkeypatch.setenv("ORBIT_PRIVATE_DIR", str(tmp_path / "p"))
    return tmp_path / "d"


def _meta(d):
    return json.loads((d / "public" / "v1" / "meta.json").read_text())


def _fail_celestrak(monkeypatch):
    real = testing.FixtureHttp.get

    def get(self, url, **kw):
        if "celestrak.org" in url:
            raise TimeoutError("Connection to celestrak.org timed out. (connect timeout=120)")
        return real(self, url, **kw)
    monkeypatch.setattr(testing.FixtureHttp, "get", get)


def test_critical_timeout_blocks_publishing_and_keeps_last_good(dirs, monkeypatch):
    assert main(["run", "--offline", "--force"]) == 0
    before = _meta(dirs)
    sats_before = (dirs / "public" / "v1" / "satellites.json").read_text()
    _fail_celestrak(monkeypatch)
    assert main(["run", "--offline", "--force"]) == 1
    rep = json.loads((dirs / "run_report.json").read_text())
    assert rep["gate"] == "blocked" and not rep["published"] and rep["status"] == "failed"
    assert any("celestrak (critical) failed" in c for c in rep["checks"])
    assert _meta(dirs) == before                                    # no new update time on unchanged data
    assert (dirs / "public" / "v1" / "satellites.json").read_text() == sats_before
    st = json.loads((dirs / "public" / "v1" / "status.json").read_text())
    assert not (st["gate"] == "passed" and st["published"])


def test_not_due_source_keeps_its_real_fetch_time(dirs):
    assert main(["run", "--offline", "--force"]) == 0
    fetched = _meta(dirs)["sources"]["celestrak"]["fetched_at"]
    assert _meta(dirs)["orbits_fetched_at"] == fetched
    assert main(["run", "--offline"]) == 0                          # nothing due: cached files, same timestamps
    rep = json.loads((dirs / "run_report.json").read_text())
    assert rep["ingest"]["celestrak"]["status"] == "not_due" and rep["gate"] == "passed"
    assert _meta(dirs)["orbits_fetched_at"] == fetched


def test_not_due_critical_source_without_cache_blocks(dirs, tmp_path):
    assert main(["run", "--offline", "--force"]) == 0
    shutil.rmtree(tmp_path / "p" / "raw" / "celestrak_satcat")    # Actions cache expired
    _ = main(["run", "--offline", "--only", "gcat"])                # celestrak not run at all
    rep = json.loads((dirs / "run_report.json").read_text())
    assert rep["gate"] == "blocked" and not rep["published"]


def _git(cwd, *a):
    return subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def _repo(tmp_path):
    d = tmp_path / "data"
    (d / "public" / "v1").mkdir(parents=True)
    (d / "raw" / "t").mkdir(parents=True)
    _git(tmp_path, "init", "-q", "-b", "data", str(d))
    _git(d, "config", "user.email", "t@example.com")
    _git(d, "config", "user.name", "t")
    (d / "public" / "v1" / "meta.json").write_text('{"built_at": "good"}')
    (d / "raw" / "t" / "data.parquet").write_text("good")
    (d / "state.json").write_text('{"sources": {"celestrak": {"last_success_at": "good"}}}')
    (d / "run_log.jsonl").write_text("")
    _git(d, "add", "-A")
    _git(d, "commit", "-qm", "last good")
    return d


def _commit(tmp_path, outcome):
    out = subprocess.run([str(ROOT / "scripts" / "commit_data.sh"), outcome], cwd=tmp_path, check=True,
                         capture_output=True, text=True, env={**os.environ, "DATA": "data"}).stdout
    return out.strip().splitlines()[-1].removeprefix("sha=")


@pytest.mark.parametrize("outcome", ["failed", "skipped-claims"])
def test_failed_run_commits_only_the_log(tmp_path, outcome):
    d = _repo(tmp_path)
    (d / "public" / "v1" / "meta.json").write_text('{"built_at": "bad"}')
    (d / "public" / "v1" / "new.json").write_text("{}")
    (d / "raw" / "t" / "data.parquet").write_text("stale")
    (d / "state.json").write_text('{"sources": {"celestrak": {"last_success_at": "advanced"}}}')
    (d / "run_report.json").write_text(json.dumps({"status": "failed", "gate": "passed"}))
    sha = _commit(tmp_path, "failed" if outcome == "failed" else "not-ok")
    assert sha
    assert _git(d, "show", f"{sha}:public/v1/meta.json") == '{"built_at": "good"}'
    assert _git(d, "show", f"{sha}:raw/t/data.parquet") == "good"
    assert "good" in _git(d, "show", f"{sha}:state.json") and "advanced" not in _git(d, "show", f"{sha}:state.json")
    assert "new.json" not in _git(d, "ls-tree", "-r", "--name-only", sha)
    assert '"failed"' in _git(d, "show", f"{sha}:run_log.jsonl")


def test_ok_run_commits_everything(tmp_path):
    d = _repo(tmp_path)
    (d / "public" / "v1" / "meta.json").write_text('{"built_at": "new"}')
    (d / "run_report.json").write_text(json.dumps({"status": "ok", "gate": "passed"}))
    sha = _commit(tmp_path, "ok")
    assert _git(d, "show", f"{sha}:public/v1/meta.json") == '{"built_at": "new"}'


def test_site_refuses_an_unvalidated_snapshot():
    import importlib.util
    spec = importlib.util.spec_from_file_location("cs", ROOT / "scripts" / "check_snapshot.py")
    cs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cs)
    assert cs.ok({"gate": "passed", "published": True, "status": "ok"})
    assert cs.ok({"gate": "passed", "published": True, "status": "degraded"})
    assert not cs.ok({"gate": "passed", "published": True, "status": "failed"})   # the Dec 11 case
    assert not cs.ok({"gate": "blocked", "published": False, "status": "failed"})
    assert not cs.ok({"gate": "passed", "published": False, "status": "ok"})      # --no-publish run
    assert not cs.ok({})


def test_failed_run_restores_even_when_last_good_lacks_a_path(tmp_path):
    d = _repo(tmp_path)
    _git(d, "rm", "-rq", "raw")
    _git(d, "commit", "-qm", "no raw")
    (d / "public" / "v1" / "meta.json").write_text('{"built_at": "bad"}')
    (d / "raw" / "t").mkdir(parents=True)
    (d / "raw" / "t" / "x").write_text("new")
    (d / "run_report.json").write_text(json.dumps({"status": "ok", "gate": "passed", "published": True, "load": {"t": 5}}))
    sha = _commit(tmp_path, "failed")
    assert _git(d, "show", f"{sha}:public/v1/meta.json") == '{"built_at": "good"}'
    assert "raw/" not in _git(d, "ls-tree", "-r", "--name-only", sha)
    last = json.loads(_git(d, "show", f"{sha}:run_log.jsonl").splitlines()[-1])
    assert last["published"] is False and last["status"] == "failed"     # never a completeness baseline


def test_alert_treats_a_failed_verdict_as_failed(monkeypatch):
    import importlib.util
    spec = importlib.util.spec_from_file_location("al", ROOT / "scripts" / "alert.py")
    al = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(al)
    title, body, _ = al.describe({"status": "failed", "required_step": "claim guards skipped: nothing was published"})
    assert "Not published" in body
