"""Command line entry point: `python -m orbit run [--offline] [--force] [--only a,b]`.

run = ingest due sources -> completeness guard -> compute -> publish gate (orbit/checks.py) -> export.
Exit code is non-zero only when the run failed (gate blocked or a critical source failed). Degraded
runs (stale source, non-critical failure) exit 0 and are flagged in data/run_report.json, which the
workflow turns into a GitHub issue.
"""
from __future__ import annotations

import argparse
import importlib
import json
import logging
import sys
import traceback

from orbit.core import Http, SourceResult, State, data_dir, load_sources_config, log, table_root, utcnow

ORDER = ["gcat", "celestrak", "issnow", "ll2", "mcdowell", "nasa"]
TABLES = {"gcat": ["gcat_launchlog", "gcat_orgs", "gcat_sites", "gcat_satcat", "gcat_satcat_ext"], "celestrak": ["celestrak_satcat", "celestrak_gp"],
          "issnow": ["iss_now"], "ll2": ["ll2_upcoming"], "mcdowell": ["mcdowell_active"], "nasa": ["nasa_textures"]}


def make_http(offline: bool):
    if offline:
        from orbit.testing import FixtureHttp
        return FixtureHttp()
    return Http()


def raw_missing(name: str) -> bool:
    return any(not (table_root(t) / "data.parquet").exists() for t in TABLES[name])


def ingest(only: list[str] | None, force: bool, offline: bool) -> dict:
    cfg, state, http, results = load_sources_config(), State(), make_http(offline), {}
    # Freshness is recorded per source, but these timestamps only reach the public files through a run that
    # passes the gate (export copies them into meta.json). A failed run never advances what the site shows.
    for name in ORDER:
        c = cfg.get(name, {})
        if only and name not in only:
            continue
        if not c.get("enabled"):
            results[name] = {"status": "disabled"}
            continue
        since = state.hours_since_success(name)
        if not force and not raw_missing(name) and since is not None and since < float(c.get("cadence_hours", 0)):
            results[name] = {"status": "not_due", "hours_since_success": round(since, 2)}
            continue
        s = state.source(name)
        s["last_attempt_at"] = utcnow().isoformat()
        try:
            res: SourceResult = importlib.import_module(f"orbit.sources.{name}").run(c, http)
            s.update({"status": "ok", "last_success_at": utcnow().isoformat(), "rows": res.rows,
                      "consecutive_failures": 0, "last_error": None, "detail": res.detail})
            if res.last_data_date:
                s["last_data_date"] = res.last_data_date
            results[name] = {"status": "ok", "rows": res.rows, "detail": res.detail}
            log.info("%s: ok (%s rows) %s", name, res.rows, json.dumps(res.detail, default=str)[:2000])
        except Exception as e:  # one source failing never stops the others
            s.update({"status": "failed", "last_error": f"{type(e).__name__}: {e}"[:1000],
                      "consecutive_failures": int(s.get("consecutive_failures", 0)) + 1})
            results[name] = {"status": "failed", "error": s["last_error"], "critical": bool(c.get("critical"))}
            log.error("%s: FAILED %s\n%s", name, e, traceback.format_exc(limit=3))
        state.save()
    return results


def row_counts() -> dict[str, int]:
    import pyarrow.parquet as pq
    out = {}
    for tables in TABLES.values():
        for t in tables:
            p = table_root(t) / "data.parquet"
            out[t] = pq.ParquetFile(p).metadata.num_rows if p.exists() else 0
    return out


def stale_sources() -> list[dict]:
    cfg, state, out = load_sources_config(), State(), []
    for name, c in cfg.items():
        limit = float(c.get("stale_after_hours") or 0)
        if not c.get("enabled") or limit <= 0:
            continue
        h = state.hours_since_success(name)
        if h is None or h > limit:
            out.append({"source": name, "hours_since_success": None if h is None else round(h, 1),
                        "stale_after_hours": limit, "last_error": state.source(name).get("last_error")})
    return out


