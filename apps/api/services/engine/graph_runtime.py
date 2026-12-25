"""What a sheet graph's program carries with it: the functions its nodes are made of.

``graph_engine.transpile`` copies the ones a graph needs, as text, in front of the graph's own
lines, so the program is one file the existing cartridge sandbox runs: it imports ``pliego`` and
``math`` and nothing else, defines no class and reads no private name. The module is also real
Python, so it is linted and tested as such.

A node makes a *plan*, a tuple of operations, never a sheet: a plan can feed two nodes, and only
the plan the output asks for is ever built. ``g_result`` builds it: the panels first, then the
lines on them in the order of the chain, then joins, motions and fold steps, which find a line by
the name of the node that drew it.

Every value in an operation is a function of ``c``, the counters in force: ``n`` the copy of a
panel, ``s`` the copy of a step, ``i``/``j``/``k`` the copy of a line, ``p`` the point of a run,
``u``/``v`` a place on the sheet and ``w1``, ``w2``, … an item's own workings.
"""

from __future__ import annotations

import math

import pliego

#: The graph's own values and how each is worked out; the program fills the second.
G_VALUES: dict = {}
G_FORMULAS: dict = {}
G_LOOPS = ("i", "j", "k")
G_MOST_COPIES = 5000


# ── numbers: the formula dialect ─────────────────────────────────────────────


def g_in(value, default, name, table):
    """A parameter as a number: numbers and booleans as they are, an option through its map."""
    if value is None:
        value = default
    if isinstance(value, bool):
        return value
    if isinstance(value, int | float):
        return float(value)
    if isinstance(value, str):
        if table is not None and value in table:
            return table[value]
        try:
            return float(value)
        except ValueError:
            pass
    raise ValueError(f"graph parameter {name} is not numeric: {value!r}")


def g_truth(value):
    return bool(value) and value == value


def g_eq(left, right):
    return type(left) is type(right) and left == right


def g_and(left, right):
    return g_truth(left) and g_truth(right)


def g_or(left, right):
    return g_truth(left) or g_truth(right)


def g_if(condition, when_true, when_false):
    return when_true if g_truth(condition) else when_false


def g_div(left, right):
    right = float(right)
    if right == 0:
        raise ZeroDivisionError("Division by zero")
    return float(left) / right


def g_mod(left, right):
    right = float(right)
    if right == 0:
        raise ZeroDivisionError("Division by zero")
    left = float(left)
    return math.fmod(left, right) if math.isfinite(left) else math.nan


G_FUNCTIONS = {"sqrt": math.sqrt, "sin": math.sin, "cos": math.cos, "tan": math.tan,
               "asin": math.asin, "acos": math.acos, "atan": math.atan, "exp": math.exp,
               "log": math.log, "atan2": math.atan2, "hypot": math.hypot, "pow": math.pow,
               "abs": abs}


def g_call(name, *values):
    values = [float(value) for value in values]
    if name in ("min", "max"):
        if any(value != value for value in values):
            return math.nan
        return min(values) if name == "min" else max(values)
    if name in ("floor", "ceil", "round"):
        if not math.isfinite(values[0]):
            return values[0]
        return float({"floor": math.floor, "ceil": math.ceil, "round": round}[name](values[0]))
    try:
        return float(G_FUNCTIONS[name](*values))
    except Exception:  # outside the function's domain; the sandbox names few exceptions
        return math.nan


def g_float(value, where):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{where}: the formula is not a finite number")
    return number


def g_count(value, where):
    number = int(g_float(value, where) + 1e-9)
    if number > G_MOST_COPIES:
        raise ValueError(f"{where}: {number} copies are more than {G_MOST_COPIES}")
    return max(number, 0)


def g_pick(index, choices, where):
    """One of a list, by its number (0 is the first)."""
    at = int(g_float(index, where) + 1e-9)
    if not 0 <= at < len(choices):
        raise ValueError(f"{where}: there is no choice {at} among {len(choices)}")
    return choices[at]()


