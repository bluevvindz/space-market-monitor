"""Offline HTTP double: synthetic files in each publisher's exact layout, so CI runs the whole pipeline
without network. Deterministic, small, and shaped like the real catalogs (Cold War peak, the long lull,
the constellation boom; a Starlink-heavy active fleet)."""
from __future__ import annotations

import datetime as dt
import json
import random

# rough real orbital launch attempts per year (GCAT), enough to give the fixtures the real shape
TOTALS = {y: v for y, v in zip(range(1957, 2027), [3, 28, 19, 37, 49, 76, 68, 94, 113, 118, 127, 120, 111, 114, 120, 106,
          110, 105, 128, 129, 124, 124, 109, 105, 123, 121, 127, 129, 122, 103, 110, 116, 101, 116, 88, 95, 79, 89, 79, 77,
          89, 82, 77, 85, 59, 65, 63, 55, 52, 55, 66, 68, 69, 78, 74, 84, 81, 92, 85, 82, 90, 107, 101, 109, 144, 182,
          214, 255, 324, 286])}
TOTALS[2004] = 50   # the real low point of the post-Soviet lull
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
LL_COLS = ["#Launch_Tag", "Launch_Date", "Piece", "Type", "Name", "PLName", "JCAT", "SatOwner", "SatState", "LV_Type",
           "Flight_ID", "Platform", "Launch_Site", "Launch_Pad", "Ascent_Site", "Ascent_Pad", "Agency", "LVState",
           "Launch_Code", "LTCite"]
NOW = dt.datetime.now(dt.UTC).replace(microsecond=0)
ACTIVE_FIX, STARLINK_FIX = 9_250, 5_990   # McDowell fixture: close to the CelesTrak fixture (9,301 / 6,000)
ISS = {"name": "ISS (ZARYA)", "id": 25544, "mm": 15.498, "ecc": 0.0007, "inc": 51.63, "raan": 152.36, "argp": 111.8, "ma": 248.4}


class Resp:
    def __init__(self, text: str, status: int = 200):
        self.text, self.status_code = text, status

    def json(self):
        return json.loads(self.text)


def plan():
    """(year, index, ok, state, agency, rocket) for every synthetic launch."""
    rnd = random.Random(7)
    out = []
    for y, n in TOTALS.items():
        for i in range(n):
            ok = rnd.random() > 0.05
            if y < 1992:
                st, ag, lv = ("SU", "RVSN", "Soyuz") if rnd.random() < 0.75 else ("US", "USAF", "Atlas")
            elif y >= 2017 and rnd.random() < (0.5 if y >= 2022 else 0.25):
                st, ag, lv = "US", "SPX", "Falcon 9"
            else:
                st, ag, lv = rnd.choice([("CN", "CALT", "Chang Zheng 2D"), ("RU", "FKA", "Soyuz-2"),
                                          ("F", "AE", "Ariane 5"), ("US", "ULAL", "Atlas V"), ("J", "MHI", "H-IIA")])
            out.append((y, i, ok, st, ag, lv))
    return out


def launchlog() -> str:
    rows = ["\t".join(LL_COLS), "# Updated 2026 Dec  8 0000:00"]
    booster = 0
    for y, i, ok, st, ag, lv in plan():
        m, d = i * 12 // max(1, TOTALS[y]), 1 + i % 28
        date = f"{y} {MON[m]} {d:2d} 1200"
        tag = f"{y}-{i + 1:03d}"
        fid = "-"
        if lv.startswith("Falcon"):
            booster += 1
            fid = f"xxx/B{1000 + booster}.{1 if y < 2017 or booster % 4 == 0 else 2 + booster % 7}"
        code = "OS" if ok else "OF"
        for k in range(4):
            kind, name = ("P", "Starlink" if lv.startswith("Falcon") and y >= 2019 else "Sat") if k < 3 else ("R2", "Stage 2")
            rows.append("\t".join([tag, date, f"{tag}{k}", kind, name, name,
                                   f"S{100000 + i * 3 + k}" if y == 2026 and k < 3 and i < 200 else "-", "X", st, lv, fid, "-",
                                   "SITE" + str(i % 12), "P", "-", "-", ag, st, code, "x"]))
    return "\n".join(rows) + "\n"


def orgs() -> str:
    rows = ["#Code\tUCode\tStateCode\tType\tClass\tTStart\tTStop\tShortName\tName", "# Updated 2026 Dec  8"]
    rows += [f"ORG{i}\tORG{i}\tUS\tO\tB\t-\t-\tOrg {i}\tOrg {i}" for i in range(2100)]
    rows += [f"{c}\t{c}\tUS\tO\tB\t-\t-\t{c}\t{c}" for c in ("SPX", "CALT", "FKA", "AE", "ULAL", "MHI", "RVSN", "USAF")]
    return "\n".join(rows) + "\n"