def source_times() -> dict:
    """When each source last delivered data, and the publisher's own date, for the page (never the build time)."""
    st = State()
    return {n: {"fetched_at": st.source(n).get("last_success_at"), "data_as_of": st.source(n).get("last_data_date")}
            for n in ORDER if st.source(n).get("last_success_at")}


def cmd_run(args) -> int:
    from orbit import checks, completeness, compute
    from orbit import export as exp

    report: dict = {"run_at": utcnow().isoformat(), "published": False}
    report["ingest"] = ingest(args.only, args.force, args.offline)
    problems: list[str] = []
    # A critical source that failed this run blocks publishing outright (audit 03, Dec 11 2026: a CelesTrak
    # timeout left the gate passing on the previous run's raw files, and the site was rebuilt with a new
    # update time on unchanged data). A source that was simply not due keeps its last good raw files and
    # its real fetch time, which export carries to the page.
    cfg = load_sources_config()
    for name, r in report["ingest"].items():
        if r.get("status") == "failed" and cfg.get(name, {}).get("critical"):
            problems.append(f"source {name} (critical) failed this run: {r.get('error')}")
        elif r.get("status") == "not_due" and cfg.get(name, {}).get("critical") and raw_missing(name):
            problems.append(f"source {name} (critical) was not due but its raw files are missing")
    try:
        report["load"] = row_counts()
        report["completeness"] = completeness.check(report["load"])
        problems += [p["detail"] for p in report["completeness"]]
        if not problems:
            result = compute.build()
            result["sources"] = source_times()
            report["headline"] = {"active": result["satellites"]["active"], "starlink": result["satellites"]["starlink"],
                                  "launches_through": result["launches"]["through"], "iss": result.get("iss")}
            problems += checks.run(result, offline=args.offline)
    except Exception as e:
        problems.append(f"compute: {type(e).__name__}: {e}"[:1000])
        log.error("compute failed\n%s", traceback.format_exc(limit=5))
    report["checks"] = problems
    if problems:
        report["gate"] = "blocked"
        for p in problems:
            log.error("gate: %s", p)
        log.error("publish gate BLOCKED: public data left at last good version")
    else:
        report["gate"] = "passed"
        if not args.no_publish:
            report["export"] = exp.export(result)
            report["published"] = True
    report["stale"] = stale_sources()
    unrev = result["launches"].get("origins_unreviewed") if report.get("published") else None
    if unrev:   # warning, not a blocker: the page keeps the last reviewed list
        report["warnings"] = [f"launch origins: {u['code']} first reached orbit {u['date']} ({u['rocket']}) and is not "
                              "in config/launch_origins.csv; review it before the country count can change" for u in unrev]
    failed = [(n, r) for n, r in report["ingest"].items() if r.get("status") == "failed"]
    critical = [n for n, r in failed if r.get("critical")]
    if report["gate"] == "blocked" or critical:
        report["status"] = "failed"
    elif failed or report["stale"] or report.get("warnings"):
        report["status"] = "degraded"
    else:
        report["status"] = "ok"
    report["failed_sources"] = [n for n, _ in failed]
    exp.write_status(report)
    (data_dir() / "run_report.json").write_text(json.dumps(report, indent=2, default=str))
    log.info("run status: %s (gate %s)", report["status"], report["gate"])
    return 1 if report["status"] == "failed" else 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="orbit")
    p.add_argument("command", choices=["run", "ingest"])
    p.add_argument("--only", type=lambda s: [x.strip() for x in s.split(",") if x.strip()], default=None)
    p.add_argument("--force", action="store_true", help="ignore cadence")
    p.add_argument("--offline", action="store_true", help="serve fixture payloads instead of calling the network")
    p.add_argument("--no-publish", action="store_true")
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s", stream=sys.stdout)
    if args.command == "run":
        return cmd_run(args)
    res = ingest(args.only, args.force, args.offline)
    print(json.dumps(res, indent=2, default=str))
    return 1 if any(r.get("status") == "failed" for r in res.values()) else 0
