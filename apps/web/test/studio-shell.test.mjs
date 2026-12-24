// The studio's shell: catalog search, the link home, the language in the address, messages, camera
// framing and the paper tint of the crease pattern.

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { matchesQuery, filterRows } from '../studio/src/catalog-search.js';
import { homeHref } from '../studio/src/home-link.js';
import { createMessages } from '../studio/src/messages.js';
import { needsPhysics } from '../studio/src/needs-engine.js';
import { sheetTint, LINE_STYLE } from '../studio/src/diagram.js';
import { loadCatalog, normalizeCatalog } from '../studio/src/data.js';
import { keepFocus, paramText } from '../studio/src/panels.js';
import { OrbitCamera } from '../studio/src/render/camera.js';
import { stickyTop } from '../studio/src/sticky-column.js';
import { overlayStale } from '../studio/src/frame-loop.js';
import { carryLang, createI18n, syncLangQuery } from '../shared/i18n.js';
import { STUDIO_STRINGS } from '../studio/src/strings.js';

const crane = { slug: 'paper-crane', title: { en: 'Paper crane', es: 'Grulla de papel' }, summary: 'A bird from one square.', tags: ['traditional'] };
const picado = { slug: 'papel-picado', title: { en: 'Papel picado', es: 'Papel picado' }, summary: 'Cut tissue banner with a papálotl.', tags: ['papercut'] };

test('catalog search: every word, any language, accents and case ignored', () => {
  for (const q of ['', '  ', 'crane', 'CRANE', 'grulla', 'papel grulla', 'paper-crane', 'traditional', 'one square']) assert.ok(matchesQuery(crane, q), q);
  for (const q of ['picado', 'crane picado', 'zzz']) assert.ok(!matchesQuery(crane, q), q);
  assert.ok(matchesQuery(picado, 'papalotl'));
  assert.ok(matchesQuery(picado, 'papálotl'));
});

test('catalog search hides rows in place, counts them and says when nothing matches', () => {
  const i18n = createI18n(STUDIO_STRINGS, 'en');
  const el = { list: { children: [{ hidden: false }, { hidden: false }] }, count: { textContent: '' }, none: { hidden: true } };
  filterRows(el, [crane, picado], 'crane', i18n);
  assert.deepEqual(el.list.children.map((r) => r.hidden), [false, true]);
  assert.equal(el.count.textContent, '1 of 2 objects');
  assert.equal(el.none.hidden, true);
  filterRows(el, [crane, picado], 'zzz', i18n);
  assert.equal(el.none.hidden, false);
  filterRows(el, [crane, picado], '', i18n);
  assert.equal(el.count.textContent, '2 objects');
  assert.deepEqual(el.list.children.map((r) => r.hidden), [false, false]);
  filterRows({ ...el, list: { children: [] } }, [], '', i18n);   // an empty catalog has its own message
  assert.equal(el.none.hidden, true);
});

test('the link home leaves the app host, whose / redirects back to the studio', () => {
  assert.equal(homeHref({ protocol: 'https:', hostname: 'pliego-app.madfam.io' }, 'es'), 'https://pliego.madfam.io/?lang=es');
  assert.equal(homeHref({ protocol: 'https:', hostname: 'pliego.madfam.io' }, 'es'), '../');
  assert.equal(homeHref({ protocol: 'http:', hostname: 'localhost' }, 'en'), '../');
  assert.equal(homeHref({ protocol: 'https:', hostname: 'pliego.madfam.io', search: '?slug=a&lang=es' }, 'es'), '../?lang=es');
});

