"""Sheet graph engine: a node graph in, a program for the cartridge sandbox out.

``transpile(doc)`` turns a validated graph of the sheet pack (``graph_catalogue.py``) into one
self-contained Python program: the functions it needs from ``graph_runtime.py`` as text, its
parameters and formulas, one line per node, and ``result``. The program runs in the sandbox every
cartridge already runs in, so a graph can do nothing a cartridge could not.

Nothing of the document's text reaches the program as code: numbers go through ``float``, texts
through ``repr``, formulas through the core's parser and are spelled again from their syntax tree.

    python graph_engine.py GRAPH.json          # print the program
    python graph_engine.py --catalog PATH      # write the node catalogue as JSON
"""

from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path

try:
    from . import graph_catalogue, graph_values
except ImportError:  # run as a file, or imported from the engine folder on the path
    import graph_catalogue
    import graph_values

GraphError = graph_values.GraphError
ENGINE_VERSION = "1.0"
_IDENT = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")
_OPTION = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9 _.\-+]*$")
_HERE = Path(__file__).resolve().parent

#: node type → (the runtime operation, what the operation needs beyond its settings).
_LINE_NODES = {"valley_fold": ("valley", None), "mountain_fold": ("mountain", None),
               "score_line": ("flat", "score"), "bend_line": ("flat", "none"),
               "crease_line": (None, None), "perforation": (None, "perforation"),
               "cut": ("cut", None), "kiss_cut": ("kiss", None)}
_SHEET_OPS = {"place": "place", "present": "present", "window": "window",
              "name_edge": "name_edge", "print_text": "print", "print_art": "art",
              "glue_flap": "flap", **{name: "lines" for name in _LINE_NODES}}
_MODEL_OPS = {"glue": "glue", "brad": "brad", "string": "string", "pin": "pin",
              "slider": "slider", "hinge": "hinge", "slide": "slide", "wheel": "wheel",
              "page": "page", "lift": "lift", "control": "control", "fold_step": "step",
              "starting_pose": "pose", "finished_pose": "pose"}
_FOLD_KINDS = ("valley", "mountain", "flat", "unassigned", "cut")


def transpile(doc: dict, bindings: dict | None = None, source_name: str = "graph") -> str:
    """The program for a graph document. Raises :class:`GraphError` on what the pack refuses."""
    return _Program(doc, bindings or {}, source_name).text()


