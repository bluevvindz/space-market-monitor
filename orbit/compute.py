"""Turn the raw catalogs into the figures the site shows. Pure functions of the raw tables."""
from __future__ import annotations

import datetime as dt
import math

import pandas as pd

from orbit.core import read_csv_config, table_root, utcnow

FIRST_YEAR = 1957
GROUPS = ["SpaceX", "Other US", "USSR / Russia", "China", "Europe", "Japan", "India", "Rocket Lab", "Others"]
EUROPE = {"F", "D", "I", "UK", "E", "EU", "I-ESA", "I-ELDO", "F-ESA"}
# Readable names for the launch providers GCAT codes. Several Cold War codes are the same organization.
NICE = {"SPX": "SpaceX", "CALT": "CASC (China)", "SAST": "CASC (China)", "CASC": "CASC (China)", "FKA": "Russia", "GKLS": "Russia", "STARSEM": "Russia", "AE": "Arianespace", "ULA Decatur": "ULA", "CASIC ExPace": "ExPace (China)", "Zhongke TJ YG": "CAS Space (China)",
        "ULAL": "ULA", "RLABN": "Rocket Lab", "ISRO": "ISRO (India)", "XIDO": "Galactic Energy", "ZHSH": "China Rocket Co.",
        "JAXA": "JAXA", "MHI": "Mitsubishi", "RVSN": "Soviet military", "UNKS": "Soviet space forces", "VKS RVSN": "Soviet military",
        "KVR": "Soviet military", "MVS": "Soviet military", "RVSN RF": "Russia", "UNKS RF": "Russia",
        "VVKO": "Russia", "VKS": "Russia", "RAKA": "Russia", "NASA": "NASA",
        "GSFC": "NASA", "JSC": "NASA", "LERC": "NASA", "MSFC": "NASA", "LARC": "NASA", "MSC": "NASA", "KSC": "NASA",
        "USAF": "US Air Force", "SAMSO": "US Air Force", "SSD": "US Air Force", "SD": "US Air Force", "BMD": "US Air Force",
        "SMC": "US Air Force", "AFSC": "US Air Force", "ABMA": "US Army", "NRL": "US Navy", "NOTS": "US Navy",
        "NASDA": "Japan (NASDA)", "ISAS": "Japan (ISAS)", "CGWIC": "China Great Wall", "CNES": "France (CNES)",
        "MDSSC": "McDonnell Douglas", "BOEING": "Boeing", "LMA": "Lockheed Martin", "GDCLS": "General Dynamics",
        "MMCLS": "Martin Marietta", "MMA": "Martin Marietta", "OSC": "Orbital Sciences", "KHRU": "Khrunichev",
        "ILS": "ILS", "ADCOM": "US Air Force", "SAC": "US Air Force", "SEALAUNCH": "Sea Launch", "CECLES": "Europe (ELDO)"}
# Rocket's country for year-by-year comparisons (GCAT LVState). Joint European rockets grouped as Europe.
STATE_NAME = {"US": "United States", "SU": "Russia / USSR", "RU": "Russia / USSR", "CN": "China", "J": "Japan", "IN": "India",
              "F": "Europe", "I-ESA": "Europe", "I-ELDO": "Europe", "F-ESA": "Europe", "I": "Europe", "D": "Europe", "UK": "Europe",
              "NZ": "New Zealand", "IL": "Israel", "IR": "Iran", "KP": "North Korea", "KR": "South Korea", "CYM": "Sea Launch (multinational)"}
ACTIVE_CODES = {"+", "P", "B", "S", "X"}   # CelesTrak: operational, partly, backup, spare, extended mission


def _read(table: str) -> pd.DataFrame:
    return pd.read_parquet(table_root(table) / "data.parquet")


def provider_name(code: str, orgs: dict[str, str]) -> str:
    code = (code or "").split("/")[0].strip()
    name = orgs.get(code, code)
    for cand in [code, *code.replace("-", " ").split(), name, *name.replace("-", " ").split()]:
        if cand.upper() in NICE:
            return NICE[cand.upper()]
        if cand in NICE:
            return NICE[cand]
    return name


