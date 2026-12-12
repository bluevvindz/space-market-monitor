import test from 'node:test';
import assert from 'node:assert/strict';
import { hubFeed } from './build.mjs';
import { values } from '../src/lib/values.js';

const d = {
  launches: { years: [2019, 2020], through: '2020-12-31', reuse: { 2020: { flights: 1, reflown: 1, max_booster_flight: 2 } }, payloads: [1, 2], starlink: [1, 1], successes: [1, 1], first: [], totals: [1, 1], in_orbit: { years: [2019, 2020], payloads_in_orbit: [1, 2] }, total_attempts: 2 },
  satellites: { active: 17620, starlink: 11157, starlink_share: 0.6332, population: { docked: 15, globe_records: 16960 } },
  meta: { built_at: '2026-12-12T05:07:14+00:00', orbits_fetched_at: '2026-12-11T22:04:52+00:00' },
};

test('hub label keeps the old wording for a snapshot built before the Earth-orbit filter', () => {
  const old = { ...d, satellites: { ...d.satellites, population: undefined } };
  assert.match(hubFeed(old, values(old), d.meta.orbits_fetched_at, 1).stat.label, /^working satellites circling Earth as of/);
});

test('hub dates the count by the SATCAT version when known', () => {
  const dd = { ...d, meta: { ...d.meta, satcat: { as_of: '2026-12-10T18:00:00+00:00' } } };
  assert.match(hubFeed(dd, values(dd), dd.meta.satcat.as_of, 1).stat.label, /as of Dec 10, 2026\./);
});

test('hub v2 keeps v1 fields and dates the catalog, not the build', () => {
  const h = hubFeed(d, values(d), d.meta.orbits_fetched_at, 7);
  assert.equal(h.version, 2);
  for (const k of ['name', 'url', 'updated', 'stat']) assert.ok(k in h);
  assert.equal(h.stat.value, '17,620');
  assert.equal(h.stat.as_of, '2026-12-11');
  assert.equal(h.stat.period_end, '2026-12-11');
  assert.match(h.stat.label, /^CelesTrak-listed active payloads in Earth orbit as of Dec 11, 2026\./);
  assert.equal(h.stat.stale, undefined);
});

test('hub marks an old catalog stale', () => {
  const h = hubFeed(d, values(d), d.meta.orbits_fetched_at, 50);
  assert.equal(h.stat.stale, true);
  assert.match(h.stat.stale_reason, /2 days ago/);
});

test('source note names the population and the globe subset', () => {
  const v = values({ ...d, globe_count: 16954 });
  assert.match(v.SRC_NOTE, /active and in Earth orbit \(15 of them docked/);
  assert.match(v.SRC_NOTE, /The globe draws 16,954 satellites from the separate CelesTrak list of current orbits, so its count differs\./);
  assert.doesNotMatch(v.SRC_NOTE, /slightly|every few hours/);
});

import { sourceNote } from '../src/lib/values.js';
const now = new Date('2026-12-12T00:00:00Z');
const M = (active, as_of = '2026-12-01') => ({ orbits_fetched_at: '2026-12-11T22:04:52+00:00', mcdowell: { as_of, active } });
const S = { active: 17620, population: { docked: 15 } };

test('McDowell gap stays visible at 2%, 4% and beyond, with both dates', () => {
  const two = sourceNote(S, M(17268), now), four = sourceNote(S, M(16915), now), big = sourceNote(S, M(14000), now);
  assert.match(two.text, /\(Dec 1, 2026\) is 17,268, within 2% of the CelesTrak figure \(Dec 11, 2026\)/);
  assert.match(four.text, /is 16,915, 4% lower than the CelesTrak figure \(Dec 11, 2026\)/);
  assert.match(big.text, /21% lower/);
  assert.equal(four.pct, 4);
});

test('a stale McDowell count is shown as too old, never hidden or compared', () => {
  const old = sourceNote(S, M(17000, '2026-09-01'), now);
  assert.match(old.text, /\(Sep 1, 2026\) is 17,000, too old to compare/);
  assert.equal(old.pct, null);
});

test('legacy data without the population keeps the old wording', () => {
  assert.match(sourceNote({ active: 17687 }, { mcdowell: null }).text, /^\* Working satellites in the CelesTrak active list/);
});

import { ratio } from '../src/lib/values.js';
test('growth ratios round once, at display (audit 26)', () => {
  assert.equal(ratio(4570, 539), '8.5');      // 8.4787x: the old floor showed 8.4
  assert.equal(ratio(4570 - 3193, 539 - 120), '3.3');
  assert.equal(ratio(20109, 4900), '4.1');
  assert.equal(ratio(10, 5), '2');
  assert.equal(ratio(1, 0), null);            // zero denominator
});
