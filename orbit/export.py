"""Write the public files the site reads: data/public/v1/*.json. Derived figures plus the compact element sets."""
from __future__ import annotations

import json

from orbit.core import public_dir, utcnow

ATTRIBUTION = ("Launches: GCAT (J. McDowell, planet4589.org/space/gcat), CC BY 4.0. "
               "Satellites and orbits: CelesTrak (celestrak.org). Upcoming launches: Launch Library 2 by The Space Devs. Earth imagery: NASA Earth Observatory / GIBS.")


def _write(name: str, obj) -> None:
    p = public_dir() / name
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, separators=(",", ":"), default=str))
    tmp.replace(p)


def _copy_textures() -> None:
    import shutil

    from orbit.core import table_root
    src = table_root("nasa_textures")
    if not src.exists():
        return
    dst = public_dir() / "tex"
    dst.mkdir(exist_ok=True)
    for f in src.glob("earth-*.jpg"):
        shutil.copyfile(f, dst / f.name)


def satcat_version() -> dict:
    """When the catalog behind the headline count was published and fetched (it updates less often than orbits)."""
    import email.utils

    from orbit.core import table_root
    p = table_root("celestrak_satcat") / "version.json"
    if not p.exists():
        return {}
    v = json.loads(p.read_text())
    as_of = v.get("fetched_at")
    if v.get("last_modified"):
        try:
            as_of = email.utils.parsedate_to_datetime(v["last_modified"]).isoformat()
        except (TypeError, ValueError):
            pass
    return {"as_of": as_of, "fetched_at": v.get("fetched_at"), "checked_at": v.get("checked_at"), "last_modified": v.get("last_modified")}


def export(result: dict) -> dict:
    S = dict(result["satellites"])
    elements = S.pop("elements")
    _write("launches.json", {**result["launches"], "in_orbit": result["in_orbit"]})
    _write("satellites.json", S)
    _write("elements.json", elements)
    _write("upcoming.json", result.get("upcoming") or [])
    _copy_textures()
    _write("meta.json", {"built_at": utcnow().isoformat(), "launches_through": result["launches"]["through"],
                         "orbits_newest_epoch": S["newest_epoch"], "sources": result.get("sources") or {}, "satcat": satcat_version(),
                         "orbits_fetched_at": (result.get("sources") or {}).get("celestrak", {}).get("fetched_at"), "iss_check": result.get("iss"), "mcdowell": result.get("mcdowell"),
                         "attribution": ATTRIBUTION})
    return {"launch_years": len(result["launches"]["years"]), "elements": len(elements)}


def write_status(report: dict) -> None:
    status = {k: report.get(k) for k in ("run_at", "status", "gate", "published", "failed_sources", "stale")}
    status["sources"] = {k: {kk: v.get(kk) for kk in ("status", "rows")} for k, v in (report.get("ingest") or {}).items()}
    (public_dir() / "status.json").write_text(json.dumps(status, indent=2, default=str))