def g_value(name):
    """A parameter or a derived value, worked out once, when something first asks for it."""
    if name not in G_VALUES:
        G_VALUES[name] = G_FORMULAS[name]()
    return G_VALUES[name]


# ── text ─────────────────────────────────────────────────────────────────────


def g_fill(parts, values):
    """A text from its pieces: words, and (place, format) for a value."""
    out = []
    for part in parts:
        if isinstance(part, str):
            out.append(part)
            continue
        value, spec = values[part[0]], part[1]
        if isinstance(value, str):
            out.append(value)
        elif spec == "d":
            out.append(str(int(math.floor(value + 0.5))))
        else:
            out.append(f"{value:{spec}}" if spec else str(value))
    return "".join(out)


def g_text(spec, c):
    """A text value: one string, or a dict of languages when the graph gives several."""
    if spec is None:
        return None
    words, values = spec
    if isinstance(words, dict):
        filled = {}
        for lang, parts in words.items():
            seen = [value(c) for value in values]
            seen = [value.get(lang, value["en"]) if isinstance(value, dict) else value
                    for value in seen]
            filled[lang] = g_fill(parts, seen)
        return filled
    return g_fill(words, [value(c) for value in values])


# ── counters, points and lines ───────────────────────────────────────────────


def g_envs(c, item):
    """The counters of every copy of an item: its loops, its workings, and only where `when`."""
    envs = [c]
    for name, count in zip(G_LOOPS, item["count"], strict=False):
        envs = [{**e, name: float(at)} for e in envs for at in range(count(e))]
    return [e for e in (g_there(e, item) for e in envs) if e is not None]


def g_there(c, item):
    """The counters and workings of an item where it is there, else None. A test that reads no
    working comes first, so that workings are only worked out for what is drawn."""
    if item["first"] and not g_truth(item["when"](c)):
        return None
    c = g_work(c, item["work"])
    return c if item["first"] or item["when"] is None or g_truth(item["when"](c)) else None


def g_ordered(entries, op, c, value):
    """Keep `value` after what is there; a run of nodes with an `order` is sorted by it."""
    run = entries[-1][0] if entries else 0
    if op["order"] is None or not entries or entries[-1][1] is None:
        run += 1
    entries.append((run, None if op["order"] is None else op["order"](c), value))


def g_in_order(entries):
    return [entry[2] for entry in sorted(entries, key=lambda entry: (entry[0], entry[1] or 0.0))]


def g_work(c, work):
    if not work:
        return c
    c = dict(c)
    for number, value in enumerate(work, 1):
        c[f"w{number}"] = value(c)
    return c


def g_points(points, c):
    """The points of a line or an outline; a run repeats its points and counts them in `p`."""
    out = []
    for entry in points:
        if isinstance(entry, dict):
            for at in range(entry["repeat"](c)):
                e = g_there({**c, "p": float(at)}, entry)
                if e is not None:
                    out.extend(g_points(entry["points"], e))
        else:
            out.append((entry[0](c), entry[1](c)))
    return out


# ── building a plan ──────────────────────────────────────────────────────────


def g_only(built, sheet):
    if sheet is not None:
        if sheet not in built["sheets"]:
            raise ValueError(f"the graph has no sheet {sheet!r} (it has {list(built['sheets'])})")
        return sheet
    if len(built["sheets"]) != 1:
        raise ValueError(f"name one of the sheets {list(built['sheets'])}")
    return next(iter(built["sheets"]))


def g_look(spec, c):
    return {key: value(c) for key, value in spec.items() if value is not None}


