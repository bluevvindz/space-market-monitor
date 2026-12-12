// Audit 15: every record the globe draws is checked against SGP4, not a sample of six.
import test from 'node:test';
import assert from 'node:assert/strict';
import { checkAll, prep, prop, gmst, sgpRec, sgpAt, sepKm } from '../src/orbit-model.js';

const [ISS, SL2237] = [["ISS (ZARYA)", 25544, "2026-12-11T21:42:31.588", 15.49842334, 0.000717, 51.6308, 140.5419, 119.4032, 240.7674, 0.00014493476, 7.782e-05, 0.0, 2, 1998], ["STARLINK-2237", 48583, "2026-12-05T01:19:15.314", 16.04463898, 0.000108, 53.1577, 320.2706, 195.0504, 165.0497, 0.0021692, 0.01451902, 0.0012856, 0, 2021]];
const T0 = Date.parse('2026-12-12T05:07:14Z');

test('a decaying Starlink outside any sample is routed to SGP4, the ISS stays on the fast model', () => {
  const c = checkAll([ISS, SL2237], T0);
  assert.equal(c.fast_ok, 1);
  assert.deepEqual(c.sgp4_ids, [48583]);
  assert.ok(c.worst[0][1] > 1000);                         // thousands of km off at +6 h
  assert.equal(c.fast_ok + c.sgp4 + c.omitted, c.records);
});

test('routed records are drawn exactly where SGP4 puts them', () => {
  const s = prep(SL2237); s.sgp = sgpRec(SL2237);
  const t = T0 + 6 * 3600000, o = { x: 0, y: 0, z: 0 };
  assert.ok(sepKm(prop(s, t, gmst(t)), sgpAt(sgpRec(SL2237), t, o)) < 0.001);
});

test('records SGP4 cannot propagate, and stale elements, are left off and counted', () => {
  const bad = ['BAD', 1, '2026-12-11T00:00:00', 15.5, 0.0007, 51, 0, 0, 0, 0.9, 0.5, 0, 2, 2020];   // absurd drag: SGP4 returns an error
  const old = [...ISS]; old[1] = 2; old[2] = '2026-11-01T00:00:00';
  const c = checkAll([ISS, bad, old], T0);
  assert.equal(c.omitted, 2);
  assert.equal(c.stale_epochs, 1);
  assert.deepEqual(c.omitted_ids.map(x => x[0]).sort(), [1, 2]);
});
