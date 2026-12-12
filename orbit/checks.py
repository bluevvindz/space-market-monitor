"""Publish gate: every check here must pass or nothing publishes (the site keeps its last good data).

Each returns a list of problems in plain words; the alert issue quotes them.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import os

from orbit.core import log, public_dir

ISS_MAX_KM = 100          # our SGP4 position vs an independent live fix
MODEL_MAX_KM = 150        # the browser's fast orbit model vs SGP4, 6 hours out
ACTIVE_RANGE = (8_000, 80_000)
ACTIVE_MAX_MOVE = 0.08    # vs the last published count; Starlink adds ~25 per launch, several a week
STARLINK_SHARE = (0.30, 0.90)
EPOCH_MAX_DAYS = 3.0
PAST_YEAR_MAX_REVISION = 3
COSPAR_TOLERANCE = 0.04   # GCAT vs COSPAR numbering, per complete year


def _last(name: str):
    p = public_dir() / name
    try:
        return json.loads(p.read_text()) if p.exists() else None
    except ValueError:
        return None


def accepted() -> set[str]:
    return {x.strip() for x in os.environ.get("ORBIT_ACCEPT_REVISIONS", "").split(",") if x.strip()}


def check_launches(L: dict) -> list[str]:
    out = []
    y0 = L["years"][0]
    if L["total_attempts"] < 6_000:
        out.append(f"launches: only {L['total_attempts']} orbital launch attempts in GCAT (expected 7,000+)")
    prev = _last("launches.json")
    if prev:
        this_year = int(L["through"][:4])
        for i, y in enumerate(prev["years"]):
            if y >= this_year or y - y0 >= len(L["totals"]):
                continue
            a, b = prev["totals"][i], L["totals"][y - y0]
            if abs(a - b) > PAST_YEAR_MAX_REVISION and not ({str(y), "all"} & accepted()):
                out.append(f"launches: {y} total changed from {a} to {b}, more than GCAT's usual revisions "
                           f"(set ORBIT_ACCEPT_REVISIONS={y} for one run if GCAT really revised it)")
    return out


def check_in_orbit(O: dict, S: dict) -> list[str]:
    """GCAT's payloads in orbit now must sit near CelesTrak's working count (working is a subset, but
    dead payloads still in orbit add a few thousand), and past years must not swing."""
    out, now = [], O["payloads_in_orbit"][-1]
    cov = O.get("coverage") or {}
    if cov.get("recent_payloads") and cov["missing"] > max(5, 0.02 * cov["recent_payloads"]):
        out.append(f"in orbit: {cov['missing']} of {cov['recent_payloads']} payloads launched in the last year are in "
                   f"GCAT's launch log but in neither catalog file we read (e.g. {', '.join(cov['missing_sample'][:5])})")
    if not 0.8 * S["active"] <= now <= 1.6 * S["active"]:
        out.append(f"in orbit: GCAT has {now:,} payloads in orbit vs {S['active']:,} working in CelesTrak (outside 0.8-1.6x)")
    prev = _last("launches.json")
    if prev and prev.get("in_orbit"):
        P = prev["in_orbit"]
        for y, a in zip(P["years"], P["payloads_in_orbit"]):
            if y >= int(O["through"][:4]) or y not in O["years"]:
                continue
            b = O["payloads_in_orbit"][O["years"].index(y)]
            if abs(a - b) > max(25, 0.02 * a) and str(y) not in accepted():
                out.append(f"in orbit: end-{y} payloads changed from {a:,} to {b:,}")
    return out


def check_cross(L: dict, S: dict) -> list[str]:
    """GCAT's successful orbital launches per year vs COSPAR launch numbers in CelesTrak's catalog."""
    out, cos = [], S["cospar_launches_by_year"]
    this_year = int(L["through"][:4])
    for y in range(this_year - 5, this_year):
        i = y - L["years"][0]
        ours, theirs = L["successes"][i], cos.get(str(y))
        if theirs is None:
            out.append(f"cross-check: CelesTrak has no COSPAR launches for {y}")
        elif abs(ours - theirs) > max(3, COSPAR_TOLERANCE * theirs):
            out.append(f"cross-check: {y} successful orbital launches: GCAT {ours} vs COSPAR numbering {theirs}")
    return out


def check_sats(S: dict) -> list[str]:
    out = []
    n = S["active"]
    if not ACTIVE_RANGE[0] <= n <= ACTIVE_RANGE[1]:
        out.append(f"satellites: {n:,} active is outside the plausible range {ACTIVE_RANGE}")
    prev = _last("satellites.json")
    if prev and prev.get("active") and abs(n / prev["active"] - 1) > ACTIVE_MAX_MOVE and "active" not in accepted():
        out.append(f"satellites: active count moved from {prev['active']:,} to {n:,} in one run")
    if not STARLINK_SHARE[0] <= S["starlink_share"] <= STARLINK_SHARE[1]:
        out.append(f"satellites: Starlink share {S['starlink_share']:.1%} is implausible")
    pop = S.get("population") or {}
    if pop and pop["independent"] + pop["docked"] != n:
        out.append(f"satellites: population parts {pop['independent']} + {pop['docked']} do not add to {n}")
    if pop.get("docked_unresolved"):
        out.append(f"satellites: {pop['docked_unresolved']} docked payloads name a parent that is not in the catalog "
                   "(CelesTrak's docking field may have changed format)")
    if pop and pop.get("excluded_not_earth_orbit", 0) > 0.05 * n:
        out.append(f"satellites: {pop['excluded_not_earth_orbit']:,} active payloads excluded as not in Earth orbit "
                   "(over 5%): CelesTrak's orbit fields may have changed")
    if abs(S["gp_count"] / n - 1) > 0.15:
        out.append(f"satellites: {S['gp_count']:,} element sets vs {n:,} active in the catalog (over 15% apart)")
    if S["epoch_age_days_median"] > EPOCH_MAX_DAYS:
        out.append(f"satellites: element sets are stale (median age {S['epoch_age_days_median']} days)")
    return out


def check_iss(iss: dict | None) -> list[str]:
    if iss is None:
        return []   # the independent fix is non-critical; its source failing is alerted separately
    if iss.get("error"):
        return [f"iss: {iss['error']}"]
    if iss["fix_age_hours"] > 1:
        return []
    if iss["distance_km"] > ISS_MAX_KM:
        return [f"iss: our orbit math puts the ISS {iss['distance_km']} km from an independent live fix "
                f"(ours {iss['ours']}, theirs {iss['theirs']})"]
    return []


# ---- the browser's fast model (Kepler + J2 secular drift), mirrored from site/src/orbit.js ----
MU, RE, J2 = 398600.4418, 6378.137, 1.08262668e-3


def fast_latlon(e: list, when: dt.datetime) -> tuple[float, float]:
    ep = dt.datetime.fromisoformat(e[2].replace("Z", "")).replace(tzinfo=dt.UTC)
    n = e[3] * 2 * math.pi / 86400
    a = (MU / n / n) ** (1 / 3)
    ecc, inc = e[4], math.radians(e[5])
    p = a * (1 - ecc * ecc)
    f = 1.5 * J2 * (RE / p) ** 2 * n
    ci = math.cos(inc)
    dts = (when - ep).total_seconds()
    M = (math.radians(e[8]) + n * dts) % (2 * math.pi)
    E = M
    for _ in range(8):
        E -= (E - ecc * math.sin(E) - M) / (1 - ecc * math.cos(E))
    nu = 2 * math.atan2(math.sqrt(1 + ecc) * math.sin(E / 2), math.sqrt(1 - ecc) * math.cos(E / 2))
    r = a * (1 - ecc * math.cos(E))
    jd = when.timestamp() / 86400 + 2440587.5
    g = math.radians((280.46061837 + 360.98564736629 * (jd - 2451545)) % 360)
    O = math.radians(e[6]) - f * ci * dts - g
    u = math.radians(e[7]) + f * (2 - 2.5 * (1 - ci * ci)) * dts + nu
    x = r * (math.cos(O) * math.cos(u) - math.sin(O) * math.sin(u) * ci)
    y = r * (math.sin(O) * math.cos(u) + math.cos(O) * math.sin(u) * ci)
    z = r * math.sin(u) * math.sin(inc)
    return math.degrees(math.atan2(z, math.hypot(x, y))), math.degrees(math.atan2(y, x))


def check_model(S: dict, now: dt.datetime) -> list[str]:
    from orbit.compute import great_circle_km, sgp4_latlon
    out = []
    picks = [e for e in S["elements"] if e[1] == 25544][:1]
    picks += [e for e in S["elements"] if e[12] == 0][:3] + [e for e in S["elements"] if e[12] == 3][:2]
    for e in picks:
        for h in (0, 6):
            t = now + dt.timedelta(hours=h)
            d = great_circle_km(*sgp4_latlon(e, t), *fast_latlon(e, t))
            if d > MODEL_MAX_KM:
                out.append(f"orbit model: {e[0]} is {d:.0f} km off SGP4 {h}h from now (limit {MODEL_MAX_KM})")
    return out


def check_upcoming(up: list[dict]) -> list[str]:
    """Bad countdown data is dropped (the site hides the countdown), never a reason to block the rest."""
    import pandas as pd
    now = pd.Timestamp.now(tz="UTC")
    keep = [u for u in up if u.get("net") and now - pd.Timedelta(hours=6) < pd.Timestamp(u["net"]) < now + pd.Timedelta(days=60)
            and -90 <= u["lat"] <= 90 and -180 <= u["lon"] <= 180]
    up[:] = keep
    return []


MCD_MAX_AGE_DAYS = 60
MCD_BLOCK = 0.15   # a gap this big means one of the two counts is broken: hold publishing


def check_mcdowell(m: dict | None, S: dict) -> list[str]:
    """Compare our CelesTrak count with McDowell's independent one. The page only says they agree when
    the gap is small (site/src/lib/values.js); a huge gap blocks publishing."""
    if not m:
        return []
    age = (dt.date.today() - dt.date.fromisoformat(m["as_of"])).days
    m["age_days"] = age
    m["gap_active"] = round(S["active"] / m["active"] - 1, 4)
    m["gap_starlink"] = round(S["starlink"] / m["starlink"] - 1, 4)
    if age > MCD_MAX_AGE_DAYS:
        return []
    if abs(m["gap_starlink"]) > MCD_BLOCK:
        log.warning("mcdowell: Starlink %s vs McDowell %s (%s) more than %.0f%% apart", S["starlink"], m["starlink"], m["as_of"], MCD_BLOCK * 100)
    if abs(m["gap_active"]) > MCD_BLOCK:   # only the headline total can hold publishing
        return [f"mcdowell: CelesTrak {S['active']} working satellites vs McDowell's {m['active']} ({m['as_of']}): "
                f"more than {MCD_BLOCK:.0%} apart"]
    return []


def run(result: dict, offline: bool = False) -> list[str]:
    L, S = result["launches"], result["satellites"]
    now = dt.datetime.now(dt.UTC)
    problems = check_launches(L) + check_sats(S) + check_cross(L, S) + check_iss(result.get("iss"))
    problems += check_in_orbit(result["in_orbit"], S) + check_mcdowell(result.get("mcdowell"), S)
    check_upcoming(result.setdefault("upcoming", []))
    if not offline:
        problems += check_model(S, now)
    return problems
