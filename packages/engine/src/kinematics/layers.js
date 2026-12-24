// @ts-check
/**
 * Layer order of rigidly folded paper, for drawing only (KinematicProgram, engine.md §4).
 *
 * A finished flat fold is solved at exactly 180°: its layers share one plane, and nothing in that
 * pose says which of them is on top. The way there does. `LayerOrder` watches the faces' rigid
 * poses frame by frame. Two faces joined by a crease lie the way it folds (valley: front on front).
 * Any other two that overlap keep the side they came together on until they clearly part again: a
 * flat pose is singular, and the loop solver leaves its creases a few tenths of a degree to either
 * side of 180°. `offsets()` turns those pairs into ranks per stack and gives each face a shift along
 * the stack's normal, below the caliper of paper, that a depth test can resolve. The solved pose,
 * contact and stats() never see it.
 */
import { earClip } from '../triangulate.js';
import { flat3 } from './facetree.js';

/** @typedef {{R:number[], t:number[]}} Pose rigid transform of a face from flat coordinates (u, 0, −v) */

/** In one plane: every corner within this share of the program's size (0.01 mm on a 150 mm square). */
const PLANE_TOL = 5e-5;
/** Still together: every corner within this share of the size (4 mm on a 150 mm square) … */
const NEAR_TOL = 0.02;
/** … and the faces within 2.6° of parallel. */
const NEAR_COS = 0.999;
/** Clearly apart, for telling sides (0.06 mm on a 150 mm square): the last frame before a landing can be all solver error. */
const CLEAR = 3e-4;
/** Poses looked back through for one that shows two faces clearly apart. */
const PAST = 8;
/** Distance between two drawn layers, as a share of the program's size (0.04 mm on a 150 mm square). */
const LAYER_GAP = 2e-4;
/** Overlaps smaller than this share of size² are shared creases and corners, not layers. */
const AREA_MIN = 1e-5;
/** `side` of a pair in one plane whose faces do not overlap. */
const BESIDE = 2;

export class LayerOrder {
  /** @param {any} doc loaded document @param {number[]} sheets the sheets the program poses */
  constructor(doc, sheets) {
    /** @type {number[]} document faces, ascending */
    this.faces = [];
    for (let f = 0; f < doc.nF; f++) if (sheets.includes(doc.fSheet[f])) this.faces.push(f);
    /** corners per face, flat [u, z, …] */
    this.poly = this.faces.map((f) => doc.faces[f].flatMap((/** @type {number} */ v) => { const p = flat3(doc, v); return [p[0], p[2]]; }));
    /** triangles per face (flat xz, positive orientation), made when the face first meets another @type {(number[][]|null)[]} */
    this.tris = this.faces.map(() => null);
    this.size = Math.max(1e-9, ...sheets.map((s) => {
      const lo = [Infinity, Infinity], hi = [-Infinity, -Infinity];
      this.faces.forEach((f, i) => { if (doc.fSheet[f] === s) this.poly[i].forEach((x, k) => { lo[k % 2] = Math.min(lo[k % 2], x); hi[k % 2] = Math.max(hi[k % 2], x); }); });
      return Math.hypot(hi[0] - lo[0], hi[1] - lo[1]);
    }));
    /** corners of each face in the current pose, flat [x, y, z, …] */
    this.corners = this.poly.map((p) => new Float64Array(p.length / 2 * 3));
    /**
     * Per pair i < j at i·n + j: 0 when apart; +1 when together with j on the front (+normal) side
     * of i, −1 with j on its back; BESIDE when in one plane without overlapping.
     */
    this.side = new Int8Array(this.faces.length ** 2);
    /** crease shared by a pair, same key @type {Map<number, number>} */
    this.hinge = new Map();
    const at = new Map(this.faces.map((f, i) => [f, i]));
    for (let e = 0; e < doc.nE; e++) {
      const i = at.get(doc.edgeFaces[2 * e]), j = at.get(doc.edgeFaces[2 * e + 1]);
      if (i !== undefined && j !== undefined && i !== j) this.hinge.set(Math.min(i, j) * this.faces.length + Math.max(i, j), e);
    }
    /** the latest poses, newest first; never written to @type {Pose[][]} */
    this.past = [];
    /** offsets() of the current pose, once asked for @type {Map<number, number[]>|null|undefined} */
    this.shift = undefined;
  }