def sites() -> str:
    rows = ["#Site\tCode\tUCode\tType\tStateCode\tTStart\tTStop\tShortName\tName\tLocation\tLongitude\tLatitude",
            "# Updated 2026 Dec  8"]
    rows += [f"SITE{i}\t-\tS{i}\tLS\tUS\t-\t-\tSite {i}\tSite {i}\t-\t{-80 + i * 13:.2f}\t{28 + i % 5:.2f}" for i in range(320)]
    return "\n".join(rows) + "\n"


def successes_by_year() -> dict[int, int]:
    out: dict[int, int] = {}
    for y, _i, ok, *_ in plan():
        out[y] = out.get(y, 0) + int(ok)
    return out


def elements():
    """(name, id, mean_motion, inc, kind_hint) for the active fleet."""
    rnd = random.Random(3)
    out = [(ISS["name"], ISS["id"], ISS["mm"], ISS["inc"])]
    for i in range(6000):
        out.append((f"STARLINK-{1000 + i}", 44000 + i, 15.06, 53.0 + (i % 3) * 0.1))
    for i in range(3300):
        out.append((f"SAT-{i}", 30000 + i, rnd.choice([14.2, 15.2, 13.1, 2.005, 1.0027]), rnd.choice([97.5, 45.0, 55.0, 0.05])))
    return out


def satcat() -> str:
    rows = ["OBJECT_NAME,OBJECT_ID,NORAD_CAT_ID,OBJECT_TYPE,OPS_STATUS_CODE,OWNER,LAUNCH_DATE,LAUNCH_SITE,DECAY_DATE,PERIOD,INCLINATION,APOGEE,PERIGEE,RCS,DATA_STATUS_CODE,ORBIT_CENTER,ORBIT_TYPE"]
    for name, nid, _mm, inc in elements():
        rows.append(f"{name},2024-001A,{nid},PAY,+,US,2024-01-01,AFETR,,95,{inc},550,540,,,EA,ORB")
    # Active-status entries the headline must leave out or treat specially (audit 08)
    rows += ["VOYAGER 1,1977-084A,10321,PAY,+,US,1977-09-05,AFETR,,,,,,,,SS,ORB",          # heliocentric
             "LRO,2009-031A,35315,PAY,+,US,2009-06-18,AFETR,,,,,,,,MO,ORB",                 # lunar orbit
             "FREGAT R/B,2019-038C,44425,R/B,+,CIS,2019-07-05,PKMTR,,,,,,,,EA,ORB",         # rocket body
             "PROGRESS MS-30,2025-001A,90001,PAY,+,CIS,2025-01-01,TYMSC,,,,,,,,25544,DOC",  # docked to the ISS
             "OLD DOCKED,2001-001A,90002,PAY,+,US,2001-01-01,AFETR,,,,,,,,90003,DOC",       # parent decayed
             "OLD STATION,2001-001B,90003,PAY,D,US,2001-01-01,AFETR,2005-01-01,,,,,,,EA,IMP"]
    nid = 1
    for y, s in successes_by_year().items():
        for k in range(1, s + 1):
            rows.append(f"OBJ {y}-{k},{y}-{k:03d}A,{nid},PAY,D,US,{y}-01-01,AFETR,{y + 1}-01-01,,,,,,,EA,IMP")
            nid += 1
    while len(rows) < 41_000:
        rows.append(f"DEB {nid},1999-025XX,{nid},DEB,,US,1999-03-01,AFETR,2000-01-01,,,,,,,EA,IMP")
        nid += 1
    return "\n".join(rows) + "\n"