def group(state: str, agency: str) -> str:
    a = (agency or "").split("/")[0]
    if a == "SPX":
        return "SpaceX"
    if state == "US":
        return "Other US"
    if state in ("SU", "RU"):
        return "USSR / Russia"
    if state == "CN":
        return "China"
    if state in EUROPE or a in ("AE", "ESA"):
        return "Europe"
    if state == "J":
        return "Japan"
    if state == "IN":
        return "India"
    if a == "RLABN" or state == "NZ":
        return "Rocket Lab"
    return "Others"


def launches() -> dict:
    L = _read("gcat_launchlog")
    L = L[L.Launch_Date.notna() & L.Launch_Code.notna()].copy()
    L["dt"] = pd.to_datetime(L.Launch_Date.str[:11].str.replace(r"\s+", " ", regex=True), format="%Y %b %d", errors="coerce")
    L = L[L.dt.notna()]
    # Orbital and deep-space launches (GCAT O* and D* codes), as in McDowell's own launch stats.
    orb = L[L.Launch_Code.str.match(r"^[OD]")].copy()
    orb["ok"] = orb.Launch_Code.str.match(r"^[OD]S")
    la = orb.drop_duplicates("Launch_Tag").copy()
    la["yr"] = la.dt.dt.year
    la["g"] = [group(s, a) for s, a in zip(la.LVState.fillna(""), la.Agency.fillna(""))]
    last = la.dt.max()
    years = list(range(FIRST_YEAR, int(last.year) + 1))
    pv = la.pivot_table(index="yr", columns="g", values="ok", aggfunc="size", fill_value=0).reindex(years, fill_value=0)
    fails = la[~la.ok].groupby("yr").size().reindex(years, fill_value=0)
    O = _read("gcat_orgs")
    orgs = dict(zip(O.Code, O.ShortName))
    top = {}
    for y in years:
        c: dict[str, int] = {}
        for code, n in la[la.yr == y].Agency.value_counts().items():
            k = provider_name(code, orgs)
            c[k] = c.get(k, 0) + int(n)
        top[str(y)] = [[k, v] for k, v in sorted(c.items(), key=lambda kv: -kv[1])[:5]]
    S = _read("gcat_sites").drop_duplicates("Site")
    S["lon"] = pd.to_numeric(S.Longitude, errors="coerce")
    S["lat"] = pd.to_numeric(S.Latitude, errors="coerce")
    # Map position: where the rocket actually started its climb to orbit. Air launches (Pegasus, LauncherOne)
    # take off from an airfield; GCAT's Ascent_Site is the drop point, used when it has coordinates.
    xy = S.set_index("Site")[["lon", "lat"]].dropna()
    asc = la.Ascent_Site.fillna("-").where(la.Ascent_Site.fillna("-").isin(xy.index), None)
    la["map_site"] = asc.fillna(la.Launch_Site)
    ls = la.groupby(["yr", "map_site"]).size().reset_index(name="n").join(xy, on="map_site")
    unmapped = ls[ls.lon.isna()].groupby("yr").n.sum().reindex(years, fill_value=0)   # e.g. 2021-U01: site uncertain
    ls = ls.dropna(subset=["lon", "lat"])
    sites = {str(int(y)): [[round(r.lon, 1), round(r.lat, 1), int(r.n)] for r in g.itertuples()] for y, g in ls.groupby("yr")}
    # Launches by the rocket's country (jurisdiction), for year-specific comparisons of like with like.
    la["country"] = [STATE_NAME.get(c, "Other") for c in la.LVState.fillna("")]
    by_country = {str(y): [[k, int(v)] for k, v in g.country.value_counts().head(4).items()] for y, g in la.groupby("yr")}
    # Booster reuse is measured on Falcon 9 only. GCAT's Flight_ID records the core stage, which on Falcon Heavy
    # is just the center core; its two side boosters (often reflown) are not in the data (audit 20).
    f9 = la[la.LV_Type.fillna("").str.match(r"^Falcon 9")].copy()
    f9["b"] = pd.to_numeric(f9.Flight_ID.fillna("").str.extract(r"B\d{4}\.(\d+)")[0], errors="coerce")
    reuse = {str(int(y)): {"flights": int(len(g)), "reflown": int((g.b > 1).sum()),
                           "max_booster_flight": int(g.b.max()) if g.b.notna().any() else 0}
             for y, g in f9.groupby("yr") if y >= 2010}
    pl = orb[orb.Type.fillna("").str.startswith("P") & orb.ok].copy()   # payloads that reached orbit
    pl["yr"] = pl.dt.dt.year
    payloads = pl.groupby("yr").size().reindex(years, fill_value=0)
    starlink = pl[pl.Name.fillna("").str.startswith("Starlink")].groupby("yr").size().reindex(years, fill_value=0)
    # Who reached orbit on their own rocket: only launch-vehicle states a person has reviewed in
    # config/launch_origins.csv count (audit 22). GCAT's LVState is the launch agency's state, so a new code
    # never raises the count by itself: it is listed as unreviewed (run report warning) until reviewed.
    origins = {r["code"]: r for r in read_csv_config("launch_origins.csv")}
    own = la[la.ok & ~((la.LVState == "KR") & la.LV_Type.fillna("").str.startswith("Naro"))]   # Naro-1: Russian first stage
    firsts = own.sort_values("dt").drop_duplicates("LVState")
    first = [{"code": r.LVState, "country": origins[r.LVState]["country"], "date": r.dt.strftime("%Y-%m-%d"), "rocket": r.LV_Type}
             for r in firsts.itertuples() if origins.get(r.LVState, {}).get("counts") == "yes"]
    unreviewed = [{"code": r.LVState, "date": r.dt.strftime("%Y-%m-%d"), "rocket": r.LV_Type}
                  for r in firsts.itertuples() if isinstance(r.LVState, str) and r.LVState and r.LVState not in origins]
    reviewed_on = max((r["reviewed"] for r in origins.values()), default=None)
    tot = pv.sum(axis=1)
    cut = last - pd.Timedelta(days=30)
    rec = la[la.dt > cut].sort_values("dt").join(S.set_index("Site")[["lon", "lat"]], on="Launch_Site").dropna(subset=["lon", "lat"])
    recent = [{"date": r.dt.strftime("%Y-%m-%d"), "rocket": r.LV_Type, "provider": provider_name(r.Agency, orgs),
               "ok": bool(r.ok), "lon": round(float(r.lon), 2), "lat": round(float(r.lat), 2)} for r in rec.itertuples()]
    ok_by_year = la[la.ok].groupby("yr").size().reindex(years, fill_value=0)
    return {"through": last.strftime("%Y-%m-%d"), "groups": GROUPS, "years": years,
            "series": {g: [int(pv.loc[y].get(g, 0)) for y in years] for g in GROUPS},
            "totals": [int(tot[y]) for y in years], "successes": [int(ok_by_year[y]) for y in years],
            "fails": [int(fails[y]) for y in years], "top": top, "sites": sites, "reuse": reuse, "reuse_scope": "Falcon 9",
            "unmapped": [int(unmapped[y]) for y in years], "by_country": by_country,
            "payloads": [int(payloads[y]) for y in years], "starlink": [int(starlink[y]) for y in years],
            "first": first, "origins_reviewed": reviewed_on, "origins_unreviewed": unreviewed, "total_attempts": int(tot.sum()), "recent": recent}


