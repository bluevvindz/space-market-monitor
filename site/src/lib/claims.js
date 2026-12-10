// Claim guards: every fixed sentence on the page whose truth depends on the data.
// `quote` must appear verbatim in the built page (HTML or app.js), so rewording without updating the
// guard fails. `test` returns true when the data still supports the sentence, or a reason why not.
import { lastFullYear } from './values.js';

const tot = (L, y) => L.totals[y - L.years[0]];
const sum = (L, a, b, f = y => tot(L, y)) => { let s = 0; for (let y = a; y <= b; y++) s += f(y); return s; };
const ussr = (L, y) => L.series['USSR / Russia'][y - L.years[0]];

export const CLAIMS = [
  { id: 'ussr-three-in-four', page: 'launch race', quote: 'The USSR flies about three of every four launches on Earth',
    test: L => { const s = sum(L, 1970, 1991, y => ussr(L, y)) / sum(L, 1970, 1991); return (s >= 0.7 && s < 0.8) || `USSR share 1970-91 is ${s.toFixed(3)}`; } },
  { id: 'lull-a-third', page: 'launch race', quote: 'launches drop by about a third from the Cold War pace',
    test: L => { const r = (sum(L, 1992, 2015) / 24) / (sum(L, 1970, 1991) / 22); return (r >= 0.58 && r <= 0.72) || `1992-2015 pace is ${r.toFixed(2)} of 1970-91`; } },
  { id: 'low-2004', page: 'intro', quote: 'Launches sink to a 40-year low.',
    test: L => { const v = tot(L, 2004); for (let y = 1964; y <= 2015; y++) if (y !== 2004 && tot(L, y) <= v) return `${y} had ${tot(L, y)} launches, not above 2004's ${v}`; return true; } },
  { id: 'first-reflight', page: 'launch race, rockets that land', quote: 'reflies its first used booster in 2017',
    test: L => { const first = Object.entries(L.reuse).filter(([, r]) => r.reflown > 0).map(([y]) => +y).sort()[0]; return first === 2017 || `first reflight year in data: ${first}`; } },
  { id: 'first-reflight-plate', page: 'rockets that land', quote: 'In 2017, SpaceX reflew a first stage for the first time.',
    test: L => Object.entries(L.reuse).filter(([, r]) => r.reflown > 0).map(([y]) => +y).sort()[0] === 2017 || 'first reflight is not 2017' },
  { id: 'boom-triple', page: 'launch race', quote: 'Launches triple.',
    test: L => { const r = tot(L, lastFullYear(L)) / tot(L, 2019); return (r >= 2.7 && r < 3.5) || `latest full year is ${r.toFixed(2)}x 2019`; } },
  { id: 'starlink-begins-2019', page: 'intro', quote: "[2019,'Starlink begins.']",
    test: L => { const i = L.years.indexOf(2019); return (L.starlink[i] > 0 && L.starlink[i - 1] === 0) || 'first Starlink year is not 2019'; } },
  { id: 'china-second', page: 'launch race', quote: 'China flies the second most.',
    test: L => { const ly = lastFullYear(L), i = ly - L.years[0]; const r = L.groups.map(g => [g, L.series[g][i]]).sort((a, b) => b[1] - a[1]); return r[1][0] === 'China' || `second in ${ly} is ${r[1][0]}`; } },
  { id: 'cold-war-ends', page: 'intro', quote: "[1991,'The Soviet Union ends.']", test: () => true },
];
