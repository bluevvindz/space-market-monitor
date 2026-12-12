// The browser's orbit math, in one place so the build can check exactly what visitors run (audit 15).
// Fast model: Kepler + J2 secular drift. Records it can't follow within MODEL_MAX_KM of SGP4 are drawn with
// SGP4 instead (satellite.js); records SGP4 itself can't propagate are left off the globe and counted.
import { json2satrec } from '../node_modules/satellite.js/dist/io.js';
import { propagate } from '../node_modules/satellite.js/dist/propagation.js';

export const MU = 398600.4418, RE = 6378.137, J2 = 1.08262668e-3, D2R = Math.PI / 180, MODEL_MAX_KM = 150, MAX_EPOCH_DAYS = 14;

export function prep(s) {
  const [name, id, ep, mm, e, i, raan, argp, ma, , , , kind, yr] = s;
  const n = mm * 2 * Math.PI / 86400, a = Math.cbrt(MU / (n * n)), p = a * (1 - e * e), f = 1.5 * J2 * (RE / p) ** 2 * n, ci = Math.cos(i * D2R);
  return { name, id, rec: s, yr: yr || 0, kind, t0: Date.parse(ep.endsWith('Z') ? ep : ep + 'Z'), n, a, e, i: i * D2R, O0: raan * D2R, w0: argp * D2R, M0: ma * D2R,
    Od: -f * ci, wd: f * (2 - 2.5 * (1 - ci * ci)), x: 0, y: 0, z: 0, sgp: null };
}
export function gmst(t) { const jd = t / 86400000 + 2440587.5; return ((280.46061837 + 360.98564736629 * (jd - 2451545)) % 360) * D2R; }
export function sgpRec(r) {
  return json2satrec({ OBJECT_NAME: r[0], OBJECT_ID: '', EPOCH: r[2], MEAN_MOTION: r[3], ECCENTRICITY: r[4], INCLINATION: r[5], RA_OF_ASC_NODE: r[6],
    ARG_OF_PERICENTER: r[7], MEAN_ANOMALY: r[8], EPHEMERIS_TYPE: 0, CLASSIFICATION_TYPE: 'U', NORAD_CAT_ID: r[1], ELEMENT_SET_NO: 999, REV_AT_EPOCH: 0,
    BSTAR: r[9], MEAN_MOTION_DOT: r[10], MEAN_MOTION_DDOT: r[11] });
}
// Earth-fixed position (km) from SGP4, rotated with the same sidereal angle the fast model uses.
export function sgpAt(rec, t, o) {
  const p = propagate(rec, new Date(t)); const e = p && p.position; if (!e) return null;
  const g = gmst(t), c = Math.cos(-g), sn = Math.sin(-g); o.x = e.x * c - e.y * sn; o.y = e.x * sn + e.y * c; o.z = e.z; return o;
}
export function fastAt(s, t, g) {
  const dt = (t - s.t0) / 1000; let M = (s.M0 + s.n * dt) % (2 * Math.PI), E = M;
  for (let k = 0; k < 6; k++) E = E - (E - s.e * Math.sin(E) - M) / (1 - s.e * Math.cos(E));
  const nu = 2 * Math.atan2(Math.sqrt(1 + s.e) * Math.sin(E / 2), Math.sqrt(1 - s.e) * Math.cos(E / 2)), r = s.a * (1 - s.e * Math.cos(E)),
    O = s.O0 + s.Od * dt - g, u = s.w0 + s.wd * dt + nu, cu = Math.cos(u), su = Math.sin(u), cO = Math.cos(O), sO = Math.sin(O), ci = Math.cos(s.i);
  s.x = r * (cO * cu - sO * su * ci); s.y = r * (sO * cu + cO * su * ci); s.z = r * su * Math.sin(s.i); return s;
}
// What the globe draws: SGP4 for records routed to it, the fast model for the rest.
export function prop(s, t, g) { return s.sgp ? (sgpAt(s.sgp, t, s) || s) : fastAt(s, t, g); }

// Surface distance between two positions' directions: 6,371 km x the angle between them.
export function sepKm(a, b) {
  const na = Math.hypot(a.x, a.y, a.z), nb = Math.hypot(b.x, b.y, b.z);
  return 6371 * Math.acos(Math.max(-1, Math.min(1, (a.x * b.x + a.y * b.y + a.z * b.z) / (na * nb))));
}

// Check every record at t0 and t0 + 6 h. Returns ids to draw with SGP4, ids to leave off, and counts.
export function checkAll(records, t0) {
  const sgp4 = [], omitted = [], worst = []; let ok = 0, stale = 0;
  for (const r of records) {
    const s = prep(r), rec = sgpRec(r), o = { x: 0, y: 0, z: 0 };
    if ((t0 - s.t0) / 86400000 > MAX_EPOCH_DAYS) { stale++; omitted.push([r[1], 'stale elements']); continue; }
    let far = 0, bad = false;
    for (const h of [0, 6]) {
      const t = t0 + h * 3600000;
      if (!sgpAt(rec, t, o)) { bad = true; break; }
      far = Math.max(far, sepKm(fastAt(s, t, gmst(t)), o));
    }
    if (bad) omitted.push([r[1], 'SGP4 could not propagate']);
    else if (far > MODEL_MAX_KM) { sgp4.push(r[1]); worst.push([r[0], Math.round(far * 10) / 10]); }
    else ok++;
  }
  worst.sort((a, b) => b[1] - a[1]);
  return { checked_at: new Date(t0).toISOString(), records: records.length, fast_ok: ok, sgp4: sgp4.length, omitted: omitted.length, stale_epochs: stale,
    limit_km: MODEL_MAX_KM, worst: worst.slice(0, 10), sgp4_ids: sgp4, omitted_ids: omitted };
}
