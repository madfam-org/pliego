"""The sheet node pack's vocabulary: every node, its sockets, its settings and their defaults.

Written in a paper engineer's words. Two sockets: ``sheet`` (a panel with the lines drawn on it,
or several like it) and ``model`` (sheets put together, with their joins, motions and fold steps).
``packages/schemas/sheet-graph-node-catalog.json`` is this table as JSON, written by
``graph_engine.py --catalog``; a test holds the two equal.
"""

from __future__ import annotations

CATALOGUE_VERSION = "1.0"
SHEET, MODEL = "sheet", "model"

#: kind → (a manifest parameter may bind it, it takes a formula, what a value looks like,
#: the counters its formulas may read). A formula may stand wherever a number does, at any depth.
_LINE = ("n", "i", "j", "k", "p")
_WORK = tuple(f"w{number}" for number in range(1, 33))
_KINDS = {
    "float": (True, True, "number", ("n", "s")),
    "count": (True, True, "whole number", ("n", "s")),
    "condition": (False, True, "true, false or a formula", ("n", "s", *_WORK)),
    "text": (False, True, "a string or {en, es, fr, pt}, with {1} places filled from 'values'",
             ("n", "s", *_LINE, *_WORK)),
    "word": (False, True, "a string, or {pick: number, from: [strings]}", ("n", "s")),
    "name": (False, False, "a string", ()),
    "point": (False, True, "[x, y]", ("n", "s", *_WORK)),
    "vector": (False, True, "[x, y, z]", ("n", "s", *_WORK)),
    "turn": (False, True, "a quaternion [x, y, z, w]", ("n", "s", *_WORK)),
    "map": (False, True, "[a, b, c, d, tx, ty]", ("n", "s", *_WORK)),
    "work": (False, True, "[numbers], read as w1, w2, …", ("n", "s", *_WORK)),
    "outline": (False, True, "[[x, y] or {repeat, points}, …]", ("n", "s", "p", *_WORK)),
    "lines": (False, True, "[{points, count, when, …}, …]", (*_LINE, *_WORK)),
    "texts": (False, True, "[{at, text, size, turn, count, when}, …]", (*_LINE, *_WORK)),
    "folds": (False, True, "[{line, angle, which, when, …}, …]", ("s", *_LINE, *_WORK)),
    "poses": (False, True, "[{sheet, folds, root} or {sheet, shape}, …]",
              ("s", "u", "v", *_LINE, *_WORK)),
    "spot": (False, True, "{sheet, at: [x, y]}", ("s", *_WORK)),
    "sheets": (False, True, "[{sheet, count, when}, …]", ("s", *_LINE, *_WORK)),
    "names": (False, True, "[{text, count, when}, …]", ("s", *_LINE, *_WORK)),
    "rows": (False, True, "[{sheet, at: [x, y], count}, …]", (*_LINE, *_WORK)),
    "between": (False, True, "[{step, states}, …]", (*_LINE, *_WORK)),
    "settings": (False, True, "{setting: number, word or list}", ("n", "s", *_LINE, *_WORK)),
}

_STYLE = {"name": ("text", "panel"), "count": ("count", 1), "stock": ("word", "kami"),
          "grain": ("float", 90.0), "label": ("text", None), "front": ("word", None),
          "back": ("word", None), "moved_by": ("text", None), "work": ("work", []),
          "order": ("float", None)}
_LOOK = {"name": ("name", "line"), "lines": ("lines", []), "label": ("text", None),
         "edge_name": ("text", None), "when": ("condition", None)}
_FOLD = {**_LOOK, "angle": ("float", 180.0), "rest": ("float", None),
         "treatment": ("word", "crease")}
_COPIES = {"count": ("count", 1), "when": ("condition", None), "work": ("work", [])}
_ON = {"sheet": SHEET}
_MODEL = {"model": MODEL}

