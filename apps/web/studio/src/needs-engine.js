// @ts-check
// Which controls the preview engine cannot run: it poses rigid sheets, so wind, slides and anything
// that would tear a glued, pinned or tied join apart needs the paper engine.

/**
 * @param {any} json sheet document
 * @param {string} id control id
 * @returns {boolean} true when only the paper engine can move this control
 */
export function needsPhysics(json, id) {
  const c = (json['pliego:controls'] || []).find((x) => x.id === id);
  if (!c) return false;
  if (c.kind === 'wind') return true;
  const joins = json['pliego:joins'] || [];
  // every mechanism this control moves, directly or through `ride` (spec §5.18), moves its sheets
  // in the preview; a join between two of those sheets moves with them
  const mechs = json['pliego:mechanisms'] || [];
  const byId = new Map(mechs.map((m) => [m.id, m]));
  const onControl = (m, depth = 0) => (m.control || m.angle_control) === id ||
    (m.ride !== undefined && byId.has(m.ride) && depth < mechs.length && onControl(byId.get(m.ride), depth + 1));
  const driven = mechs.filter((m) => onControl(m));
  const moving = new Set(driven.flatMap((m) => m.sheets_moving || []));
  for (const m of driven) {
    if (m.type === 'slide') return true;
    if (joins.some((jn) => jn.mechanism === m.id)) return true;   // driven pins / sliders
  }
  return driven.length > 0 && joins.some((jn) => (jn.type === 'glue' || jn.type === 'pivot' || jn.type === 'string') && jn.a && jn.b &&
    moving.has(jn.a.sheet) !== moving.has(jn.b.sheet || ''));
}