test('links to other pages keep the language only when this address names one', () => {
  assert.equal(carryLang('/studio/', 'es', '?lang=es'), '/studio/?lang=es');
  assert.equal(carryLang('/studio/?slug=bird-base&play=1', 'fr', '?utm=x&lang=es'), '/studio/?slug=bird-base&play=1&lang=fr');
  assert.equal(carryLang('/studio/?slug=bird-base&play=1&lang=fr', 'pt', '?lang=pt'), '/studio/?slug=bird-base&play=1&lang=pt');
  assert.equal(carryLang('/#open', 'es', '?lang=es'), '/?lang=es#open');
  for (const href of ['/', '/studio/', '/studio/?slug=bird-base&play=1']) assert.equal(carryLang(href, 'es', ''), href);
});

test('a ?lang= in the address follows the language chosen; an address without one stays as it is', () => {
  const calls = [];
  const saved = { location: globalThis.location, history: globalThis.history };
  const at = (href) => Object.assign(globalThis, { location: { href }, history: { state: null, replaceState: (_s, _t, u) => calls.push(String(u)) } });
  try {
    at('https://x.test/studio/?slug=a&lang=en#width=2'); syncLangQuery('es');
    at('https://x.test/studio/?slug=a'); syncLangQuery('es');
    at('https://x.test/?lang=es'); syncLangQuery('es');
  } finally { Object.assign(globalThis, saved); }
  assert.deepEqual(calls, ['https://x.test/studio/?slug=a&lang=es#width=2']);
});

test('messages are kept as keys: a language change rewrites them, a retry runs once offered', () => {
  const node = () => ({ textContent: '', hidden: false, attrs: {}, on: {}, setAttribute(k, v) { this.attrs[k] = v; }, addEventListener(k, f) { this.on[k] = f; } });
  const el = { notice: node(), noticeText: node(), retry: node(), status: node(), busy: node(), region: { ...node(), focus() { this.focused = true; } } };
  const i18n = createI18n(STUDIO_STRINGS, 'en');
  const m = createMessages(i18n, /** @type {any} */ (el));
  let again = 0;
  m.notice('error.document', { error: '500' }, () => { again++; });
  assert.equal(el.noticeText.textContent, STUDIO_STRINGS.en['error.document'].replace('{error}', '500'));
  assert.equal(el.notice.hidden, false); assert.equal(el.retry.hidden, false);
  el.retry.on.click(); assert.equal(again, 1);
  i18n.setLang('es'); m.relabel();
  assert.equal(el.noticeText.textContent, STUDIO_STRINGS.es['error.document'].replace('{error}', '500'));
  m.notice(); assert.equal(el.notice.hidden, true); assert.equal(el.retry.hidden, true);
  m.busy(true); assert.equal(el.busy.hidden, false); assert.equal(el.region.attrs['aria-busy'], 'true');
  m.busy(false); assert.equal(el.region.attrs['aria-busy'], 'false');
});

/** Half the visible width and height at the target's distance. */
const reach = (c, aspect) => { const h = c.distance * Math.tan(c.fovy / 2); return [h * aspect, h]; };

test('the camera frames the whole object in a portrait view as well as in a wide one', () => {
  for (const aspect of [0.6, 0.9, 1, 1.8]) {
    const c = new OrbitCamera();
    c.fit([0, 0, 0], 100, aspect);
    const [w, h] = reach(c, aspect);
    assert.ok(Math.min(w, h) > 100, `aspect ${aspect}: ${Math.min(w, h).toFixed(1)} mm visible for a 100 mm radius`);
  }
  const wide = new OrbitCamera(), plain = new OrbitCamera();
  wide.fit([0, 0, 0], 100, 2); plain.fit([0, 0, 0], 100);
  assert.equal(wide.distance, plain.distance);   // a wide view frames as before
});