  /**
   * Follow the faces to their next pose.
   * @param {Map<number, Pose>} T pose per document face
   * @param {ArrayLike<number>} rho fold angle per document edge
   * @param {() => Map<number, Pose>} opened the same pose with its flat folds a little open: decides
   *   the side of faces already together at the first update, which nobody saw arrive
   */
  update(T, rho, opened) {
    const n = this.faces.length, now = this.faces.map((f) => /** @type {Pose} */(T.get(f))), last = this.past[0];
    const still = now.map((p, i) => !!last && samePose(p, last[i]));
    if (still.every(Boolean)) return;
    now.forEach((p, i) => { if (p && !still[i]) place(p, this.poly[i], this.corners[i]); });
    const plane = PLANE_TOL * this.size, near = NEAR_TOL * this.size, side = this.side;
    /** @type {Pose[]} */ let open;
    const ajar = () => { if (!open) { const O = opened(); open = this.faces.map((f) => /** @type {Pose} */(O.get(f))); } return open; };
    for (let i = 0; i < n; i++) {
      if (!now[i]) continue;
      for (let j = i + 1; j < n; j++) {
        if (!now[j] || (still[i] && still[j])) continue;
        const key = i * n + j, off = this.apart(now[i], now[j], j, near);
        // decided on landing in one plane, forgotten on clearly leaving it
        if (off > near) side[key] = 0;
        else if (off > plane) { if (side[key] === BESIDE) side[key] = 0; }
        else if (!side[key]) side[key] = this.land(i, j, now, rho[this.hinge.get(key) ?? -1], ajar);
      }
    }
    this.past = [now, ...this.past.slice(0, PAST - 1)];
    this.shift = undefined;
  }

  /**
   * The side on which face j has just landed in face i's plane.
   * @param {number} i @param {number} j @param {Pose[]} now
   * @param {number|undefined} fold angle of the crease between them, if they share one @param {() => Pose[]} ajar see `opened`
   */
  land(i, j, now, fold, ajar) {
    if (fold !== undefined) return Math.abs(fold) < Math.PI / 2 ? BESIDE : fold < 0 ? -1 : 1;
    const p = this.meet(i, j, now[i], now[j]);
    if (!p) return BESIDE;
    const q = flatOf(now[j], worldOf(now[i], p));
    let h = 0;
    for (const P of this.past) {
      const g = heightOver(P[i], P[j], p, q);
      if (Math.abs(g) > Math.abs(h)) h = g;
      if (Math.abs(h) > CLEAR * this.size) break;
    }
    if (Math.abs(h) < 1e-9 * this.size) { const open = ajar(); h = heightOver(open[i], open[j], p, q); }
    return h < 0 ? -1 : 1;   // no way to tell: the later face (a later sheet) on the front
  }

  /** Distance of face j's farthest corner from face i's plane; anything beyond `most` (Infinity when not parallel) once it passes that. @param {Pose} a @param {Pose} b @param {number} j @param {number} most */
  apart(a, b, j, most) {
    const nx = a.R[1], ny = a.R[4], nz = a.R[7], C = this.corners[j], d = nx * a.t[0] + ny * a.t[1] + nz * a.t[2];
    let off = Math.abs(nx * b.R[1] + ny * b.R[4] + nz * b.R[7]) < NEAR_COS ? Infinity : 0;
    for (let k = 0; off <= most && k < C.length; k += 3) off = Math.max(off, Math.abs(nx * C[k] + ny * C[k + 1] + nz * C[k + 2] - d));
    return off;
  }

