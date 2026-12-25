"""How the sheet engine spells a node's settings in Python: numbers, texts, points and lists.

Every value becomes a function of the counters ``c``. A formula may read a counter only where it
exists (``p`` inside a run of points, ``i`` in an item with a ``count``), so a graph that reads
one elsewhere is refused here, by name, and not in the sandbox.
"""

from __future__ import annotations

import math
import re

from hyperobject_graph import expression


class GraphError(ValueError):
    """A graph the sheet pack does not accept."""


COUNTERS = ("n", "s", "i", "j", "k", "p", "u", "v")
WORKINGS = tuple(f"w{number}" for number in range(1, 33))
RESERVED = frozenset({*COUNTERS, *WORKINGS, "c", "pliego", "math", "result", "mode", "range",
                      "float", "int", "str", "bool", "dict", "tuple", "list", "zip", "sorted",
                      "enumerate", "isinstance", "round", "min", "max", "abs", "len", "next",
                      "iter", "type", "param", "clamp"})
_SPEC = re.compile(r"^(d|,|,?\.\d{1,2}[fgeF%]|[fgn]|0\d{1,2}d)?$")
_PLACE = re.compile(r"\{(\d+)(?::([^{}]*))?\}|(\{\{)|(\}\})")
_LANGS = ("en", "es", "fr", "pt")
_MOST = 4000


def number(value, where: str) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value):
        raise GraphError(f"{where}: {value!r} is not a finite number")
    return float(value)


