// Claim guards (run by the pipeline before publishing, and by CI): every guarded sentence must appear
// verbatim in the page, and the data must still support it. Writes a report; exits 1 on any failure.
import fs from 'node:fs';
import path from 'node:path';
import { checkAll } from '../src/orbit-model.js';
import { load } from './data.mjs';
import { render } from './build.mjs';
import { CLAIMS } from '../src/lib/claims.js';
import { STARLINK_VARIANTS, sourceNote } from '../src/lib/values.js';

const d = load();
// same globe count the build uses, so the footnote checked here is the footnote visitors see
const chk = checkAll(JSON.parse(fs.readFileSync(path.join(d.dir, 'elements.json'), 'utf8')), Date.now());
d.globe_count = chk.records - chk.omitted;
const page = render(d) + fs.readFileSync('src/app.js', 'utf8');
const failed = [], passed = [];
for (const c of CLAIMS) {
  let detail = null;
  if (!page.includes(c.quote)) detail = 'sentence not found on the page (reworded without updating its guard?)';
  else { const r = c.test(d.launches, d.satellites); if (r !== true) detail = r || 'data no longer supports it'; }
  (detail ? failed : passed).push({ id: c.id, page: c.page, quote: c.quote, ...(detail ? { detail } : {}) });
}
// the Starlink verdict must be one of the approved variants, and true
const s = d.satellites.starlink_share, v = STARLINK_VARIANTS.find(([lo, hi]) => s >= lo && s < hi);
if (v && !page.includes(v[2])) failed.push({ id: 'starlink-share', page: 'hero', quote: v[2], detail: 'verdict missing from page' });
// the source footnote states McDowell's gap: "within N%" must be true, a stated N% must round right, and it must be on the page
const n = sourceNote(d.satellites, d.meta, new Date(), d.globe_count), m = d.meta && d.meta.mcdowell;
if (n.pct !== null) {
  const gap = Math.abs(d.satellites.active - m.active) / d.satellites.active * 100;
  const within = n.gap <= 0.03;
  const bad = within ? gap > n.pct : Math.round(gap) !== n.pct;
  if (bad || !page.includes(n.text)) failed.push({ id: 'mcdowell-gap', page: 'hero', quote: n.text, detail: `gap ${gap.toFixed(2)}%` });
  else passed.push({ id: 'mcdowell-gap', page: 'hero', quote: n.text });
}
const out = process.argv[2];
const report = { checked: CLAIMS.length + 1 + (n.pct !== null ? 1 : 0), passed: passed.length, failed };
if (out) fs.writeFileSync(out, JSON.stringify(report, null, 2));
console.log(`claims: ${passed.length} passed, ${failed.length} failed`);
for (const f of failed) console.log(`FAILED ${f.id}: "${f.quote}" ${f.detail}`);
process.exit(failed.length ? 1 : 0);