def gcat_objects() -> pd.DataFrame:
    """GCAT's standard catalog (S00001-S69999) plus its extended-ID file (S100000 on), one row per JCAT.
    The extension is required: without it every new object since IDs passed S69999 is missing."""
    parts = [_read("gcat_satcat")]
    ext = table_root("gcat_satcat_ext") / "data.parquet"
    if not ext.exists():
        raise FileNotFoundError("GCAT extended catalog (gcat_satcat_ext) missing: refusing to count from the standard file alone")
    parts.append(pd.read_parquet(ext))
    S = pd.concat(parts, ignore_index=True)
    return S[S.JCAT.fillna("") != ""].drop_duplicates("JCAT", keep="last")


def in_orbit() -> dict:
    """Payloads in Earth orbit (working or not) at the end of each year, from GCAT alone, so every year
    is counted the same way. An object counts from its launch date until its decay or end date.
    Population: GCAT's standard + extended-ID catalogs (not every GCAT auxiliary catalog)."""
    S = gcat_objects()
    P = S[S.Type.fillna("").str.startswith("P") & (S.Primary == "Earth")].copy()

    def day(col):
        return pd.to_datetime(P[col].fillna("").str[:11].str.replace(r"\s+", " ", regex=True).str.replace("?", "", regex=False),
                              format="%Y %b %d", errors="coerce")
    ld, dd = day("LDate"), day("DDate")
    gone_undated = P.DDate.fillna("-").ne("-") & dd.isna()   # ended, date unknown: leave out of every year
    L = launches_through()
    years = list(range(FIRST_YEAR, int(L[:4]) + 1))
    out = []
    for y in years:
        t = min(pd.Timestamp(f"{y}-12-31"), pd.Timestamp(L))
        out.append(int(((ld <= t) & (dd.isna() | (dd > t)) & ~gone_undated).sum()))
    ext = P.JCAT.str.extract(r"^S(\d+)$")[0].astype(float) >= 100_000
    now = min(pd.Timestamp(L), pd.Timestamp(f"{years[-1]}-12-31"))
    alive = (ld <= now) & (dd.isna() | (dd > now)) & ~gone_undated
    return {"years": years, "payloads_in_orbit": out, "through": L, "definition": "GCAT standard + extended-ID catalogs",
            "now_standard": int((alive & ~ext).sum()), "now_extended": int((alive & ext).sum()),
            "now_extended_starlink": int((alive & ext & P.Name.fillna("").str.startswith("Starlink")).sum()), "coverage": coverage(S)}