def g_panel(built, op):
    """New sheets: one, or `copies` of them counted by `n`."""
    for at in range(op["copies"]({})):
        c = {"n": float(at)}
        name = g_text(op["name"], c)
        if name in built["sheets"]:
            raise ValueError(f"two panels are named {name!r}")
        style = g_look(op["style"], c)
        style["label"] = g_text(op["label"], c)
        style["kinematic"] = g_text(op["moved_by"], c)
        outline = g_points(op["points"], g_work(c, op["work"]))
        built["sheets"][name] = pliego.Sheet(name, outline, **style)
        built["counters"][name] = c
        g_ordered(built["rows"], op, c, name)


def g_place(built, op, names):
    for name in names:
        c = g_work(built["counters"][name], op["work"])
        built["sheets"][name].placement = pliego.Placement(
            tuple(value(c) for value in op["origin"]), tuple(value(c) for value in op["turn"]))


def g_present(built, op, names):
    for name in names:
        c = g_work(built["counters"][name], op["work"])
        root = None if op["root"] is None else (op["root"][0](c), op["root"][1](c))
        end = None
        if op["origin"] is not None or op["turn"] is not None:
            end = pliego.Placement(
                tuple(value(c) for value in op["origin"] or ()) or (0.0, 0.0, 0.0),
                tuple(value(c) for value in op["turn"] or ()) or (0.0, 0.0, 0.0, 1.0))
        built["sheets"][name].present(root=root, end=end)


def g_kept(item, mark, c):
    """A line with its own counters, which a fold step finds it by."""
    return (tuple(c[loop] for loop in G_LOOPS[:len(item["count"])]), mark,
            {name: c[name] for name in ("n", *G_LOOPS) if name in c})


def g_lines(built, op, names):
    """Fold lines, cuts and scores of one kind, kept under the node's name for the fold steps."""
    for name in names:
        sheet, base = built["sheets"][name], built["counters"][name]
        kept = built["lines"].setdefault((name, op["name"]), [])
        for item in op["lines"]:
            for c in g_envs(base, item):
                points = g_points(item["points"], c)
                if item["closed"]:
                    points.append(points[0])
                look = {"label": g_text(item["label"] or op["label"], c),
                        "name": g_text(item["edge_name"] or op["edge_name"], c)}
                if op["kind"] == "cut" and op["treatment"](c) is None:
                    mark = sheet.cut(points, **look)
                elif op["kind"] == "kiss":
                    mark = sheet.halfcut(points, **look)
                else:
                    angle = item["angle"] or op["angle"]
                    rest = item["rest"] or op["rest"]
                    if op["rest"] is not None or item["rest"] is not None:
                        look["rest"] = rest(c)
                    mark = sheet.path(points, op["kind"], 0.0 if angle is None else angle(c),
                                      op["treatment"](c), **look)
                kept.append(g_kept(item, mark, c))


def g_flap(built, op, names):
    for name in names:
        sheet, base = built["sheets"][name], built["counters"][name]
        kept = built["lines"].setdefault((name, op["name"]), [])
        for item in op["edges"]:
            for c in g_envs(base, item):
                ends = g_points(item["points"], c)
                tab = sheet.tab((ends[0], ends[1]), op["width"](c), op["taper"](c), op["kind"],
                                op["angle"](c), op["treatment"](c), name=g_text(op["edge_name"], c))
                kept.append(g_kept(item, tab.mark, c))


def g_window(built, op, names):
    for name in names:
        for item in op["shapes"]:
            for c in g_envs(built["counters"][name], item):
                built["sheets"][name].hole(g_points(item["points"], c))


def g_name_edge(built, op, names):
    for name in names:
        for item in op["edges"]:
            for c in g_envs(built["counters"][name], item):
                ends = g_points(item["points"], c)
                built["sheets"][name].label_edge(g_text(item["edge_name"] or op["edge_name"], c),
                                                 ends[0], ends[1])


def g_print(built, op, names):
    for name in names:
        for item in op["texts"]:
            for c in g_envs(built["counters"][name], item):
                at = g_points(item["points"], c)[0]
                built["sheets"][name].text(at, g_text(item["text"], c), item["turn"](c),
                                           item["size"](c))


