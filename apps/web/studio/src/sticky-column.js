// @ts-check
// The viewer column stays on screen while the panels beside it scroll. A column taller than the
// window sticks by its foot instead of its head, so the object's description can always be reached.

/** The sticky `top` in px. @param {number} height column @param {number} view window @param {number} bar status bar */
export const stickyTop = (height, view, bar, gap = 14) => Math.min(gap, view - bar - gap - height);

/** @param {HTMLElement} col @param {HTMLElement} bar */
export function stickColumn(col, bar) {
  const place = () => { col.style.top = `${stickyTop(col.offsetHeight, globalThis.innerHeight, bar.offsetHeight)}px`; };
  if (typeof ResizeObserver === 'function') { const seen = new ResizeObserver(place); seen.observe(col); seen.observe(bar); }   // the bar wraps on narrow windows
  globalThis.addEventListener('resize', place);
  place();
}
