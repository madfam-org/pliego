// @ts-check
// "About Pliego" from the studio. On the app host `/` redirects back to the studio, so the link has
// to name the landing's own host; everywhere else the landing is one level up.

/** @param {{protocol: string, hostname: string}} loc @param {string} lang */
export function homeHref(loc, lang) {
  const m = /^pliego-app\.(.+)$/.exec(loc.hostname);
  return m ? `${loc.protocol}//pliego.${m[1]}/?lang=${encodeURIComponent(lang)}` : '../';
}