def gp() -> str:
    head = ("OBJECT_NAME,OBJECT_ID,EPOCH,MEAN_MOTION,ECCENTRICITY,INCLINATION,RA_OF_ASC_NODE,ARG_OF_PERICENTER,"
            "MEAN_ANOMALY,EPHEMERIS_TYPE,CLASSIFICATION_TYPE,NORAD_CAT_ID,ELEMENT_SET_NO,REV_AT_EPOCH,BSTAR,MEAN_MOTION_DOT,MEAN_MOTION_DDOT")
    ep = (NOW - dt.timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%S.%f")
    rows = [head]
    for k, (name, nid, mm, inc) in enumerate(elements()):
        ecc, raan, argp, ma = (ISS["ecc"], ISS["raan"], ISS["argp"], ISS["ma"]) if nid == ISS["id"] else (0.0002, k * 7 % 360, 90.0, k * 13 % 360)
        rows.append(f"{name},2024-001A,{ep},{mm},{ecc},{inc},{raan},{argp},{ma},0,U,{nid},999,1000,0.0001,0.00001,0")
    return "\n".join(rows) + "\n"


def iss_now() -> str:
    from orbit.compute import sgp4_latlon
    ep = (NOW - dt.timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%S.%f")
    e = [ISS["name"], ISS["id"], ep, ISS["mm"], ISS["ecc"], ISS["inc"], ISS["raan"], ISS["argp"], ISS["ma"], 0.0001, 0.00001, 0.0]
    lat, lon = sgp4_latlon(e, NOW)
    return json.dumps({"name": "iss", "id": 25544, "latitude": lat, "longitude": lon, "altitude": 420.0,
                       "timestamp": int(NOW.timestamp())})


def gcat_satcat() -> str:
    rows = ["#JCAT\tSatcat\tLaunch_Tag\tPiece\tType\tName\tPLName\tLDate\tParent\tSDate\tPrimary\tDDate\tStatus",
            "# Updated 2026 Dec  8"]
    k = 0
    for y in range(1957, 2027):
        n = 40 if y < 2019 else 1100 if y < 2026 else 400
        for i in range(n):
            k += 1
            dead = y < 2015 and i % 3 == 0
            dd = f"{y + 3} Jan  1" if dead else "-"
            rows.append(f"S{k:05d}\t{k:05d}\t{y}-001\t{y}-001A\tP\tSat {k}\tSat\t{y} Mar  1\t-\t-\tEarth\t{dd}\t{'R' if dead else 'O'}")
    while len(rows) < 52_000:
        k += 1
        rows.append(f"S{k:05d}\t{k:05d}\t1999-001\t1999-001B\tD\tDeb\tDeb\t1999 Mar  1\t-\t-\tEarth\t2000 Jan  1\tR")
    return "\n".join(rows) + "\n"


def gcat_satcat_ext() -> str:
    """GCAT's extended-ID file: objects numbered from S100000 (the standard file stops at S69999)."""
    rows = ["#JCAT\tSatcat\tLaunch_Tag\tPiece\tType\tName\tPLName\tLDate\tParent\tSDate\tPrimary\tDDate\tStatus",
            "# Updated 2026 Dec  8"]
    for k in range(600):
        rows.append(f"S{100000 + k}\t{90000 + k}\t2026-050\t2026-050A\tP\tStarlink-{k}\tStarlink\t2026 Jun  1\t-\t-\tEarth\t-\tO")
    return "\n".join(rows) + "\n"


class FixtureHttp:
    def get(self, url: str, **kw) -> Resp:
        if "cat/satcat100k.tsv" in url:
            return Resp(gcat_satcat_ext())
        if "cat/satcat.tsv" in url:
            return Resp(gcat_satcat())
        if "launchlog.tsv" in url:
            return Resp(launchlog())
        if "orgs.tsv" in url:
            return Resp(orgs())
        if "sites.tsv" in url:
            return Resp(sites())
        if "satcat.csv" in url:
            return Resp(satcat())
        if "gp.php" in url:
            return Resp(gp())
        if "thespacedevs" in url:
            net = (NOW + dt.timedelta(hours=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
            return Resp(json.dumps({"results": [{"name": "Falcon 9 Block 5 | Starlink Group 12-3", "net": net, "status": {"abbrev": "Go"},
                "launch_service_provider": {"name": "SpaceX"}, "rocket": {"configuration": {"name": "Falcon 9"}},
                "pad": {"name": "Space Launch Complex 40", "latitude": "28.5619", "longitude": "-80.5772",
                        "location": {"name": "Cape Canaveral SFS, FL, USA"}}}]}))
        if "gibs.earthdata.nasa.gov" in url:
            import io as _io

            from PIL import Image as _Im
            im = _Im.new("RGB", (4096, 2048), (10, 40, 90))
            im.paste((40, 120, 60), (1000, 400, 2200, 1500))
            b = _io.BytesIO()
            im.save(b, "JPEG")
            r = Resp("")
            r.content = b.getvalue()
            return r
        if "planet4589.org/space/stats/active" in url:
            d = (NOW - dt.timedelta(days=10)).strftime("%Y %b %d")
            return Resp(f"<table><tr><td>Data as of</td><td>{d}</td></tr><tr><td>Active satellites:</td><td>{ACTIVE_FIX}</td></tr></table>"
                        f"<table><tr><td>Active Starlinks, orbit:</td><td>{STARLINK_FIX}</td></tr></table>")
        if "wheretheiss" in url:
            return Resp(iss_now())
        raise RuntimeError(f"no fixture for {url}")