class Scope:
    """The names a formula may read, and the spelling of every kind of value."""

    def __init__(self, names: dict):
        self.names = names

    # ── formulas ──────────────────────────────────────────────────────────────

    def formula(self, source, where: str, seen: tuple) -> str:
        try:
            tree = expression.parse_expression(source, where)
        except expression.GraphCoreError as exc:
            raise GraphError(str(exc)) from None
        for name in sorted(expression.expression_names(tree)):
            if name not in self.names and name not in seen:
                raise GraphError(f"{where}: the formula reads {name!r}, which is not a value of "
                                 f"this graph or a counter here (counters: {sorted(seen)})")
        return self._spell(tree, seen)

    def _spell(self, tree, seen) -> str:
        head, rest = tree[0], tree[1:]
        if head == "number":
            return repr(rest[0])
        if head == "name":
            return f"c[{rest[0]!r}]" if rest[0] in seen else f"g_value({rest[0]!r})"
        if head == "call":
            values = ", ".join(self._spell(child, seen) for child in rest[1:])
            return f"g_call({rest[0]!r}, {values})"
        parts = [self._spell(child, seen) for child in rest if isinstance(child, tuple)]
        if head == "unary":
            return {"!": f"(not g_truth({parts[0]}))", "-": f"(-float({parts[0]}))",
                    "+": f"float({parts[0]})"}[rest[0]]
        if head in ("and", "or", "if"):
            return f"g_{head}({', '.join(parts)})"
        operator = rest[0]
        if operator in ("/", "%"):
            return f"g_{'div' if operator == '/' else 'mod'}({parts[0]}, {parts[1]})"
        if operator in ("==", "==="):
            return f"g_eq({parts[0]}, {parts[1]})"
        if operator in ("!=", "!=="):
            return f"(not g_eq({parts[0]}, {parts[1]}))"
        return f"(float({parts[0]}) {operator} float({parts[1]}))"

    def raw(self, value, where: str, seen: tuple) -> str:
        """A number or a truth value as an expression over ``c``, not checked to be finite."""
        if isinstance(value, bool):
            return repr(value)
        if isinstance(value, dict) and set(value) == {"expr"}:
            return self.formula(value["expr"], where, seen)
        if isinstance(value, dict) and set(value) == {"pick", "from"}:
            choices = self._choices(value["from"], where, lambda one, at: self.raw(one, at, seen))
            return f"g_pick({self.raw(value['pick'], where, seen)}, {choices}, {where!r})"
        return repr(number(value, where))

    def _choices(self, choices, where, spell) -> str:
        if not isinstance(choices, list) or not 1 <= len(choices) <= _MOST:
            raise GraphError(f"{where}: 'from' must list 1 to {_MOST} choices")
        return "[" + ", ".join(f"lambda: {spell(one, where)}" for one in choices) + "]"

    # ── one value ─────────────────────────────────────────────────────────────

    def value(self, kind: str, value, where: str, seen: tuple = ()) -> str:
        return getattr(self, f"_{kind}")(value, where, seen)

    def _float(self, value, where, seen) -> str:
        if value is None:
            return "None"
        if isinstance(value, dict):
            return f"lambda c: g_float({self.raw(value, where, seen)}, {where!r})"
        return f"lambda c: {number(value, where)!r}"

    def _count(self, value, where, seen) -> str:
        return f"lambda c: g_count({self.raw(value, where, seen)}, {where!r})"

    def _condition(self, value, where, seen) -> str:
        return "None" if value is None else f"lambda c: {self.raw(value, where, seen)}"

    def _name(self, value, where, seen) -> str:
        if not isinstance(value, str) or not value:
            raise GraphError(f"{where}: {value!r} is not a name")
        return repr(value)

    def _word(self, value, where, seen) -> str:
        if value is None:
            return "None"
        if isinstance(value, dict) and set(value) == {"pick", "from"}:
            def spell(one, at):
                if one is not None and not isinstance(one, str):
                    raise GraphError(f"{at}: {one!r} is not a word")
                return repr(one)
            return (f"lambda c: g_pick({self.raw(value['pick'], where, seen)}, "
                    f"{self._choices(value['from'], where, spell)}, {where!r})")
        if not isinstance(value, str):
            raise GraphError(f"{where}: {value!r} is not a word")
        return f"lambda c: {value!r}"

    def _text(self, value, where, seen) -> str:
        """(pieces, [values]): pieces per language when the graph gives several."""
        if value is None:
            return "None"
        if isinstance(value, str):
            value = {"text": value}
        if not isinstance(value, dict) or set(value) - {"text", "values", *_LANGS} \
                or ("text" in value) == ("en" in value):
            raise GraphError(f"{where}: a text is a string, or 'en' with 'es', 'fr' and 'pt'")
        given = value.get("values") or []
        filled = [self._filling(one, f"{where} value {at}", seen)
                  for at, one in enumerate(given, 1)]
        words = {lang: self._pieces(value[lang], where, len(given))
                 for lang in ("text", *_LANGS) if lang in value}
        pieces = words["text"] if "text" in words else \
            "{" + ", ".join(f"{lang!r}: {text}" for lang, text in words.items()) + "}"
        return f"({pieces}, [{', '.join(filled)}])"

    def _filling(self, value, where, seen) -> str:
        """What fills a place in a text: a number, or one of several words or texts."""
        if isinstance(value, dict) and set(value) == {"pick", "from"}:
            def spell(one, at):
                if isinstance(one, str):
                    return repr(one)
                if isinstance(one, dict) and "values" in one:
                    return f"g_text({self._text(one, at, seen)}, c)"
                if isinstance(one, dict) and not set(one) & {"expr", "pick"}:
                    if set(one) - set(_LANGS) or "en" not in one \
                            or not all(isinstance(text, str) for text in one.values()):
                        raise GraphError(f"{at}: {one!r} is not a text")
                    return repr(one)
                return self.raw(one, at, seen)
            return (f"lambda c: g_pick({self.raw(value['pick'], where, seen)}, "
                    f"{self._choices(value['from'], where, spell)}, {where!r})")
        return f"lambda c: {self.raw(value, where, seen)}"

    def _pieces(self, text, where, places: int) -> str:
        if not isinstance(text, str):
            raise GraphError(f"{where}: {text!r} is not a text")
        out, last = [], 0
        for match in _PLACE.finditer(text):
            out.append(text[last:match.start()])
            last = match.end()
            if match[3] or match[4]:
                out.append("{" if match[3] else "}")
                continue
            place, spec = int(match[1]), match[2] or ""
            if not 1 <= place <= places or not _SPEC.match(spec):
                raise GraphError(f"{where}: {match[0]} fills from no value here")
            out.append((place - 1, spec))
        out.append(text[last:])
        merged: list = []
        for part in out:
            if isinstance(part, str) and merged and isinstance(merged[-1], str):
                merged[-1] += part
            elif part != "":
                merged.append(part)
        return repr(merged)

    # ── points and lists of numbers ───────────────────────────────────────────

    def _numbers(self, value, where, seen, size) -> str:
        if value is None:
            return "None"
        if not isinstance(value, list) or len(value) != size:
            raise GraphError(f"{where}: needs {size} numbers")
        return "[" + ", ".join(self._float(one, where, seen) for one in value) + "]"

    def _point(self, value, where, seen) -> str:
        if value is None:
            return "None"
        if not isinstance(value, list) or len(value) != 2:
            raise GraphError(f"{where}: a point is [x, y]")
        return "(" + ", ".join(self._float(one, where, seen) for one in value) + ")"

    def _vector(self, value, where, seen) -> str:
        return self._numbers(value, where, seen, 3)

    def _turn(self, value, where, seen) -> str:
        return self._numbers(value, where, seen, 4)

    def _map(self, value, where, seen) -> str:
        return self._numbers(value, where, seen, 6)

    def _work(self, value, where, seen) -> str:
        if not isinstance(value, list) or len(value) > len(WORKINGS):
            raise GraphError(f"{where}: at most {len(WORKINGS)} workings")
        out = []
        for one, name in zip(value, WORKINGS, strict=False):
            out.append(f"lambda c: {self.raw(one, where, seen)}")
            seen = (*seen, name)
        return "[" + ", ".join(out) + "]"

    def _outline(self, value, where, seen) -> str:
        if not isinstance(value, list) or len(value) > _MOST:
            raise GraphError(f"{where}: points are a list")
        out = []
        for entry in value:
            if not isinstance(entry, dict):
                out.append(self._point(entry, where, seen))
                continue
            _keys(entry, {"repeat", "points"}, {"when", "work"}, where)
            work = entry.get("work") or []
            inner = (*seen, "p", *WORKINGS[:len(work)])
            out.append(_dict({
                "repeat": self._count(entry["repeat"], where, seen),
                "work": self._work(work, where, (*seen, "p")),
                **self._test(entry.get("when"), where, inner),
                "points": self._outline(entry["points"], where, inner)}))
        return "[" + ", ".join(out) + "]"

    # ── lists of things ───────────────────────────────────────────────────────

    def _loops(self, item, where, seen) -> tuple[dict, tuple]:
        """The counters, workings and condition of an item, and what its values may read."""
        counts = item.get("count", [])
        counts = counts if isinstance(counts, list) else [counts]
        if len(counts) > 3:
            raise GraphError(f"{where}: at most three counts, one inside the other")
        spelled = []
        for one, name in zip(counts, ("i", "j", "k"), strict=False):
            spelled.append(self._count(one, where, seen))
            seen = (*seen, name)
        work = item.get("work") or []
        out = {"count": "[" + ", ".join(spelled) + "]", "work": self._work(work, where, seen)}
        seen = (*seen, *WORKINGS[:len(work)])
        out.update(self._test(item.get("when"), where, seen))
        return out, seen

    def _test(self, value, where, seen) -> dict:
        """When an item is there, and whether that can be told before its workings."""
        text = self._condition(value, where, seen)
        return {"when": text, "first": repr(value is not None and not any(
            f"c[{name!r}]" in text for name in WORKINGS))}

    def _each(self, value, where, spell) -> str:
        if not isinstance(value, list) or len(value) > _MOST:
            raise GraphError(f"{where}: needs a list")
        return "[" + ", ".join(_dict(spell(item, f"{where}[{at}]"))
                               for at, item in enumerate(value)) + "]"

    def _lines(self, value, where, seen) -> str:
        def spell(item, at):
            _keys(item, {"points"}, {"count", "when", "work", "closed", "label", "edge_name",
                                     "angle", "rest"}, at)
            out, inner = self._loops(item, at, seen)
            return {**out, "points": self._outline(item["points"], at, inner),
                    "closed": repr(bool(item.get("closed", False))),
                    "label": self._text(item.get("label"), at, inner),
                    "edge_name": self._text(item.get("edge_name"), at, inner),
                    "angle": self._float(item.get("angle"), at, inner),
                    "rest": self._float(item.get("rest"), at, inner)}
        return self._each(value, where, spell)

    def _texts(self, value, where, seen) -> str:
        def spell(item, at):
            _keys(item, {"at", "text"}, {"count", "when", "work", "size", "turn"}, at)
            out, inner = self._loops(item, at, seen)
            return {**out, "points": self._outline([item["at"]], at, inner),
                    "text": self._text(item["text"], at, inner),
                    "size": self._float(item.get("size", 3.0), at, inner),
                    "turn": self._float(item.get("turn", 0.0), at, inner)}
        return self._each(value, where, spell)

    def _folds(self, value, where, seen) -> str:
        def spell(item, at):
            _keys(item, set(), {"line", "sheet", "sheets", "which", "at", "angle", "count",
                                "when", "work"}, at)
            if ("line" in item) == ("at" in item):
                raise GraphError(f"{at}: name a 'line', or give the place of one in 'at'")
            pointed = "which" in item or "at" in item
            if "count" in item and not pointed:
                raise GraphError(f"{at}: 'count' needs 'which' or 'at'")
            own = (*seen, "n") if "n" not in seen else seen
            if pointed:
                out, inner = self._loops(item, at, own)
            else:  # every line of the node, each read with its own counters
                out, inner = self._loops(item, at, (*own, "i", "j", "k"))
            which = item.get("which", [])
            which = which if isinstance(which, list) else [which]
            angle = item.get("angle")
            sheets = item.get("sheets")
            return {**out, "line": self._text(item.get("line"), at, inner),
                    "sheet": self._text(item.get("sheet"), at, inner if pointed else
                                        own if sheets is not None else seen),
                    "sheets": "None" if sheets is None else self._count(sheets, at, seen),
                    "which": "[" + ", ".join(self._float(one, at, inner) for one in which) + "]",
                    "at": self._point(item.get("at"), at, inner),
                    "angle": self._float(angle, at, inner)}
        return self._each(value, where, spell)

    def _poses(self, value, where, seen) -> str:
        def spell(item, at):
            _keys(item, set(), {"sheet", "folds", "root", "shape", "bend", "count", "when",
                                "work"}, at)
            out, inner = self._loops(item, at, seen)
            bend = item.get("bend") or []
            bent = (*(name for name in inner if name not in WORKINGS), "u", "v")
            return {**out, "sheet": self._text(item.get("sheet"), at, inner),
                    "folds": self._folds(item.get("folds") or [], at, inner),
                    "root": self._point(item.get("root"), at, inner),
                    "bend": self._work(bend, at, bent),
                    "shape": self._vector(item.get("shape"), at,
                                          (*bent, *WORKINGS[:len(bend)]))}
        return self._each(value, where, spell)

    def _spot(self, value, where, seen) -> str:
        if value is None:
            return "None"
        _keys(value, {"at"}, {"sheet"}, where)
        return _dict({"sheet": self._text(value.get("sheet"), where, seen),
                      "at": self._point(value["at"], where, seen)})

    def _sheets(self, value, where, seen) -> str:
        def spell(item, at):
            _keys(item, set(), {"sheet", "count", "when", "work"}, at)
            out, inner = self._loops(item, at, seen)
            return {**out, "sheet": self._text(item.get("sheet"), at, inner)}
        return self._each(value, where, spell)

    def _names(self, value, where, seen) -> str:
        def spell(item, at):
            _keys(item, {"text"}, {"count", "when", "work"}, at)
            out, inner = self._loops(item, at, seen)
            return {**out, "text": self._text(item["text"], at, inner)}
        return self._each(value, where, spell)

    def _rows(self, value, where, seen) -> str:
        def spell(item, at):
            _keys(item, {"sheet", "at"}, {"count", "when", "work"}, at)
            out, inner = self._loops(item, at, seen)
            return {**out, "sheet": self._text(item["sheet"], at, inner),
                    "at": self._point(item["at"], at, inner)}
        return self._each(value, where, spell)

    def _between(self, value, where, seen) -> str:
        def spell(item, at):
            _keys(item, {"states"}, {"step", "count", "when", "work"}, at)
            out, inner = self._loops(item, at, seen)
            return {**out, "step": self._text(item.get("step"), at, inner),
                    "states": self._float(item["states"], at, inner)}
        return self._each(value, where, spell)


def _keys(item, needed: set, allowed: set, where: str) -> None:
    if not isinstance(item, dict):
        raise GraphError(f"{where}: needs an object")
    missing, extra = needed - set(item), set(item) - needed - allowed
    if missing or extra:
        raise GraphError(f"{where}: missing {sorted(missing)}" if missing
                         else f"{where}: unknown keys {sorted(extra)}")


def _dict(fields: dict[str, str]) -> str:
    return "{" + ", ".join(f"{name!r}: {text}" for name, text in fields.items()) + "}"