const luminance = (hex) => {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};
const contrast = (a, b) => { const [x, y] = [luminance(a), luminance(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };

test('every fold and cut line keeps 3:1 on every sheet colour, black and red paper included', () => {
  for (const sheet of ['#000000', '#c8102e', '#1d3a6e', '#2a5d9a', '#ffffff', '#f4efe6']) {
    for (const kind of ['outline', 'cut', 'mountain', 'valley', 'score', 'perforation']) {
      const ratio = contrast(LINE_STYLE[kind].stroke, sheetTint(sheet));
      assert.ok(ratio >= 3, `${kind} on ${sheet}: ${ratio.toFixed(2)}`);
    }
  }
  assert.equal(sheetTint('tomato'), sheetTint(''));   // not #rrggbb: plain paper
});

test('the catalog is asked for in the visitor\'s language, and in English when the API does not take it', async () => {
  const saved = globalThis.fetch;
  const asked = [];
  const answer = (status, body) => new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } });
  try {
    globalThis.fetch = /** @type {any} */ (async (url) => { asked.push(String(url)); return /lang=/.test(String(url)) ? answer(400, {}) : answer(200, { items: [crane] }); });
    const c = await loadCatalog('https://x.test/studio/', 'es');
    assert.equal(c.source, 'api');
    assert.deepEqual(asked, ['/api/v1/catalog?lang=es', '/api/v1/catalog']);
    asked.length = 0;
    await loadCatalog('https://x.test/studio/', 'en');
    assert.deepEqual(asked, ['/api/v1/catalog']);
  } finally { globalThis.fetch = saved; }
  assert.deepEqual(normalizeCatalog([{ slug: 'a', tags: ['x', 3] }], 'https://x.test/')[0].tags, ['x']);
});

test('a counted parameter is a bare number', () => {
  assert.equal(paramText(16, { step: 1, unit: 'count' }), '16');
});

test('the preview refuses wind and slides, and runs a plain fold', () => {
  const json = {
    'pliego:controls': [{ id: 'wind', kind: 'wind' }, { id: 'pull', kind: 'distance' }, { id: 'fold', kind: 'angle' }],
    'pliego:mechanisms': [{ id: 's', type: 'slide', control: 'pull', sheets_moving: ['a'] }, { id: 'l', type: 'leaf', control: 'fold', sheets_moving: ['b'] }],
  };
  assert.deepEqual(['wind', 'pull', 'fold', 'none'].map((id) => needsPhysics(json, id)), [true, true, false, false]);
});

test('the crease overlay is built again once its buffer went back to the Worker', () => {
  const shown = { positions: new Float32Array(6) };
  assert.equal(overlayStale(null, false), true);
  assert.equal(overlayStale(shown, false), false);
  assert.equal(overlayStale(shown, true), true);
  structuredClone(shown.positions, { transfer: [shown.positions.buffer] });   // what recycling does
  assert.equal(overlayStale(shown, false), true);
});

test('the camera frames a large object after a small one: the last limits do not apply', () => {
  const after = new OrbitCamera(), fresh = new OrbitCamera();
  after.fit([0, 0, 0], 15, 0.7);
  after.fit([0, 0, 0], 300, 0.7);
  fresh.fit([0, 0, 0], 300, 0.7);
  assert.equal(after.distance, fresh.distance);
  assert.ok(after.distance > 1000);
});

test('the viewer column sticks by its foot when it is taller than the window', () => {
  assert.equal(stickyTop(600, 900, 37), 14);
  const top = stickyTop(900, 600, 37);
  assert.equal(top + 900, 600 - 37 - 14);   // its last line rests above the status bar
});

test('focus returns to the same control after a rebuild, and is left alone when it was elsewhere', () => {
  const focused = [];
  const control = (name) => ({ focus: () => focused.push(name) });
  const box = { now: ['a', 'b'].map(control), querySelectorAll() { return this.now; } };
  const before = globalThis.document;
  globalThis.document = { activeElement: box.now[1] };
  try {
    const refocus = keepFocus(box, 'button');
    box.now = ['a2', 'b2'].map(control);
    refocus();
    assert.deepEqual(focused, ['b2']);
    globalThis.document.activeElement = control('outside');
    keepFocus(box, 'button')();
    assert.deepEqual(focused, ['b2']);
  } finally { globalThis.document = before; }
});
