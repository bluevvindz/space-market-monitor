// Build the static site into dist/: fill the template from data, bundle the script, copy the data files.
import fs from 'node:fs';
import path from 'node:path';
import { build } from 'esbuild';
import { load } from './data.mjs';
import { values } from '../src/lib/values.js';

const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
export function render(d) {
  const v = values(d);
  let html = fs.readFileSync('src/template.html', 'utf8');
  html = html.replace(/\{\{([A-Z_0-9]+)\}\}/g, (m, k) => { if (!(k in v)) throw new Error(`no value for ${k}`); return esc(v[k]); });
  return html;
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const d = load();
  fs.rmSync('dist', { recursive: true, force: true });
  fs.mkdirSync('dist/data', { recursive: true });
  fs.writeFileSync('dist/index.html', render(d));
  for (const f of ['launches.json', 'elements.json', 'meta.json', 'satellites.json', 'upcoming.json']) fs.copyFileSync(path.join(d.dir, f), `dist/data/${f}`);
  fs.copyFileSync('src/earth.json', 'dist/data/earth.json');
  const tex = path.join(d.dir, 'tex');
  if (fs.existsSync(tex)) fs.cpSync(tex, 'dist/data/tex', { recursive: true });
  await build({ entryPoints: ['src/app.js'], bundle: true, minify: true, format: 'iife', target: 'es2020', outfile: 'dist/app.js' });
  // hub.json: the hero's satellite count for the secondorderdata.com homepage card, built from the same
  // values (so the Starlink wording stays on its approved variants) and gated by the same claim check.
  const v = values(d);
  fs.writeFileSync('dist/hub.json', JSON.stringify({
    version: 1, name: 'Space', url: 'https://space.secondorderdata.com/', updated: d.meta.built_at || null,
    stat: d.satellites?.active ? { value: v.ACTIVE, label: `working satellites circling Earth as of ${v.ORBITS_UPDATED}. ${v.STARLINK_PHRASE}`, as_of: String(d.meta.built_at).slice(0, 10) } : null,
  }, null, 2));
  fs.writeFileSync('dist/robots.txt', 'User-agent: *\nAllow: /\nSitemap: https://space.secondorderdata.com/sitemap.xml\n');
  fs.writeFileSync('dist/sitemap.xml', '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://space.secondorderdata.com/</loc></url></urlset>\n');
  console.log('built dist/');
}