def coverage(S: pd.DataFrame, days: int = 365) -> dict:
    """Payloads GCAT's launch log says reached orbit in the last year, and how many the catalogs we read hold."""
    L = _read("gcat_launchlog")
    d = pd.to_datetime(L.Launch_Date.fillna("").str[:11].str.replace(r"\s+", " ", regex=True), format="%Y %b %d", errors="coerce")
    recent = L[(d > d.max() - pd.Timedelta(days=days)) & L.Type.fillna("").str.startswith("P")
               & L.Launch_Code.fillna("").str.match(r"^[OD]S") & L.JCAT.fillna("").str.match(r"^S\d+$")]
    ids = set(S.JCAT)
    missing = sorted(set(recent.JCAT) - ids)
    return {"recent_payloads": int(recent.JCAT.nunique()), "missing": len(missing), "missing_sample": missing[:10]}


def launches_through() -> str:
    L = _read("gcat_launchlog")
    d = pd.to_datetime(L.Launch_Date.fillna("").str[:11].str.replace(r"\s+", " ", regex=True), format="%Y %b %d", errors="coerce")
    return d.max().strftime("%Y-%m-%d")


def kind_of(name: str, mean_motion: float) -> int:
    """0 Starlink, 1 OneWeb, 2 other low orbit, 3 medium orbit (navigation etc.), 4 geostationary-ish,
    5 Amazon Leo (Kuiper), 6 Qianfan, 7 Guowang (CelesTrak names them HULIANWANG)."""
    if name.startswith("STARLINK"):
        return 0
    if name.startswith("ONEWEB"):
        return 1
    if name.startswith("KUIPER") or name.startswith("AMAZON LEO"):
        return 5
    if name.startswith("QIANFAN"):
        return 6
    if name.startswith("HULIANWANG") or name.startswith("GUOWANG"):
        return 7
    if mean_motion < 1.1:
        return 4
    if mean_motion < 6.5:   # medium Earth orbit, about 2,000 to 35,000 km: navigation, O3b, LAGEOS
        return 3
    return 2