class _Program:
    def __init__(self, doc: dict, bindings: dict, source_name: str):
        self.where = source_name
        self.bindings = bindings
        self.nodes = {node["id"]: node for node in doc.get("nodes") or []}
        self.outputs = doc.get("outputs") or {}
        self.catalogue = graph_catalogue.catalogue()["nodes"]
        self.used_ops: dict[str, set[str]] = {"sheet": set(), "model": set()}
        self.scope = graph_values.Scope(self._formulas(doc))

    # ── parameters and derived values ─────────────────────────────────────────

    def _formulas(self, doc: dict) -> dict[str, str]:
        """name → the Python of its value, for every parameter and derived value."""
        out: dict[str, str] = {}
        for name, spec in (doc.get("parameters") or {}).items():
            where = f"{self.where}: parameter {name!r}"
            if not _IDENT.match(name) or name in graph_values.RESERVED:
                raise GraphError(f"{where}: not a name a graph may use")
            table = spec.get("map")
            if table is not None:
                for option in table:
                    if not _OPTION.match(option):
                        raise GraphError(f"{where}: map key {option!r} is not a plain option")
                table = {option: graph_values.number(value, where)
                         for option, value in table.items()}
            default = spec.get("default")
            if not isinstance(default, bool | int | float | str):
                raise GraphError(f"{where}: needs a number, a boolean or an option as default")
            out[name] = (f"g_in(pliego.param(lambda: {name}, None), {default!r}, {name!r}, "
                         f"{table!r})")
        known = dict.fromkeys(out)
        for entry in doc.get("derived") or []:
            name = entry["id"]
            if not _IDENT.match(name) or name in graph_values.RESERVED or name in known:
                raise GraphError(f"{self.where}: derived value {name!r} is not a free name")
            scope = graph_values.Scope(known)
            out[name] = scope.formula(entry["expr"], f"{self.where}: derived {name!r}", ())
            known[name] = None
        return out

    # ── nodes ──────────────────────────────────────────────────────────────────

    def _order(self) -> list[str]:
        """The nodes the outputs need, each after what it reads."""
        if not self.outputs:
            raise GraphError(f"{self.where}: the graph has no outputs")
        last = set(self.outputs.values())
        if len(last) != 1:
            raise GraphError(f"{self.where}: every output of a sheet graph names the same node, "
                             "because its sheets are drawn, folded and shown together")
        order: list[str] = []

        def visit(node_id, trail):
            if node_id in trail:
                raise GraphError(f"{self.where}: node {node_id!r} reads itself")
            if node_id in order:
                return
            for source in (self.nodes[node_id].get("inputs") or {}).values():
                visit(source, (*trail, node_id))
            order.append(node_id)

        visit(next(iter(last)), ())
        return order

    def _setting(self, node: dict, name: str, extra: tuple = ()) -> str:
        """The Python of one setting, bound, given or left at its default."""
        spec = self.catalogue[node["type"]]["params"][name]
        value = (node.get("params") or {}).get(name, spec["default"])
        bound = self.bindings.get((node["id"], name))
        if bound is not None:
            value = {"expr": bound}
        where = f"{self.where}: {node['id']}.{name}"
        return self.scope.value(spec["kind"], value, where, extra)

    def _line(self, node_id: str) -> str:
        node = self.nodes[node_id]
        kind = node["type"]
        if kind not in self.catalogue:
            raise GraphError(f"{self.where}: unknown node type {kind!r}")
        unknown = set(node.get("params") or {}) - set(self.catalogue[kind]["params"])
        if unknown:
            raise GraphError(f"{self.where}: {node_id} ({kind}) has no settings {sorted(unknown)}")
        inputs = {socket: f"n_{source}" for socket, source in (node.get("inputs") or {}).items()}
        if kind == "select":
            test = self._setting(node, "when")
            return (f"n_{node_id} = {inputs['if_true']} if g_truth(({test})({{}})) "
                    f"else {inputs['if_false']}")
        before = f"{inputs.get('model') or inputs.get('sheet') or '()'} + "
        if kind == "assemble":
            before = f"{inputs['model']} + " if "model" in inputs else ""
            when = self._setting(node, "when")
            op = f"({{'op': 'sheets', 'plan': {inputs['sheet']}}},)"
            if when != "None":
                op = f"({op} if g_truth(({when})({{}})) else ())"
            return f"n_{node_id} = {before}{op}"
        if kind in ("panel", "shaped_panel"):
            before = ""
        return f"n_{node_id} = {before}({{{self._operation(node)}}},)"

    def _operation(self, node: dict) -> str:
        """The operation a node adds to its plan, as the items of a dict."""
        kind = node["type"]
        if kind in ("panel", "shaped_panel"):
            return self._panel(node)
        params = self.catalogue[kind]["params"]
        work = tuple((node.get("params") or {}).get("work") or ())
        extra = tuple(f"w{at}" for at in range(1, len(work) + 1))
        if kind in _MODEL_OPS:
            extra = ("s", *extra)
        fields = {}
        for name in params:
            seen = extra
            if kind in _MODEL_OPS and name in ("work", "count"):
                seen = ("s",) if name == "work" else ()
            elif kind in _SHEET_OPS:
                seen = ("n",) if name in ("work", "when") else ("n", *extra)
            fields["copies" if name == "count" else name] = self._setting(node, name, seen)
        if kind == "require":
            return _items({"op": "'require'", **fields})
        if kind == "finish":
            return _items({"op": "'finish'", **fields})
        if kind in _MODEL_OPS:
            fields.setdefault("name", "None")
            fields["op"] = repr(_MODEL_OPS[kind])
            self.used_ops["model"].add(_MODEL_OPS[kind])
            return _items(fields)
        self.used_ops["sheet"].add(_SHEET_OPS[kind])
        fields["op"] = repr(_SHEET_OPS[kind])
        if kind in _LINE_NODES:
            style, treatment = _LINE_NODES[kind]
            if style is None:
                style = (node.get("params") or {}).get("kind", params["kind"]["default"])
            if style not in (*_FOLD_KINDS, "kiss"):
                raise GraphError(f"{self.where}: {node['id']}: {style!r} is no kind of line")
            fields["kind"] = repr(style)
            for name in ("angle", "rest"):
                fields.setdefault(name, "None")
            if treatment is not None or "treatment" not in fields:
                fields["treatment"] = f"lambda c: {treatment!r}"
        return _items(fields)

    def _panel(self, node: dict) -> str:
        fields = {name: self._setting(node, name, ("n",) if name != "count" else ())
                  for name in self.catalogue[node["type"]]["params"]
                  if name not in ("width", "height", "outline")}
        if node["type"] == "panel":
            wide, high = (self._setting(node, name, ("n",)) for name in ("width", "height"))
            zero = "lambda c: 0.0"
            points = f"[({zero}, {zero}), ({wide}, {zero}), ({wide}, {high}), ({zero}, {high})]"
        else:
            work = (node.get("params") or {}).get("work") or ()
            seen = ("n", *(f"w{at}" for at in range(1, len(work) + 1)))
            points = self._setting(node, "outline", seen)
        style = _items({"stock": fields["stock"], "grain_deg": fields["grain"],
                        "front": fields["front"], "back": fields["back"]})
        return _items({"op": "'panel'", "name": fields["name"], "copies": fields["count"],
                       "label": fields["label"], "style": f"{{{style}}}", "points": points,
                       "moved_by": fields["moved_by"], "work": fields["work"],
                       "order": fields["order"]})

    # ── the program ────────────────────────────────────────────────────────────

    def text(self) -> str:
        lines = [self._line(node_id) for node_id in self._order()]
        last = next(iter(set(self.outputs.values())))
        if self.catalogue[self.nodes[last]["type"]]["output"] != "model" \
                or self.nodes[last]["type"] != "finish":
            raise GraphError(f"{self.where}: the outputs must name a 'finish' node")
        formulas = [f"    {name!r}: lambda: {text}," for name, text in self.scope.names.items()]
        tables = ["G_SHEET_WORK = {" + ", ".join(
                      f"{op!r}: g_{op}" for op in sorted(self.used_ops["sheet"])) + "}",
                  "G_MODEL_WORK = {" + ", ".join(
                      f"{op!r}: g_{op}" for op in sorted(self.used_ops["model"])) + "}"]
        body = "\n".join([*tables, "G_FORMULAS = {", *formulas, "}", *lines,
                          f"result = g_result(n_{last})", ""])
        return "\n".join([f'"""Sheet program of {_plain(self.where)}, by the sheet graph engine '
                          f'{ENGINE_VERSION}."""', "import math", "", "import pliego", "",
                          runtime_for(body), "", body])


