// Everything the page says that comes from data is computed here, from the public JSON files.
// Fixed sentences that depend on data are guarded in claims.js.
export const SITE_NAME = 'SPACE · Second Order Data';

const fmt = n => Number(n).toLocaleString('en-US');
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
// Ratios are computed unrounded and rounded once, to one decimal, for display (audit 26: 8.48 showed as 8.4).
export const ratio = (a, b) => (b > 0 ? String(Math.round(a / b * 10) / 10).replace(/\.0$/, '') : null);
const niceDate = iso => `${MONTHS[+iso.slice(5, 7) - 1]} ${+iso.slice(8, 10)}, ${iso.slice(0, 4)}`;

// Pre-approved wordings for the Starlink share, each with the range where it is true.
export const STARLINK_VARIANTS = [
  [0.72, 0.78, 'About three in four are Starlink.'],
  [0.64, 0.72, 'About two in three are Starlink.'],
  [0.58, 0.67, 'Almost two in three are Starlink.'],
  [0.50, 0.58, 'More than half are Starlink.'],
];

export function starlinkPhrase(share, n) {
  const v = STARLINK_VARIANTS.find(([lo, hi]) => share >= lo && share < hi);
  return v ? v[2] : `${fmt(n)} of them are Starlink.`;
}

// Footnote on the headline count: what it counts, and how McDowell's independent count compares, both dated.
// The comparison stays visible whatever the gap (audit 29): "within N%" only when that is true (3% or less);
// otherwise the signed gap. His count older than 60 days is shown with its date as too old to compare.
export function sourceNote(S, M, now = new Date(), globeCount = null) {
  const pop = S.population, G = globeCount;
  const base = pop
    ? `* Payloads CelesTrak lists as active and in Earth orbit${pop.docked ? ` (${fmt(pop.docked)} of them docked to the space station or another spacecraft)` : ''}, from its satellite catalog, checked about twice a day. Probes beyond Earth orbit and spent rocket stages are not counted.${G ? ` The globe draws ${fmt(G)} satellites from the separate CelesTrak list of current orbits, so its count differs.` : ''}`
    : '* Working satellites in the CelesTrak active list, updated every few hours.';
  const m = M && M.mcdowell;
  if (!m) return { text: base, pct: null, gap: null };
  const catAt = catalogDate(M), ours = catAt ? ` (${niceDate(catAt)})` : '';
  const age = (now - new Date(m.as_of + 'T00:00:00Z')) / 86400000, signed = (m.active - S.active) / S.active, gap = Math.abs(signed);
  const his = `An independently compiled count by astronomer Jonathan McDowell (${niceDate(m.as_of)}) is ${fmt(m.active)}`;
  if (age > 60) return { text: `${base} ${his}, too old to compare with today's figure.`, pct: null, gap: null };
  if (gap <= 0.03) {
    const pct = Math.max(1, Math.ceil(gap * 100));
    return { text: `${base} ${his}, within ${pct}% of the CelesTrak figure${ours}.`, pct, gap };
  }
  const pct = Math.round(gap * 100);
  return { text: `${base} ${his}, ${pct}% ${signed < 0 ? 'lower' : 'higher'} than the CelesTrak figure${ours}. The two lists use different rules for what counts as active.`, pct, gap };
}

// Date of the catalog the headline count comes from: CelesTrak's SATCAT version, else the orbits fetch, else the build.
export function catalogDate(M) {
  const t = (M.satcat && M.satcat.as_of) || M.orbits_fetched_at || M.built_at;
  return t ? String(t).slice(0, 10) : null;
}

export function lastFullYear(L) {
  const last = L.years[L.years.length - 1];
  return L.through.slice(5) === '12-31' ? last : last - 1;
}

export function values(d) {
  const L = d.launches, S = d.satellites, M = d.meta;
  const LY = lastFullYear(L), i = y => y - L.years[0];
  const r = L.reuse[String(LY)] || { flights: 0, reflown: 0 };
  const maxB = Math.max(...Object.values(L.reuse).map(x => x.max_booster_flight));
  const recent = L.first.filter(f => +f.date.slice(0, 4) >= +L.through.slice(0, 4) - 20).map(f => `${f.country} (${f.date.slice(0, 4)})`);
  const built = new Date(M.built_at);
  return {
    SITE_NAME,
    SRC_NOTE: sourceNote(S, M, new Date(), d.globe_count ?? null).text, CATALOG_DATE: catalogDate(M) ? niceDate(catalogDate(M)) : '', ACTIVE: fmt(S.active), STARLINK_N: fmt(S.starlink), STARLINK_PHRASE: starlinkPhrase(S.starlink_share, S.starlink),
    ORBITS_UPDATED: niceDate((M.orbits_fetched_at || M.built_at).slice(0, 10)),
    TOTAL_ATTEMPTS: fmt(L.total_attempts), THROUGH_YEAR: L.through.slice(0, 4), THROUGH_DATE: niceDate(L.through),
    LY: String(LY), REUSE_PCT: String(Math.round(100 * r.reflown / Math.max(1, r.flights))), REUSE_REFLOWN: fmt(r.reflown),
    REUSE_FLIGHTS: fmt(r.flights), MAX_BOOSTER: String(maxB),
    FLOOD_X: ratio(L.payloads[i(LY)], L.payloads[i(2019)]),
    FLOOD_X_NOSL: ratio(L.payloads[i(LY)] - L.starlink[i(LY)], L.payloads[i(2019)] - L.starlink[i(2019)]),
    SL_SHARE_RISE: String(Math.round(100 * (L.starlink[i(LY)] - L.starlink[i(2019)]) / Math.max(1, L.payloads[i(LY)] - L.payloads[i(2019)]))),
    OK_LY: fmt(L.successes[i(LY)]), PAY_2019: fmt(L.payloads[i(2019)]), PAY_LY: fmt(L.payloads[i(LY)]), SL_LY: fmt(L.starlink[i(LY)]),
    IO_2019: fmt(L.in_orbit.payloads_in_orbit[L.in_orbit.years.indexOf(2019)]), IO_NOW: fmt(L.in_orbit.payloads_in_orbit.at(-1)),
    IO_X: ratio(L.in_orbit.payloads_in_orbit.at(-1), L.in_orbit.payloads_in_orbit[L.in_orbit.years.indexOf(2019)]),
    TOT_2019: fmt(L.totals[i(2019)]), TOT_LY: fmt(L.totals[i(LY)]),
    N_COUNTRIES: String(L.first.length), ORIGINS_REVIEWED: L.origins_reviewed ? niceDate(L.origins_reviewed) : 'December 2026', RECENT_COUNTRIES: recent.join(', '),
    BUILT_AT: `${niceDate(M.built_at.slice(0, 10))}, ${M.built_at.slice(11, 16)} UTC`,
    _built: built,
  };
}
