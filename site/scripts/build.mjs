// Build the static site into dist/: fill the template from data, bundle the script, copy the data files.
import fs from 'node:fs';
import path from 'node:path';
import { build } from 'esbuild';
import { load } from './data.mjs';
import { values } from '../src/lib/values.js';
import { checkAll } from '../src/orbit-model.js';

const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
export function render(d) {
  const v = values(d);
  let html = fs.readFileSync('src/template.html', 'utf8');
  html = html.replace(/\{\{([A-Z_0-9]+)\}\}/g, (m, k) => { if (!(k in v)) throw new Error(`no value for ${k}`); return esc(v[k]); });
  return html;
}

// hub.json: the hero's count for the secondorderdata.com homepage card. Version 2 of the shared contract
// (additive: every v1 field kept). updated = this build; checked_at = when the snapshot passed its checks;
// period_end = when CelesTrak delivered the catalog the count comes from (never the build date).
export function hubFeed(d, v, orbitsAt, ageH) {
  const stale = ageH !== null && ageH > 24;
  return {
    version: 2, name: 'Space', url: 'https://space.secondorderdata.com/', updated: new Date().toISOString(),
    checked_at: d.meta.built_at || null, expect_every_hours: 3,
    stat: d.satellites?.active ? {
      value: v.ACTIVE, label: `CelesTrak-listed active payloads in Earth orbit as of ${v.ORBITS_UPDATED}. ${v.STARLINK_PHRASE}`,
      as_of: String(orbitsAt).slice(0, 10), period_end: String(orbitsAt).slice(0, 10), period_label: v.ORBITS_UPDATED,
      ...(stale ? { stale: true, stale_reason: `The satellite catalog was last refreshed ${Math.round(ageH / 24) >= 1 ? Math.round(ageH / 24) + ' days' : Math.round(ageH) + ' hours'} ago.` } : {}),
    } : null,
  };
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const d = load();
  fs.rmSync('dist', { recursive: true, force: true });
  fs.mkdirSync('dist/data', { recursive: true });
  fs.writeFileSync('dist/index.html', render(d));
  for (const f of ['launches.json', 'elements.json', 'meta.json', 'satellites.json', 'upcoming.json']) fs.copyFileSync(path.join(d.dir, f), `dist/data/${f}`);
  fs.copyFileSync('src/earth.json', 'dist/data/earth.json');
  // Every record the globe draws is checked against SGP4 now and 6 hours out (audit 15). Records the fast
  // model can't follow are drawn with SGP4; ones SGP4 can't propagate, or with elements over 14 days old,
  // are left off and counted. A model that fails on a large share of records stops the build.
  const els = JSON.parse(fs.readFileSync(path.join(d.dir, 'elements.json'), 'utf8'));
  const chk = checkAll(els, Date.now());
  fs.writeFileSync('dist/data/orbit_check.json', JSON.stringify(chk));
  console.log(`orbit check: ${chk.records} records, ${chk.fast_ok} fast model ok, ${chk.sgp4} drawn with SGP4, ${chk.omitted} left off (${chk.stale_epochs} stale); worst ${JSON.stringify(chk.worst.slice(0, 3))}`);
  if (chk.fast_ok + chk.sgp4 + chk.omitted !== chk.records) throw new Error('orbit check: records unaccounted for');
  if ((chk.sgp4 + chk.omitted) / Math.max(1, chk.records) > 0.1) throw new Error(`orbit check: ${chk.sgp4 + chk.omitted} of ${chk.records} records fail the fast model or SGP4 (over 10%)`);
  await build({ entryPoints: ['src/app.js'], bundle: true, minify: true, format: 'iife', target: 'es2020', outfile: 'dist/app.js' });
  // hub.json: the hero's satellite count for the secondorderdata.com homepage card, built from the same
  // values (so the Starlink wording stays on its approved variants) and gated by the same claim check.
  const v = values(d);
  const orbitsAt = d.meta.orbits_fetched_at || d.meta.built_at || null, ageH = orbitsAt ? (Date.now() - Date.parse(orbitsAt)) / 3600000 : null;
  fs.writeFileSync('dist/hub.json', JSON.stringify(hubFeed(d, v, orbitsAt, ageH), null, 2));
  fs.writeFileSync('dist/robots.txt', 'User-agent: *\nAllow: /\nSitemap: https://space.secondorderdata.com/sitemap.xml\n');
  fs.writeFileSync('dist/sitemap.xml', '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://space.secondorderdata.com/</loc></url></urlset>\n');
  console.log('built dist/');
}