def g_art(built, op, names):
    for name in names:
        c = built["counters"][name]
        built["sheets"][name].art(g_text(op["front"], c), g_text(op["back"], c))


G_SHEET_WORK = {"place": g_place, "present": g_present, "lines": g_lines, "flap": g_flap,
                "window": g_window, "name_edge": g_name_edge, "print": g_print, "art": g_art}


def g_sheets(built, plan):
    """The sheets of one plan, in order. A line drawn after a panel is on that panel only."""
    names = []
    for op in plan:
        if op["op"] == "require":
            g_require(op)
        elif op["op"] == "panel":
            before = list(built["sheets"])
            g_panel(built, op)
            names = [name for name in built["sheets"] if name not in before]
        elif op["op"] in G_SHEET_WORK:
            on = names
            if op["when"] is not None:
                on = [name for name in names if g_truth(op["when"](built["counters"][name]))]
            G_SHEET_WORK[op["op"]](built, op, on)
        else:
            names = G_LIBRARY[op["op"]](built, op)


G_LIBRARY = {}


def g_require(op):
    if not g_truth(op["when"]({})):
        raise ValueError(g_text(op["message"], {})["en"])


# ── finding lines ────────────────────────────────────────────────────────────


def g_edge_at(built, name, point):
    """The edge of a sheet whose middle is at a point."""
    arr = built["sheets"][name].build()
    best, far = None, 1e-2
    for e, (a, b) in enumerate(arr.edges):
        p, q = arr.vertices[a], arr.vertices[b]
        off = math.hypot((p.x + q.x) / 2.0 - point[0], (p.y + q.y) / 2.0 - point[1])
        if off < far:
            best, far = e, off
    if best is None:
        raise ValueError(f"sheet {name!r} has no line whose middle is at {point}")
    return pliego.assembly.EdgeRef(built["sheets"][name], best)


def g_folds(built, folds, c, on=None):
    """(line, angle) for each line a fold list names; `on` is the sheet when one is meant."""
    out = []
    for item in folds:
        for at in range(1 if item["sheets"] is None else item["sheets"](c)):
            e = c if item["sheets"] is None else {**c, "n": float(at)}
            if item["which"] or item["at"] is not None:
                for own in g_envs(e, item):
                    out.extend((mark, None if item["angle"] is None else item["angle"](own))
                               for mark in g_named(built, item, own, on))
                continue
            for _, mark, own in g_drawn(built, item, e, on)[1]:
                seen = g_there({**e, **own}, item)
                if seen is not None:
                    out.append((mark, None if item["angle"] is None else item["angle"](seen)))
    return out


def g_drawn(built, item, c, on=None):
    """Every line a node drew on one sheet, by the node's name for them."""
    name = g_only(built, g_text(item["sheet"], c) or on)
    line = (name, g_text(item["line"], c))
    if line not in built["lines"]:
        known = [text for sheet, text in built["lines"] if sheet == name]
        raise ValueError(f"sheet {name!r} has no lines named {line[1]!r} (it has {known})")
    return line, built["lines"][line]


def g_named(built, item, c, on=None):
    """The one line an item points at: by its place, or by its number."""
    if item["at"] is not None:
        return [g_edge_at(built, g_only(built, g_text(item["sheet"], c) or on),
                          g_points([item["at"]], c)[0])]
    line, lines = g_drawn(built, item, c, on)
    want = tuple(which(c) for which in item["which"])
    found = [mark for numbers, mark, _own in lines if numbers == want]
    if not found and len(want) == 1 and 0 <= want[0] < len(lines):
        found = [lines[int(want[0])][1]]
    if not found:
        raise ValueError(f"lines {line[1]!r} of {line[0]!r} have no number {want}")
    return found


# ── joins, motions, steps ────────────────────────────────────────────────────


def g_spot(built, spot, c):
    return (g_only(built, g_text(spot["sheet"], c)), g_points([spot["at"]], c)[0])


