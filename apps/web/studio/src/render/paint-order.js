// @ts-check
// Paint order of stacked layers for the Canvas 2D fallback. Sorting triangles by the depth of their
// centres is right for things well apart and wrong for paper folded flat: there the depth across one
// triangle differs far more than the distance between two layers. `settleLayers` keeps the depth
// order and only makes sure that where two nearly parallel triangles overlap on screen a hair apart,
// the one behind is painted first.

/** Triangles this close to parallel (2.6°) … */
const PARALLEL = 0.999;
/** … and nearer than this share of the scene's radius are layers; anything else has a usable depth. */
const NEAR = 0.1;
/** Least overlap on screen, in canvas pixels: neighbours that share an edge do not overlap. */
const OVERLAP_PX = 0.5;

/**
 * Do two screen triangles overlap by more than a sliver? Separating-axis test over their six edges.
 * @param {ArrayLike<number>} a six coordinates @param {ArrayLike<number>} b
 */
export function overlap(a, b) {
  for (let s = 0; s < 2; s++) {
    const p = s ? b : a;
    for (let i = 0; i < 6; i += 2) {
      const j = (i + 2) % 6, ex = p[j] - p[i], ey = p[j + 1] - p[i + 1], l = Math.hypot(ex, ey);
      if (l < 1e-9) return false;
      let a0 = Infinity, a1 = -Infinity, b0 = Infinity, b1 = -Infinity;
      for (let k = 0; k < 6; k += 2) {
        const u = (ex * a[k + 1] - ey * a[k]) / l, v = (ex * b[k + 1] - ey * b[k]) / l;
        a0 = Math.min(a0, u); a1 = Math.max(a1, u); b0 = Math.min(b0, v); b1 = Math.max(b1, v);
      }
      if (Math.min(a1, b1) - Math.max(a0, b0) < OVERLAP_PX) return false;
    }
  }
  return true;
}

/**
 * @param {ArrayLike<number>} order triangles to paint, farthest first
 * @param {{P: ArrayLike<number>, I: ArrayLike<number>, sx: ArrayLike<number>, sy: ArrayLike<number>, eye: number[], radius: number}} s
 *   world positions, triangle corners, screen positions, viewer, radius of the scene
 * @returns {ArrayLike<number>} the same triangles, layers sorted out
 */
export function settleLayers(order, { P, I, sx, sy, eye, radius }) {
  const n = order.length, N = new Float64Array(3 * n), C = new Float64Array(3 * n), S = new Float64Array(6 * n), box = new Float64Array(4 * n);
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity, sum = 0;
  for (let k = 0; k < n; k++) {
    const t = order[k] * 3, a = I[t] * 3, b = I[t + 1] * 3, c = I[t + 2] * 3;
    const ux = P[b] - P[a], uy = P[b + 1] - P[a + 1], uz = P[b + 2] - P[a + 2], vx = P[c] - P[a], vy = P[c + 1] - P[a + 1], vz = P[c + 2] - P[a + 2];
    let nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;
    const l = (Math.hypot(nx, ny, nz) || 1) * ((eye[0] - P[a]) * nx + (eye[1] - P[a + 1]) * ny + (eye[2] - P[a + 2]) * nz < 0 ? -1 : 1);
    nx /= l; ny /= l; nz /= l;   // towards the viewer
    N[3 * k] = nx; N[3 * k + 1] = ny; N[3 * k + 2] = nz;
    for (let r = 0; r < 3; r++) C[3 * k + r] = (P[a + r] + P[b + r] + P[c + r]) / 3;
    box[4 * k] = box[4 * k + 1] = Infinity; box[4 * k + 2] = box[4 * k + 3] = -Infinity;
    for (let r = 0; r < 3; r++) {
      const x = sx[I[t + r]], y = sy[I[t + r]];
      S[6 * k + 2 * r] = x; S[6 * k + 2 * r + 1] = y;
      box[4 * k] = Math.min(box[4 * k], x); box[4 * k + 1] = Math.min(box[4 * k + 1], y);
      box[4 * k + 2] = Math.max(box[4 * k + 2], x); box[4 * k + 3] = Math.max(box[4 * k + 3], y);
    }
    x0 = Math.min(x0, box[4 * k]); y0 = Math.min(y0, box[4 * k + 1]); x1 = Math.max(x1, box[4 * k + 2]); y1 = Math.max(y1, box[4 * k + 3]);
    sum += box[4 * k + 2] - box[4 * k] + box[4 * k + 3] - box[4 * k + 1];
  }
  if (n < 2) return order;
  // buckets about one triangle wide; a pair is met in the bucket where its boxes begin to overlap
  const cell = Math.max(sum / (2 * n), (x1 - x0) / 128, (y1 - y0) / 128, 1), nx = Math.floor((x1 - x0) / cell) + 1;
  const col = (/** @type {number} */ x) => Math.floor((x - x0) / cell), row = (/** @type {number} */ y) => Math.floor((y - y0) / cell);
  /** @type {number[][]} */ const grid = [], behind = Array.from({ length: n }, () => /** @type {number[]} */([]));
  let found = false;
  for (let k = 0; k < n; k++) for (let j = row(box[4 * k + 1]); j <= row(box[4 * k + 3]); j++) for (let i = col(box[4 * k]); i <= col(box[4 * k + 2]); i++) {
    const at = j * nx + i, here = grid[at] || (grid[at] = []);
    for (const q of here) {
      const c = N[3 * k] * N[3 * q] + N[3 * k + 1] * N[3 * q + 1] + N[3 * k + 2] * N[3 * q + 2];
      if (c < PARALLEL || col(Math.max(box[4 * k], box[4 * q])) !== i || row(Math.max(box[4 * k + 1], box[4 * q + 1])) !== j) continue;
      let h = 0;   // how far k stands in front of q, midway between their planes
      for (let r = 0; r < 3; r++) h += (C[3 * k + r] - C[3 * q + r]) * (N[3 * k + r] + N[3 * q + r]) / 2;
      if (Math.abs(h) > NEAR * radius || Math.abs(h) < 1e-6 * radius) continue;
      if (!overlap(S.subarray(6 * k, 6 * k + 6), S.subarray(6 * q, 6 * q + 6))) continue;
      if (h > 0) behind[k].push(q); else { behind[q].push(k); found = true; }   // k comes later already
    }
    here.push(k);
  }
  if (!found) return order;
  const out = new Uint32Array(n), state = new Uint8Array(n), stack = [];
  let m = 0;
  for (let k = 0; k < n; k++) {
    if (state[k]) continue;
    stack.push(k);
    while (stack.length) {
      const t = stack[stack.length - 1];
      if (!state[t]) { state[t] = 1; for (const q of behind[t]) if (!state[q]) stack.push(q); } else { stack.pop(); if (state[t] === 1) { state[t] = 2; out[m++] = order[t]; } }
    }
  }
  return out;
}