  /** A point well inside the overlap of faces i and j (flat xz of face i), or null. @param {number} i @param {number} j @param {Pose} a @param {Pose} b */
  meet(i, j, a, b) {
    const A = this.trianglesOf(i), B = this.trianglesOf(j).map((t) => {
      const q = [];
      for (let k = 0; k < 6; k += 2) {
        const w = [0, 1, 2].map((r) => b.R[3 * r] * t[k] + b.R[3 * r + 2] * t[k + 1] + b.t[r] - a.t[r]);
        q.push(a.R[0] * w[0] + a.R[3] * w[1] + a.R[6] * w[2], a.R[2] * w[0] + a.R[5] * w[1] + a.R[8] * w[2]);
      }
      return positive(q);
    });
    let best = AREA_MIN * this.size * this.size, at = null;
    for (const s of A) for (const t of B) {
      const c = clip(s, t);
      if (c.length < 6) continue;
      const g = areaCentroid(c);
      if (g[0] > best) { best = g[0]; at = [g[1], g[2]]; }
    }
    return at;
  }

  /** @param {number} i @returns {number[][]} */
  trianglesOf(i) {
    const known = this.tris[i];
    if (known) return known;
    const P = positive(this.poly[i]), T = earClip(P), out = [];
    for (let k = 0; k < T.length; k += 3) out.push([T[k], T[k + 1], T[k + 2]].flatMap((v) => [P[2 * v], P[2 * v + 1]]));
    return (this.tris[i] = out);
  }

  /**
   * Shift per document face (world frame of the last update) that sets the layers of every flat
   * stack apart. In each stack the lowest-numbered face stays where it is. Null while nothing overlaps.
   * @returns {Map<number, number[]>|null}
   */
  offsets() {
    if (this.shift === undefined) this.shift = this.stack();
    return this.shift;
  }

  /** @returns {Map<number, number[]>|null} */
  stack() {
    const n = this.faces.length, P = this.past[0], plane = PLANE_TOL * this.size;
    if (!P) return null;
    /** @type {Map<number, [number, number][]>} face → [other face, +1 when the other is on this one's front] */
    const near = new Map();
    const link = (/** @type {number} */ i, /** @type {number} */ j, /** @type {number} */ s) => { const l = near.get(i); if (l) l.push([j, s]); else near.set(i, [[j, s]]); };
    for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) {
      const s = this.side[i * n + j];
      if (!s || s === BESIDE || this.apart(P[i], P[j], j, plane) > plane) continue;   // apart, however little: drawn as solved
      link(i, j, s);
      link(j, i, facing(P[i], P[j]) ? -s : s);
    }
    if (!near.size) return null;
    /** @type {Map<number, number[]>} */ const out = new Map();
    const done = new Set();
    for (const root of [...near.keys()].sort((a, b) => a - b)) {
      if (done.has(root)) continue;
      // the stack, and for each face the ones over it along the root's normal
      const stack = [root], over = new Map(), under = new Map();
      done.add(root);
      for (let q = 0; q < stack.length; q++) {
        const i = stack[q], up = facing(P[root], P[i]) ? 1 : -1, list = [];
        for (const [j, s] of /** @type {[number, number][]} */(near.get(i))) {
          if (!done.has(j)) { done.add(j); stack.push(j); }
          if (s * up > 0) { list.push(j); under.set(j, (under.get(j) ?? 0) + 1); }
        }
        over.set(i, list);
      }
      // longest path from below; faces woven over and under each other have no order: the least covered goes first
      const rank = new Map(stack.map((i) => [i, 0])), left = new Set([...stack].sort((a, b) => a - b));
      while (left.size) {
        let next = -1, least = Infinity;
        for (const i of left) { const u = under.get(i) ?? 0; if (u < least) { least = u; next = i; } if (!u) break; }
        left.delete(next);
        for (const j of over.get(next)) if (left.has(j)) { under.set(j, under.get(j) - 1); rank.set(j, Math.max(rank.get(j), rank.get(next) + 1)); }
      }
      const N = P[root].R, gap = LAYER_GAP * this.size, base = rank.get(root);
      for (const i of stack) { const h = (rank.get(i) - base) * gap; if (h) out.set(this.faces[i], [N[1] * h, N[4] * h, N[7] * h]); }
    }
    return out.size ? out : null;
  }

  /** State for World.snapshot(). */
  state() { return { side: Int8Array.from(this.side), past: this.past }; }

  /** @param {ReturnType<LayerOrder['state']>|undefined} s none: a snapshot from before layers were kept */
  restore(s) {
    if (s) this.side.set(s.side); else this.side.fill(0);
    this.past = s ? s.past : [];
    this.past[0]?.forEach((p, i) => { if (p) place(p, this.poly[i], this.corners[i]); });
    this.shift = undefined;
  }
}