def g_glue(built, op, c):
    built["joins"].append(pliego.glue(
        g_text(op["name"], c), g_only(built, g_text(op["sheet"], c)), g_points(op["area"], c),
        g_only(built, g_text(op["onto"], c)), tuple(value(c) for value in op["map"]),
        op["side"](c)))


def g_brad(built, op, c):
    built["joins"].append(pliego.pivot(g_text(op["name"], c), g_spot(built, op["a"], c),
                                       g_spot(built, op["b"], c)))


def g_string(built, op, c):
    end = g_spot(built, op["b"], c) if op["b"] is not None else [value(c) for value in op["world"]]
    built["joins"].append(pliego.string(g_text(op["name"], c), g_spot(built, op["a"], c), end,
                                        op["length"](c)))


def g_pin(built, op, c):
    world = None if op["world"] is None else [value(c) for value in op["world"]]
    name, moved = g_text(op["name"], c), g_text(op["motion"], c)
    sheet, points = g_only(built, g_text(op["sheet"], c)), g_points(op["at"], c)
    if len(points) == 2:
        built["joins"].append(pliego.pin(name, along=(sheet, points), world=world,
                                         mechanism=moved))
    else:
        built["joins"].append(pliego.pin(name, (sheet, points[0]), world=world, mechanism=moved))


def g_slider(built, op, c):
    sheet, ends = g_only(built, g_text(op["track"], c)), g_points(op["along"], c)
    built["joins"].append(pliego.slider(g_text(op["name"], c), g_spot(built, op["a"], c),
                                        (sheet, ends[0], ends[1]), g_text(op["motion"], c)))


def g_moving(built, op, c):
    return [g_only(built, g_text(item["sheet"], e)) for item in op["moving"]
            for e in g_envs(c, item)]


def g_hinge(built, op, c):
    built["mechanisms"].append(pliego.hinge(
        g_text(op["name"], c), [value(c) for value in op["origin"]],
        [value(c) for value in op["axis"]], g_text(op["control"], c), g_moving(built, op, c),
        op["rest"](c)))


def g_slide(built, op, c):
    built["mechanisms"].append(pliego.slide(g_text(op["name"], c), g_text(op["control"], c),
                                            op["travel"](c)))


def g_wheel(built, op, c):
    built["mechanisms"].append(pliego.rotate(g_text(op["name"], c), g_spot(built, op["centre"], c),
                                             g_text(op["control"], c), g_moving(built, op, c)))


def g_page(built, op, c):
    ends = g_points(op["spine"], c)
    built["mechanisms"].append(pliego.leaf(
        g_text(op["name"], c), g_only(built, g_text(op["sheet"], c)), (ends[0], ends[1]),
        g_text(op["control"], c)))


def g_lift(built, op, c):
    built["mechanisms"].append(pliego.translate(
        g_text(op["name"], c), g_text(op["control"], c), [value(c) for value in op["axis"]],
        op["travel"](c), g_moving(built, op, c) or None))


def g_control(built, op, c):
    name, kind, label = g_text(op["name"], c), op["kind"](c), g_text(op["label"], c)
    if kind == "sequence":
        built["controls"].append(pliego.sequence_control(name, label, op["start"](c)))
        return
    start = op["start"](c)
    if kind == "toggle":
        start = bool(start)
    low, high = (None if op[key] is None else op[key](c) for key in ("low", "high"))
    built["controls"].append(pliego.control(name, kind, label, start, low, high,
                                            g_text(op["unit"], c)))


def g_step(built, op, c):
    g_ordered(built["steps"], op, c, pliego.Step(
        g_text(op["name"], c), g_text(op["label"], c), g_folds(built, op["folds"], c),
        [mark for mark, _angle in g_folds(built, op["release"], c)],
        int(op["time"](c) + 0.5), g_text(op["note"], c),
        [g_text(item["text"], e) for item in op["remove"] for e in g_envs(c, item)],
        [g_text(item["text"], e) for item in op["untie"] for e in g_envs(c, item)]))