def active_population(sat: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """The headline population: payloads CelesTrak lists as active (status +, P, B, S or X), not decayed, in
    Earth orbit. Payloads docked to another object count only when that parent orbits Earth (ISS modules
    and visiting craft). Probes around the Moon, Mars or the Sun, and rocket bodies that carry an active
    status (e.g. Fregat, Minotaur IV stages) are left out (audit 08, Dec 2026)."""
    live = sat[sat.OPS_STATUS_CODE.isin(ACTIVE_CODES) & (sat.DECAY_DATE.fillna("") == "")]
    pay = live.OBJECT_TYPE.fillna("") == "PAY"
    center, otype = live.ORBIT_CENTER.fillna(""), live.ORBIT_TYPE.fillna("")
    free = pay & (center == "EA") & (otype == "ORB")
    def norm(x) -> str:
        x = str(x).strip()
        return str(int(x)) if x.isdigit() else x
    ids = sat.NORAD_CAT_ID.map(norm)
    known = set(ids)
    earth_parent = {k for k, c, d in zip(ids, sat.ORBIT_CENTER.fillna(""), sat.DECAY_DATE.fillna("")) if c == "EA" and d == ""}
    parent = center.map(norm)
    is_doc = pay & (otype == "DOC")
    docked = is_doc & parent.isin(earth_parent)
    unresolved = is_doc & ~parent.isin(known)
    keep = free | docked
    pop = {"listed_active": int(len(live)), "independent": int(free.sum()), "docked": int(docked.sum()), "docked_unresolved": int(unresolved.sum()),
           "excluded_not_payload": int((~pay).sum()),
           "excluded_not_earth_orbit": int((pay & ~keep).sum()),
           "excluded_sample": live[~keep].OBJECT_NAME.head(12).tolist()}
    return live[keep], pop


def satellites() -> dict:
    sat = _read("celestrak_satcat")
    gp = _read("celestrak_gp")
    active, pop = active_population(sat)
    n_active = int(len(active))
    n_starlink = int(active.OBJECT_NAME.str.startswith("STARLINK").sum())
    n_oneweb = int(active.OBJECT_NAME.str.startswith("ONEWEB").sum())
    owners = active.OWNER.value_counts().head(12)
    ly = dict(zip(sat.NORAD_CAT_ID.astype(str), sat.LAUNCH_DATE.str[:4]))
    recs, epochs = [], []
    for r in gp.itertuples():
        mm = float(r.MEAN_MOTION)
        y = ly.get(str(r.NORAD_CAT_ID), "")
        recs.append([r.OBJECT_NAME.strip(), int(r.NORAD_CAT_ID), r.EPOCH[:23], round(mm, 8), round(float(r.ECCENTRICITY), 7),
                     round(float(r.INCLINATION), 4), round(float(r.RA_OF_ASC_NODE), 4), round(float(r.ARG_OF_PERICENTER), 4),
                     round(float(r.MEAN_ANOMALY), 4), float(r.BSTAR), float(r.MEAN_MOTION_DOT), float(r.MEAN_MOTION_DDOT),
                     kind_of(r.OBJECT_NAME.strip(), mm), int(y) if y.isdigit() else None])
        epochs.append(r.EPOCH)
    ep = pd.to_datetime(pd.Series(epochs), utc=True, errors="coerce")
    age_days = (pd.Timestamp(utcnow()) - ep).dt.total_seconds() / 86400
    # COSPAR ids number each year's successful orbital launches (1998-067 = 67th of 1998): an independent count
    ids = sat.OBJECT_ID.str.extract(r"^(\d{4})-(\d{3})")
    ids = ids.dropna().astype(int)
    cospar = ids.groupby(0)[1].max().to_dict()
    on_globe = {int(e[1]) for e in recs}
    pop["globe_records"] = len(recs)
    pop["globe_in_population"] = len(on_globe & set(active.NORAD_CAT_ID.astype(int)))
    pop["globe_not_in_population"] = sorted(on_globe - set(active.NORAD_CAT_ID.astype(int)))[:20]
    return {"active": n_active, "population": pop, "definition": "CelesTrak-listed active payloads in Earth orbit",
            "starlink": n_starlink, "oneweb": n_oneweb, "starlink_share": round(n_starlink / n_active, 4),
            "owners": [[k, int(v)] for k, v in owners.items()], "gp_count": int(len(gp)),
            "epoch_age_days_median": round(float(age_days.median()), 2), "newest_epoch": str(ep.max()),
            "elements": recs, "cospar_launches_by_year": {str(k): int(v) for k, v in cospar.items()}}


def iss_check(elements: list) -> dict | None:
    """Distance between our SGP4 ISS position and an independent live fix at the same moment."""
    p = table_root("iss_now") / "data.parquet"
    if not p.exists():
        return None
    fix = pd.read_parquet(p).iloc[0]
    iss = next((e for e in elements if e[1] == 25544), None)
    if iss is None:
        return {"error": "ISS (25544) missing from the active element sets"}
    when = dt.datetime.fromtimestamp(int(fix.timestamp), dt.UTC)
    lat, lon = sgp4_latlon(iss, when)
    d = great_circle_km(lat, lon, float(fix.latitude), float(fix.longitude))
    return {"at": when.isoformat(), "ours": [round(lat, 2), round(lon, 2)],
            "theirs": [round(float(fix.latitude), 2), round(float(fix.longitude), 2)], "distance_km": round(d, 1),
            "fix_age_hours": round((utcnow() - when).total_seconds() / 3600, 2)}


def satrec(e: list):
    """SGP4 state from one compact element record (CelesTrak OMM fields), via sgp4's own OMM loader."""
    from sgp4 import omm
    from sgp4.api import Satrec

    fields = {"OBJECT_NAME": e[0], "NORAD_CAT_ID": str(e[1]), "EPOCH": e[2] if "." in e[2] else e[2] + ".0", "MEAN_MOTION": str(e[3]),
              "ECCENTRICITY": str(e[4]), "INCLINATION": str(e[5]), "RA_OF_ASC_NODE": str(e[6]),
              "ARG_OF_PERICENTER": str(e[7]), "MEAN_ANOMALY": str(e[8]), "BSTAR": str(e[9]),
              "MEAN_MOTION_DOT": str(e[10]), "MEAN_MOTION_DDOT": str(e[11]), "EPHEMERIS_TYPE": "0",
              "CLASSIFICATION_TYPE": "U", "ELEMENT_SET_NO": "999", "REV_AT_EPOCH": "0", "OBJECT_ID": ""}
    s = Satrec()
    omm.initialize(s, fields)
    return s


def sgp4_latlon(e: list, when: dt.datetime) -> tuple[float, float]:
    from sgp4.api import jday

    s = satrec(e)
    jd, fr = jday(when.year, when.month, when.day, when.hour, when.minute, when.second + when.microsecond / 1e6)
    err, r, _ = s.sgp4(jd, fr)
    if err:
        raise ValueError(f"sgp4 error {err}")
    t = (jd - 2451545.0) + fr
    gmst = math.radians((280.46061837 + 360.98564736629 * t) % 360)
    x, y, z = r
    lon = (math.degrees(math.atan2(y, x) - gmst) + 540) % 360 - 180
    lat = math.degrees(math.atan2(z, math.hypot(x, y)))
    return lat, lon


def great_circle_km(a1, o1, a2, o2) -> float:
    p1, p2, dl = math.radians(a1), math.radians(a2), math.radians(o2 - o1)
    c = math.sin(p1) * math.sin(p2) + math.cos(p1) * math.cos(p2) * math.cos(dl)
    return 6371.0 * math.acos(max(-1.0, min(1.0, c)))


def upcoming() -> list[dict]:
    p = table_root("ll2_upcoming") / "data.parquet"
    if not p.exists():
        return []
    df = pd.read_parquet(p)
    return [{k: (None if pd.isna(v) else v) for k, v in r.items()} for r in df.to_dict("records")]


def mcdowell() -> dict | None:
    """McDowell's independent count, compared with ours. None if we have never fetched it."""
    p = table_root("mcdowell_active") / "data.parquet"
    if not p.exists():
        return None
    r = pd.read_parquet(p).iloc[0].to_dict()
    return {"as_of": r["as_of"], "active": int(r["active"]), "starlink": int(r["starlink"])}


def build() -> dict:
    sats = satellites()
    return {"launches": launches(), "satellites": sats, "in_orbit": in_orbit(), "iss": iss_check(sats["elements"]), "upcoming": upcoming(), "mcdowell": mcdowell(),
            "built_at": utcnow().isoformat()}