def _items(fields: dict[str, str]) -> str:
    return ", ".join(f"{name!r}: {text}" for name, text in fields.items())


def _plain(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9 _.\-/]", "", text)


# ── the runtime's text ───────────────────────────────────────────────────────


def _runtime_parts() -> dict[str, str]:
    """name → source, for every function and constant of the runtime."""
    if not _PARTS:
        source = (_HERE / "graph_runtime.py").read_text(encoding="utf-8")
        for item in ast.parse(source).body:
            if isinstance(item, ast.FunctionDef):
                item.body = item.body[1:] if ast.get_docstring(item) else item.body
                _PARTS[item.name] = ast.unparse(item)
            elif isinstance(item, ast.Assign | ast.AnnAssign):
                target = item.targets[0] if isinstance(item, ast.Assign) else item.target
                _PARTS[target.id] = f"{target.id} = {ast.unparse(item.value)}"
    return _PARTS


_PARTS: dict[str, str] = {}


def runtime_for(body: str) -> str:
    """The runtime parts a program's own lines reach, in the runtime's order."""
    parts = _runtime_parts()
    given = {"G_SHEET_WORK", "G_MODEL_WORK", "G_FORMULAS"}
    wanted, todo = set(), [body]
    while todo:
        names = {word for word in re.findall(r"\b[gG]_\w+", todo.pop()) if word in parts}
        for name in names - wanted - given:
            wanted.add(name)
            todo.append(parts[name])
    return "\n\n".join(text for name, text in parts.items() if name in wanted)


def main(argv: list[str]) -> int:
    if len(argv) == 2 and argv[0] == "--catalog":
        Path(argv[1]).write_text(json.dumps(graph_catalogue.catalogue(), indent=2,
                                            ensure_ascii=False) + "\n", encoding="utf-8")
        return 0
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    path = Path(argv[0])
    print(transpile(json.loads(path.read_text(encoding="utf-8")), None, path.name))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
