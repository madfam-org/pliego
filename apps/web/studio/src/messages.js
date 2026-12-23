// @ts-check
// What the studio tells the visitor: the notice above the viewer (with "Try again" when a retry
// makes sense), the short status message, and the busy chip over the paper. Messages are kept as
// i18n keys, so a language change rewrites the ones on screen.

/** @typedef {ReturnType<typeof import('../../shared/i18n.js').createI18n>} I18n */
/** @typedef {{key: string, vars?: Record<string, string|number>} | null} Message */

export const STATUS_MS = 6000;

/**
 * @param {I18n} i18n
 * @param {{notice: HTMLElement, noticeText: HTMLElement, retry: HTMLElement, status: HTMLElement, busy: HTMLElement, region: HTMLElement}} el
 */
export function createMessages(i18n, el) {
  /** @type {Message} */ let noticed = null;
  /** @type {Message} */ let said = null;
  /** @type {(() => void) | null} */ let onRetry = null;
  /** @type {ReturnType<typeof setTimeout> | undefined} */ let timer;
  const text = (/** @type {Message} */ m) => (m ? i18n.t(m.key, m.vars) : '');
  const draw = () => {
    el.noticeText.textContent = text(noticed);
    el.notice.hidden = !noticed;
    el.retry.hidden = !onRetry;
    el.status.textContent = text(said);
  };
  el.retry.addEventListener('click', () => { const again = onRetry; if (again) { el.region.focus({ preventScroll: true }); again(); } });   // the button is about to go
  return {
    /** The notice above the viewer; no key clears it. `retry` adds the "Try again" button. */
    notice(key = '', vars = undefined, retry = null) { noticed = key ? { key, vars } : null; onRetry = key ? retry : null; draw(); },
    get noticed() { return noticed; },
    /** A short message. News (`brief`) clears itself; work in progress and failures stay. */
    status(key = '', vars = undefined, brief = false) {
      clearTimeout(timer);
      said = key ? { key, vars } : null;
      if (key && brief) timer = setTimeout(() => { said = null; draw(); }, STATUS_MS);
      draw();
    },
    /** The chip over the paper while a document is on its way. */
    busy(on) { el.busy.hidden = !on; el.region.setAttribute('aria-busy', String(!!on)); },
    relabel: draw,
  };
}