def g_pose(built, op, c):
    """Where the sheets stand: at the start, or when finished. A sheet not named lies flat."""
    pose, shaped = {}, {}
    for item in op["sheets"]:
        for e in g_envs(c, item):
            name = g_only(built, g_text(item["sheet"], e))
            if item["shape"] is not None:
                shaped[name] = (e, item)
                continue
            pose[name] = {"angles": dict(g_folds(built, item["folds"], e, name))}
            if item["root"] is not None:
                pose[name]["root"] = g_points([item["root"]], e)[0]
    if shaped and len(shaped) != len(built["sheets"]):
        raise ValueError("a pose gives a shape to every sheet or to none")

    def bent(name, at):
        e, item = shaped[name]
        e = g_work({**e, "u": float(at[0]), "v": float(at[1])}, item["bend"])
        return tuple(value(e) for value in item["shape"])

    pose = bent if shaped else pose
    title = g_text(op["name"], c)
    if title is None:
        built["initial"] = pose
    else:
        built["targets"][title] = pose


G_MODEL_WORK = {"glue": g_glue, "brad": g_brad, "string": g_string, "pin": g_pin,
                "slider": g_slider, "hinge": g_hinge, "slide": g_slide, "wheel": g_wheel,
                "page": g_page, "lift": g_lift, "control": g_control, "step": g_step,
                "pose": g_pose}


def g_finish(built, op):
    c = {}
    sheets = [built["sheets"][name] for name in g_in_order(built["rows"])]
    steps = g_in_order(built["steps"])
    more = {}
    motion = op["motion"](c)
    if motion == "each":
        more["sequence"] = pliego.Sequence.fold_each(duration_ms=int(op["time"](c) + 0.5))
    elif steps and op["between"]:
        many = {step.id: 1 for step in steps}
        for item in op["between"]:
            for e in g_envs(c, item):
                for name in [g_text(item["step"], e)] if item["step"] else many:
                    many[name] = int(item["states"](e) + 0.5)
        start = built["initial"]
        only = next(iter(built["sheets"]))
        if isinstance(start, dict) and only in start:
            start = start[only]
        more["sequence"] = pliego.Sequence.kinematic_path(
            sheets[0], steps, start=start, substeps=many)
    elif steps:
        more["sequence"] = pliego.Sequence(steps, mode=motion)
    if op["rows"]:
        more["layout"] = {g_only(built, g_text(item["sheet"], e)): g_points([item["at"]], e)[0]
                          for item in op["rows"] for e in g_envs(c, item)}
    if op["smallest"] is not None:
        more["min_feature_mm"] = op["smallest"](c)
    title = g_text(op["title"], c)
    return pliego.Assembly(
        sheets, joins=built["joins"], mechanisms=built["mechanisms"], controls=built["controls"],
        initial=built["initial"], targets=built["targets"],
        title=title["en"] if isinstance(title, dict) else title, **more, **built["more"])


def g_result(plan):
    """The model of a plan: its sheets, what joins and moves them, and its fold steps."""
    built = {"sheets": {}, "counters": {}, "lines": {}, "rows": [], "joins": [], "mechanisms": [],
             "controls": [], "steps": [], "initial": None, "targets": {}, "more": {}}
    done = plan[-1]
    for op in plan[:-1]:
        if op["op"] == "sheets":
            g_sheets(built, op["plan"])
        elif op["op"] == "require":
            g_require(op)
        elif op["op"] in G_MODEL_WORK:
            for at in range(op["copies"]({})):
                c = g_work({"s": float(at)}, op["work"])
                if op["when"] is None or g_truth(op["when"](c)):
                    G_MODEL_WORK[op["op"]](built, op, c)
        else:
            G_LIBRARY[op["op"]](built, op)
    return g_finish(built, done)