#: node type → (what it makes, its sockets, its settings).
_NODES: dict[str, tuple] = {
    # ── the sheet ──
    "panel": (SHEET, {}, {"width": ("float", 100.0), "height": ("float", 100.0), **_STYLE}),
    "shaped_panel": (SHEET, {}, {"outline": ("outline", [[0, 0], [100, 0], [100, 100]]),
                                 **_STYLE}),
    "place": (SHEET, _ON, {"origin": ("vector", [0, 0, 0]), "turn": ("turn", [0, 0, 0, 1]),
                           "work": ("work", []), "when": ("condition", None)}),
    "present": (SHEET, _ON, {"root": ("point", None), "origin": ("vector", None),
                             "turn": ("turn", None), "work": ("work", []),
                             "when": ("condition", None)}),
    "valley_fold": (SHEET, _ON, dict(_FOLD)),
    "mountain_fold": (SHEET, _ON, dict(_FOLD)),
    "score_line": (SHEET, _ON, {**_LOOK, "rest": ("float", None)}),
    "bend_line": (SHEET, _ON, dict(_LOOK)),
    "crease_line": (SHEET, _ON, {**_LOOK, "rest": ("float", None), "kind": ("name", "flat"),
                                 "treatment": ("word", "crease")}),
    "perforation": (SHEET, _ON, {**_LOOK, "kind": ("name", "flat"), "angle": ("float", 0.0)}),
    "cut": (SHEET, _ON, dict(_LOOK)),
    "kiss_cut": (SHEET, _ON, dict(_LOOK)),
    "window": (SHEET, _ON, {"shapes": ("lines", []), "when": ("condition", None)}),
    "glue_flap": (SHEET, _ON, {"name": ("name", "flap"), "edges": ("lines", []),
                               "width": ("float", 8.0), "taper": ("float", 45.0),
                               "kind": ("name", "valley"), "angle": ("float", 90.0),
                               "treatment": ("word", "score"), "edge_name": ("text", None),
                               "when": ("condition", None)}),
    "name_edge": (SHEET, _ON, {"edges": ("lines", []), "edge_name": ("text", "edge"),
                               "when": ("condition", None)}),
    "print_text": (SHEET, _ON, {"texts": ("texts", []), "when": ("condition", None)}),
    "print_art": (SHEET, _ON, {"front": ("text", None), "back": ("text", None),
                               "when": ("condition", None)}),
    "select": (SHEET, {"if_true": SHEET, "if_false": SHEET}, {"when": ("condition", True)}),
    "require": (SHEET, _ON, {"when": ("condition", True), "message": ("text", "not possible")}),
    # ── the model ──
    "assemble": (MODEL, {"sheet": SHEET, "model": (MODEL, False)}, {"when": ("condition", None)}),
    "glue": (MODEL, _MODEL, {"name": ("text", "glue"), "sheet": ("text", None),
                             "area": ("outline", []), "onto": ("text", None),
                             "map": ("map", [1, 0, 0, 1, 0, 0]), "side": ("word", "front"),
                             **_COPIES}),
    "brad": (MODEL, _MODEL, {"name": ("text", "brad"), "a": ("spot", None), "b": ("spot", None),
                             **_COPIES}),
    "string": (MODEL, _MODEL, {"name": ("text", "string"), "a": ("spot", None),
                               "b": ("spot", None), "world": ("vector", None),
                               "length": ("float", 10.0), **_COPIES}),
    "pin": (MODEL, _MODEL, {"name": ("text", "pin"), "sheet": ("text", None),
                            "at": ("outline", []), "world": ("vector", None),
                            "motion": ("text", None), **_COPIES}),
    "slider": (MODEL, _MODEL, {"name": ("text", "slider"), "a": ("spot", None),
                               "track": ("text", None), "along": ("outline", []),
                               "motion": ("text", None), **_COPIES}),
    "hinge": (MODEL, _MODEL, {"name": ("text", "hinge"), "control": ("text", "opening"),
                              "origin": ("vector", [0, 0, 0]), "axis": ("vector", [0, 0, 1]),
                              "moving": ("sheets", []), "rest": ("float", 0.0), **_COPIES}),
    "slide": (MODEL, _MODEL, {"name": ("text", "slide"), "control": ("text", "pull"),
                              "travel": ("float", 10.0), **_COPIES}),
    "wheel": (MODEL, _MODEL, {"name": ("text", "wheel"), "control": ("text", "turn"),
                              "centre": ("spot", None), "moving": ("sheets", []), **_COPIES}),
    "page": (MODEL, _MODEL, {"name": ("text", "page"), "control": ("text", "turn"),
                             "sheet": ("text", None), "spine": ("outline", []), **_COPIES}),
    "lift": (MODEL, _MODEL, {"name": ("text", "lift"), "control": ("text", "lift"),
                             "axis": ("vector", [0, 1, 0]), "travel": ("float", 10.0),
                             "moving": ("sheets", []), **_COPIES}),
    "control": (MODEL, _MODEL, {"name": ("text", "sequence"), "kind": ("word", "sequence"),
                                "label": ("text", None), "start": ("float", 0.0),
                                "low": ("float", None), "high": ("float", None),
                                "unit": ("text", None), **_COPIES}),
    "fold_step": (MODEL, _MODEL, {"name": ("text", "fold"), "label": ("text", "Fold"),
                                  "folds": ("folds", []), "note": ("text", None),
                                  "time": ("float", 1500.0), "release": ("folds", []),
                                  "remove": ("names", []), "untie": ("names", []),
                                  "order": ("float", None), **_COPIES}),
    "starting_pose": (MODEL, _MODEL, {"sheets": ("poses", []), **_COPIES}),
    "finished_pose": (MODEL, _MODEL, {"name": ("text", "folded"), "sheets": ("poses", []),
                                      **_COPIES}),
    "finish": (MODEL, _MODEL, {"title": ("text", None), "motion": ("word", "physical"),
                               "between": ("between", []), "time": ("float", 1500.0),
                               "smallest": ("float", None), "rows": ("rows", [])}),
}


def catalogue() -> dict:
    """The vocabulary in the JSON shape ``hyperobject_graph.catalogue_from_json`` reads."""
    kinds = {}
    for name, (bindable, expr, literal, reads) in _KINDS.items():
        kinds[name] = {"bindable": bindable, "expr": expr, "literal": literal,
                       **({"reads": sorted(set(reads))} if reads else {})}
    nodes = {}
    for name, (output, sockets, params) in sorted(_NODES.items()):
        nodes[name] = {
            "output": output,
            "inputs": {socket: ({"type": kind[0], "required": kind[1]}
                                if isinstance(kind, tuple) else {"type": kind})
                       for socket, kind in sockets.items()},
            "params": {param: {"kind": kind, "default": default, "bindable": _KINDS[kind][0],
                               "expr": _KINDS[kind][1]}
                       for param, (kind, default) in params.items()},
        }
    return {"kernel": "sheet", "version": CATALOGUE_VERSION, "param_kinds": kinds, "nodes": nodes}
