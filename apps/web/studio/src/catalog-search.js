// @ts-check
// Finding an object in the catalog: every typed word must appear in the object's name (in any of
// its languages), slug, tags or summary. Accents and case do not count ("papalotl" = "Papálotl").

/** @param {unknown} s */
export const foldText = (s) => String(s ?? '').normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();

const texts = (v) => (v && typeof v === 'object' ? Object.values(v) : [v]);

/** @param {{slug: string, title?: any, summary?: any, tags?: string[]}} item @param {string} query */
export function matchesQuery(item, query) {
  const words = foldText(query).split(/\s+/).filter(Boolean);
  if (!words.length) return true;
  const hay = foldText([item.slug, item.slug.replace(/-/g, ' '), ...texts(item.title), ...texts(item.summary), ...(item.tags || [])].join('\n'));
  return words.every((w) => hay.includes(w));
}

/**
 * Hide the rows that do not match and say how many do. Rows are hidden, not rebuilt, so previews
 * already loaded stay loaded and focus stays where it was.
 * @param {{list: HTMLElement, count: HTMLElement, none: HTMLElement}} el
 * @param {any[]} items the items the list was rendered from, in order
 * @param {string} query @param {{t: (key: string, vars?: any) => string}} i18n
 */
export function filterRows(el, items, query, i18n) {
  let n = 0;
  items.forEach((it, i) => {
    const row = /** @type {HTMLElement|undefined} */ (el.list.children[i]);
    const hit = matchesQuery(it, query);
    if (row) row.hidden = !hit;
    if (hit) n++;
  });
  const total = items.length;
  el.count.textContent = !total ? '' : query.trim() ? i18n.t('catalog.matches', { n, total }) : i18n.t('catalog.count', { n: total });
  el.none.hidden = !total || n > 0;
}