/** @param {Pose|undefined} a @param {Pose|undefined} b */
const samePose = (a, b) => a === b || (!!a && !!b && a.R.every((x, i) => x === b.R[i]) && a.t.every((x, i) => x === b.t[i]));

/** World corners of a posed face. @param {Pose} p @param {number[]} poly flat xz @param {Float64Array} out */
function place(p, poly, out) {
  for (let k = 0, o = 0; k < poly.length; k += 2) for (let r = 0; r < 3; r++) out[o++] = p.R[3 * r] * poly[k] + p.R[3 * r + 2] * poly[k + 1] + p.t[r];
}

/** Do two faces of one plane show their fronts to the same side? @param {Pose} a @param {Pose} b */
const facing = (a, b) => a.R[1] * b.R[1] + a.R[4] * b.R[4] + a.R[7] * b.R[7] > 0;

/** @param {Pose} p @param {number[]} q flat xz @returns {number[]} world */
const worldOf = (p, q) => [0, 1, 2].map((r) => p.R[3 * r] * q[0] + p.R[3 * r + 2] * q[1] + p.t[r]);

/** @param {Pose} p @param {number[]} x world @returns {number[]} flat xz */
const flatOf = (p, x) => [0, 2].map((c) => p.R[c] * (x[0] - p.t[0]) + p.R[3 + c] * (x[1] - p.t[1]) + p.R[6 + c] * (x[2] - p.t[2]));

/** How far point q of face b stands off point p of face a, along a's normal. @param {Pose} a @param {Pose} b @param {number[]} p @param {number[]} q both flat xz */
function heightOver(a, b, p, q) {
  const x = worldOf(a, p), y = worldOf(b, q);
  return a.R[1] * (y[0] - x[0]) + a.R[4] * (y[1] - x[1]) + a.R[7] * (y[2] - x[2]);
}

/** @param {number[]} P flat polygon @returns {number[]} the same with positive signed area */
function positive(P) {
  let a = 0;
  for (let i = 0, j = P.length - 2; i < P.length; j = i, i += 2) a += P[j] * P[i + 1] - P[i] * P[j + 1];
  if (a >= 0) return P;
  const out = [];
  for (let i = P.length - 2; i >= 0; i -= 2) out.push(P[i], P[i + 1]);
  return out;
}

/** Convex clip (Sutherland–Hodgman) of triangle s by triangle t, both positive. @param {number[]} s @param {number[]} t */
function clip(s, t) {
  let P = s;
  for (let e = 0; e < 6 && P.length; e += 2) {
    const ax = t[e], ay = t[e + 1], dx = t[(e + 2) % 6] - ax, dy = t[(e + 3) % 6] - ay, Q = [];
    for (let i = 0; i < P.length; i += 2) {
      const k = (i + 2) % P.length, x = P[i], y = P[i + 1], u = P[k], v = P[k + 1];
      const h0 = dx * (y - ay) - dy * (x - ax), h1 = dx * (v - ay) - dy * (u - ax);
      if (h0 >= 0) Q.push(x, y);
      if ((h0 >= 0) !== (h1 >= 0)) { const f = h0 / (h0 - h1); Q.push(x + f * (u - x), y + f * (v - y)); }
    }
    P = Q;
  }
  return P;
}

/** [area, centroid x, centroid y] of a convex polygon. @param {number[]} P */
function areaCentroid(P) {
  let a = 0, x = 0, y = 0;
  for (let i = 2; i + 3 < P.length; i += 2) {
    const c = ((P[i] - P[0]) * (P[i + 3] - P[1]) - (P[i + 2] - P[0]) * (P[i + 1] - P[1])) / 2;
    a += c; x += c * (P[0] + P[i] + P[i + 2]) / 3; y += c * (P[1] + P[i + 1] + P[i + 3]) / 3;
  }
  return a > 0 ? [a, x / a, y / a] : [0, 0, 0];
}
