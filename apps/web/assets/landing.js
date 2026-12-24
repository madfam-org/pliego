// @ts-check
// Landing and not-found page behaviour: apply the chosen language, wire the language buttons, and
// keep the language of a `?lang=` address in the links to the other pages.
// No analytics, no third-party requests.

import { carryLang, createI18n, LANG_EVENT } from '../shared/i18n.js';
import { LANDING_STRINGS } from './landing-strings.js';

const i18n = createI18n(LANDING_STRINGS);

function syncButtons() {
  for (const b of document.querySelectorAll('[data-lang-btn]')) {
    b.setAttribute('aria-pressed', String(b.getAttribute('data-lang-btn') === i18n.lang));
  }
  document.title = i18n.t(document.documentElement.dataset.titleKey || 'meta.title');
}

function syncLinks() {
  for (const a of document.querySelectorAll('a[href="/"], a[href^="/?"], a[href^="/studio/"]')) {
    a.setAttribute('href', carryLang(String(a.getAttribute('href')), i18n.lang));
  }
}

function init() {
  i18n.apply();
  syncButtons();
  syncLinks();
  document.documentElement.classList.remove('i18n-pending');
  for (const b of document.querySelectorAll('[data-lang-btn]')) {
    b.addEventListener('click', () => i18n.setLang(String(b.getAttribute('data-lang-btn'))));
  }
  document.addEventListener(LANG_EVENT, () => { syncButtons(); syncLinks(); });
}

init();
