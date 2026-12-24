// @ts-check
/**
 * Layers of a rigid fold program (kinematics/layers.js): a finished flat fold is solved at exactly
 * 180°, so its layers share one plane. render() and creaseLines() draw them a hair apart in the
 * order they came down; positions, contact and stats() keep the solved pose.
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { World, loadDocument } from '../src/index.js';
import { DocBuilder, withInitialPose } from './helpers/docbuilder.js';

const W = 20, H = 30;

/** A strip of panels W × H along u, creased between them. @param {[number, number][][]} steps per step: [crease, angle] @param {string} creases one of M/V per crease */
function strip(steps, creases = 'V'.repeat(3)) {
  const b = new DocBuilder('strip of panels'), n = creases.length + 1;
  const s = b.sheet({ id: 'strip', width: n * W, height: H });
  const lo = Array.from({ length: n + 1 }, (_, i) => b.vertex(s, i * W, 0)), hi = lo.map((_, i) => b.vertex(s, i * W, H));
  for (let i = 0; i < n; i++) b.face([lo[i], lo[i + 1], hi[i + 1], hi[i]]);
  const e = [...creases].map((c, i) => b.assign(lo[i + 1], hi[i + 1], c, 180));
  b.control({ id: 'sequence', kind: 'sequence', min: 0, max: steps.length, default: 0 });
  b.sequence = { mode: 'kinematic', steps: steps.map((t, i) => ({ id: `s${i}`, label: { en: `s${i}` }, duration_ms: 400, targets: t.map(([c, a]) => [e[c], a]), release: [], note: null })) };
  return b.build();
}

/** @param {any} w @param {number} to */
function run(w, to) {
  w.setControl('sequence', to);
  for (let f = 0; f < 400 && w.getControl('sequence') !== to; f++) w.step();
  w.step();
  assert.equal(w.getControl('sequence'), to);
}

/** Drawn height of every panel (mean y of its points). @param {any} w */
function heights(w) {
  const { positions: P, indices: I } = w.render(), m = w.mesh, sum = new Float64Array(w.doc.nF), cnt = new Float64Array(sum.length);
  for (let t = 0; t < m.nT; t++) for (let c = 0; c < 3; c++) { sum[m.triFace[t]] += P[3 * I[3 * t + c] + 1]; cnt[m.triFace[t]]++; }
  return [...sum].map((x, f) => x / cnt[f]);
}
const fromBelow = (/** @type {number[]} */ h) => h.map((_, i) => i).sort((a, b) => h[a] - h[b]);
/** Largest difference between what is drawn and the pose itself. @param {any} w */
function drawnOff(w) {
  const { positions: P, indices: I } = w.render(), m = w.mesh;
  let d = 0;
  for (let i = 0; i < 3 * m.nT; i++) for (let c = 0; c < 3; c++) d = Math.max(d, Math.abs(P[3 * I[i] + c] - Math.fround(w.x[3 * m.tris[i] + c])));
  return d;
}

test('layers: a rolled strip is drawn in the order its panels came down', () => {
  // last panel onto the third, those two onto the second, all three onto the first
  const w = new World(strip([[[2, 180]], [[1, 180]], [[0, 180]]]), { meshEdge: 10, gravity: false });
  assert.equal(drawnOff(w), 0, 'the open sheet is drawn where it is');
  run(w, 3);
  const h = heights(w), gaps = fromBelow(h).slice(1).map((f, i) => h[f] - h[fromBelow(h)[i]]);
  assert.deepEqual(fromBelow(h), [0, 2, 3, 1]);
  for (const g of gaps) assert.ok(g > 0.01 && g < 0.05, `layers ${g} mm apart`);   // 80 g/m² paper is 0.1 mm
  for (let v = 0; v < w.mesh.nV; v++) assert.ok(Math.abs(w.x[3 * v + 1] - w.x[1]) < 1e-6, 'the solved pose stays in one plane');
  assert.ok(w.stats().maxStrain < 1e-6);
  // the crease lines move with their panel
  const L = w.creaseLines(), lift = Math.max(...L.positions.filter((_, i) => i % 3 === 1)) - w.x[1];
  assert.ok(Math.abs(lift - (Math.max(...h) - h[0])) < 1e-4, `lines lifted ${lift} mm`);
});

test('layers: the order follows the way folded, and an unfolded sheet is drawn as solved', () => {
  const w = new World(strip([[[0, 180]], [[1, -180]], [[2, 180]], [[2, 0]], [[1, 0]], [[0, 0]], [[0, -180]]], 'VMV'), { meshEdge: 10, gravity: false });
  run(w, 3);
  assert.deepEqual(fromBelow(heights(w)), [0, 1, 2, 3]);
  run(w, 6);
  assert.equal(drawnOff(w), 0, 'open again');
  run(w, 7);
  assert.ok(heights(w)[1] < heights(w)[0], 'folded the other way, the panel lies underneath');
});

test('layers: a document that starts folded, and a restored snapshot, keep the order', async () => {
  const flat = strip([[[2, 0]], [[1, 0]]], 'VMV');
  const crease = loadDocument(flat).assignment.map((/** @type {string} */ a, /** @type {number} */ e) => [e, a]).filter((/** @type {any[]} */ [, a]) => a === 'V' || a === 'M');
  const folded = await withInitialPose(flat, new Map(crease.map((/** @type {any[]} */ [e, a]) => [e, a === 'V' ? 180 : -180])));
  const start = new World(folded, { meshEdge: 10, gravity: false });
  assert.deepEqual(fromBelow(heights(start)), [0, 1, 2, 3]);

  const doc = strip([[[2, 180]], [[1, 180]], [[0, 180]]]);
  const a = new World(doc, { meshEdge: 10, gravity: false }), b = new World(doc, { meshEdge: 10, gravity: false });
  run(a, 3);
  b.restore(a.snapshot());
  assert.deepEqual(heights(b), heights(a));
});

test('layers: jitter around a finished flat fold does not swap its layers', () => {
  const w = new World(strip([[[2, 180]], [[1, 180]], [[0, 180]]]), { meshEdge: 10, gravity: false }), p = w.drivers.program;
  run(w, 3);
  const at = p.rho.map((a, e) => (Math.abs(a) > 3 ? e : -1)).filter((e) => e >= 0);
  const before = Int8Array.from(p.layers.side);
  for (const d of [0.3, -0.3, 0.2, 0]) {   // degrees, as the loop solver leaves them near a flat vertex
    for (const [k, e] of [...at].entries()) p.rho[e] = Math.PI + (k % 2 ? -d : d) * Math.PI / 180;
    p.followLayers(p.facePoses(p.rho));
    assert.deepEqual(p.layers.side, before);
  }
});

test('layers: a last frame of solver error before landing does not decide the order', () => {
  const w = new World(strip([[[0, 180], [1, -180], [2, 180]]], 'VMV'), { meshEdge: 10, gravity: false }), p = w.drivers.program;
  const crease = p.rho.map((_, e) => (w.doc.assignment[e] === 'V' ? 1 : w.doc.assignment[e] === 'M' ? -1 : 0));
  for (const a of [120, 150, 170, 178, 180.03, 180]) {   // degrees; the last but one is past flat, on the wrong side
    crease.forEach((s, e) => { p.rho[e] = s * a * Math.PI / 180; });
    p.followLayers(p.facePoses(p.rho));
  }
  const at = p.layers.offsets(), height = p.layers.faces.map((f) => at?.get(f)?.[1] ?? 0);
  assert.deepEqual(height.map((_, i) => i).sort((a, b) => height[a] - height[b]), [0, 1, 2, 3]);
});
