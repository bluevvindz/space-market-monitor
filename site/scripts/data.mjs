import fs from 'node:fs';
import path from 'node:path';
export function dataDir() {
  const base = process.env.ORBIT_DATA_DIR || path.resolve(process.cwd(), '..', 'data');
  return path.join(base, 'public', 'v1');
}
export function load() {
  const d = dataDir(), j = f => JSON.parse(fs.readFileSync(path.join(d, f), 'utf8'));
  return { launches: j('launches.json'), satellites: j('satellites.json'), meta: j('meta.json'), dir: d };
}
