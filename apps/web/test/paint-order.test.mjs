// @ts-check
// Canvas 2D fallback: paper folded flat is painted layer by layer (render/paint-order.js).

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { overlap, settleLayers } from '../studio/src/render/paint-order.js';

/** `layers` sheets of 100 × 100 at the given heights, each a grid turned by its own angle, seen from `eye` with a plain perspective. */
function scene(heights, eye, n = 6) {
  const P = [], I = [], layer = [];
  heights.forEach((y, l) => {
    const base = P.length / 3, c = Math.cos(l * 0.7), s = Math.sin(l * 0.7);
    for (let j = 0; j <= n; j++) for (let i = 0; i <= n; i++) { const u = (i / n - 0.5) * 100, v = (j / n - 0.5) * 100; P.push(c * u - s * v, y, s * u + c * v); }
    for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) { const a = base + j * (n + 1) + i; I.push(a, a + 1, a + n + 2, a, a + n + 2, a + n + 1); layer.push(l, l); }
  });
  // camera at `eye` looking at the origin
  const len = Math.hypot(...eye), f = eye.map((x) => -x / len), r0 = [-f[2], 0, f[0]], rl = Math.hypot(...r0), r = r0.map((x) => x / rl);
  const up = [r[1] * f[2] - r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1] - r[1] * f[0]];
  const sx = [], sy = [], w = [];
  for (let v = 0; v < P.length; v += 3) {
    const d = [P[v] - eye[0], P[v + 1] - eye[1], P[v + 2] - eye[2]], dot = (q) => q[0] * d[0] + q[1] * d[1] + q[2] * d[2];
    w.push(dot(f)); sx.push(300 + 600 * dot(r) / dot(f)); sy.push(300 - 600 * dot(up) / dot(f));
  }
  const depth = layer.map((_, t) => w[I[3 * t]] + w[I[3 * t + 1]] + w[I[3 * t + 2]]);
  const order = Uint32Array.from(layer, (_, t) => t).sort((a, b) => depth[b] - depth[a]);
  return { P, I, sx, sy, eye, radius: 75, layer, order };
}

/** Overlapping pairs painted with the hidden layer on top. */
function wrong(s, order) {
  const tri = (t) => [0, 1, 2].flatMap((k) => [s.sx[s.I[3 * t + k]], s.sy[s.I[3 * t + k]]]);
  const top = s.eye[1] > 0 ? 1 : -1;
  let n = 0;
  for (let a = 0; a < order.length; a++) for (let b = a + 1; b < order.length; b++) {
    const p = order[a], q = order[b];
    if ((s.P[3 * s.I[3 * p] + 1] - s.P[3 * s.I[3 * q] + 1]) * top > 0 && overlap(tri(p), tri(q))) n++;
  }
  return n;
}

test('layers a hair apart are painted from the back, from above and from below', () => {
  for (const eye of [[60, 180, 220], [60, -180, 220]]) {
    const s = scene([0, 0.04, 0.08, 0.12], eye);
    assert.ok(wrong(s, s.order) > 100, 'depth of the centres alone gets this wrong');
    const out = settleLayers(s.order, s);
    assert.equal(wrong(s, out), 0);
    assert.deepEqual([...out].sort((a, b) => a - b), [...s.order].sort((a, b) => a - b), 'every triangle once');
  }
});

test('a single sheet, and sheets well apart, keep their depth order', () => {
  const one = scene([0], [60, 180, 220]);
  assert.equal(settleLayers(one.order, one), one.order);
  const far = scene([0, 40], [60, 180, 220]);
  assert.equal(settleLayers(far.order, far), far.order);
});

test('triangles that only share an edge do not overlap', () => {
  assert.equal(overlap([0, 0, 10, 0, 0, 10], [10, 0, 10, 10, 0, 10]), false);
  assert.equal(overlap([0, 0, 10, 0, 0, 10], [1, 1, 11, 1, 1, 11]), true);
  assert.equal(overlap([0, 0, 10, 0, 0, 10], [20, 0, 30, 0, 20, 10]), false);
});
