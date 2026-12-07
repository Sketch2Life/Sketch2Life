"""Require review of new text drawing sites in backend source."""

from __future__ import annotations

import ast
import re
import tokenize
from collections import Counter
from pathlib import Path
from textwrap import dedent

import pytest

_SOURCE_ROOT = Path(__file__).resolve().parents[2] / "src"
_STORY_VIDEO = "sketch2life/infrastructure/story_video"
_ASSEMBLER = f"{_STORY_VIDEO}/ffmpeg_assembler.py"
_RENDERER = f"{_STORY_VIDEO}/layers/renderer.py"
_WHITEBOARD = "sketch2life/infrastructure/media/whiteboard_renderer_v2.py"

# Each entry gives the current number of occurrences in a specific file and function.
_ALLOWED_SITES = {
    (_ASSEMBLER, "_subtitle_image", "text"): 1,
    (_ASSEMBLER, "FfmpegAssembler._label_filter", "drawtext"): 1,
    (_RENDERER, "LayerRenderer._draw_number", "text"): 1,
    (_RENDERER, "LayerRenderer._draw_pill", "text"): 1,
    (_WHITEBOARD, "_frame", "text"): 1,
    (_WHITEBOARD, "render_scene_pilot", "text"): 2,
}
_PILLOW_METHODS = {"text", "multiline_text"}
_PILLOW_MODULES = {"PIL.ImageDraw", "PIL.ImageDraw2"}
_FILTER_NAMES = {"drawtext", "subtitles", "ass"}
_FILTER = re.compile(r"(?<![\w.-])(drawtext|subtitles|ass)(?:@[\w.-]+)?\s*=")
_COMMAND_FILES = {".bat", ".cmd", ".ffgraph", ".ffscript", ".ps1", ".sh"}


def _name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return ""


def _string(node: ast.AST) -> str:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return ""


def _literal_fragments(node: ast.AST) -> str:
    """Join visible fragments while keeping a boundary for computed expressions."""
    if isinstance(node, ast.JoinedStr):
        return "".join(_literal_fragments(value) for value in node.values)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return _literal_fragments(node.left) + _literal_fragments(node.right)
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return "\0"


def _pillow_constructors(nodes: tuple[ast.AST, ...]) -> set[str]:
    modules = set(_PILLOW_MODULES)
    constructors: set[str] = set()
    for node in nodes:
        if isinstance(node, ast.Import):
            modules.update(
                alias.asname or alias.name for alias in node.names
                if alias.name in _PILLOW_MODULES
            )
        if isinstance(node, ast.ImportFrom) and node.module == "PIL":
            modules.update(
                alias.asname or alias.name for alias in node.names
                if f"PIL.{alias.name}" in _PILLOW_MODULES
            )
        if isinstance(node, ast.ImportFrom) and node.module in _PILLOW_MODULES:
            constructors.update(
                alias.asname or alias.name for alias in node.names
                if alias.name in {"Draw", "ImageDraw"}
            )
    constructors.update(
        f"{module}.{name}" for module in modules for name in ("Draw", "ImageDraw")
    )
    return constructors


class _DrawingScan(ast.NodeVisitor):
    def __init__(self, tree: ast.Module) -> None:
        self.hits: list[tuple[str, str, int]] = []
        self._scope: list[str] = []
        nodes = tuple(ast.walk(tree))
        self._constructors = _pillow_constructors(nodes)
        self._pillow_receivers: set[str] = set()
        for node in nodes:
            if isinstance(node, ast.Assign) and self._is_pillow_constructor(node.value):
                self._pillow_receivers.update(ast.unparse(target) for target in node.targets)
            if isinstance(node, ast.AnnAssign) and self._is_pillow_constructor(node.value):
                self._pillow_receivers.add(ast.unparse(node.target))
        self._seen_pillow_methods: set[ast.Attribute] = set()
        rebound = {node.id for node in nodes
                   if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)}
        rebound.update(node.arg for node in nodes if isinstance(node, ast.arg))
        self._sqlalchemy = {
            alias.asname or alias.name
            for statement in tree.body if isinstance(statement, ast.Import)
            for alias in statement.names if alias.name == "sqlalchemy"
        } - rebound
        self._called = {
            ast.unparse(node.func) for node in nodes
            if isinstance(node, ast.Call) and isinstance(node.func, (ast.Name, ast.Attribute))
        }
        self._docstrings = {
            node.body[0].value for node in nodes
            if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
            and node.body and isinstance(node.body[0], ast.Expr)
            and isinstance(node.body[0].value, ast.Constant)
        }

    def _record(self, operation: str, line: int) -> None:
        self.hits.append((".".join(self._scope) or "<module>", operation, line))

    def _visit_scope(self, node: ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        self._scope.append(node.name)
        self.generic_visit(node)
        self._scope.pop()

    visit_ClassDef = _visit_scope
    visit_FunctionDef = _visit_scope
    visit_AsyncFunctionDef = _visit_scope

    def _is_pillow_constructor(self, node: ast.AST | None) -> bool:
        return isinstance(node, ast.Call) and ast.unparse(node.func) in self._constructors

    def _pillow_method(self, node: ast.AST) -> None:
        if not isinstance(node, ast.Attribute) or node.attr not in _PILLOW_METHODS:
            return
        if node in self._seen_pillow_methods or (
            node.attr == "text"
            and isinstance(node.value, ast.Name)
            and node.value.id in self._sqlalchemy
        ):
            return
        self._seen_pillow_methods.add(node)
        self._record(node.attr, node.lineno)

    def visit_Attribute(self, node: ast.Attribute) -> None:
        if node.attr in _PILLOW_METHODS and isinstance(node.ctx, ast.Load) and (
            self._is_pillow_constructor(node.value)
            or ast.unparse(node.value) in self._pillow_receivers
        ):
            self._pillow_method(node)
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        self._pillow_method(node.func)
        function = _name(node.func)
        if function == "partial" and node.args:
            self._pillow_method(node.args[0])
        if function == "getattr" and len(node.args) >= 2:
            method = _string(node.args[1])
            if method in _PILLOW_METHODS:
                self._record(method, node.lineno)
        if function == "methodcaller" and node.args:
            method = _string(node.args[0])
            if method in _PILLOW_METHODS:
                self._record(method, node.lineno)
        if isinstance(node.func, ast.Attribute) and function in _FILTER_NAMES:
            self._record(function, node.lineno)
        if function in {"filter", "filter_", "filter_multi_output"}:
            for argument in node.args[:2]:
                name = _string(argument)
                if name in _FILTER_NAMES:
                    self._record(name, node.lineno)
        self.generic_visit(node)

    def visit_Assign(self, node: ast.Assign) -> None:
        if any(ast.unparse(target) in self._called for target in node.targets):
            self._pillow_method(node.value)
        self.generic_visit(node)

    def visit_AnnAssign(self, node: ast.AnnAssign) -> None:
        if node.value is not None and ast.unparse(node.target) in self._called:
            self._pillow_method(node.value)
        self.generic_visit(node)

    def visit_Constant(self, node: ast.Constant) -> None:
        if node not in self._docstrings:
            for match in _FILTER.finditer(_string(node)):
                self._record(match[1], node.lineno)

    def visit_BinOp(self, node: ast.BinOp) -> None:
        if isinstance(node.op, ast.Add):
            left = _literal_fragments(node.left)
            joined = left + _literal_fragments(node.right)
            for match in _FILTER.finditer(joined):
                if match.start() < len(left) < match.end():
                    self._record(match[1], node.lineno)
        self.generic_visit(node)


def _unapproved_drawings(path: str, source: str) -> list[str]:
    if path.lower().endswith(".py"):
        tree = ast.parse(source, filename=path)
        scan = _DrawingScan(tree)
        scan.visit(tree)
        hits = scan.hits
    else:
        hits = [
            ("<script>", match[1], line)
            for line, text in enumerate(source.splitlines(), 1)
            if not text.lstrip().startswith("#")
            for match in _FILTER.finditer(text)
        ]

    used: Counter[tuple[str, str, str]] = Counter()
    unexpected = []
    for function, operation, line in sorted(hits, key=lambda hit: hit[2]):
        site = (path, function, operation)
        used[site] += 1
        if used[site] > _ALLOWED_SITES.get(site, 0):
            unexpected.append(f"{path}:{line}: {function} uses {operation}")
    return unexpected


def test_backend_text_drawing_sites_are_allow_listed() -> None:
    assert _SOURCE_ROOT.is_dir()
    unexpected = []
    for path in sorted(_SOURCE_ROOT.rglob("*")):
        suffix = path.suffix.lower()
        if suffix == ".py":
            with tokenize.open(path) as source:
                text = source.read()
        elif suffix in _COMMAND_FILES:
            text = path.read_text(encoding="utf-8")
        else:
            continue
        unexpected.extend(_unapproved_drawings(path.relative_to(_SOURCE_ROOT).as_posix(), text))

    assert not unexpected, "Unapproved text drawing sites\n" + "\n".join(unexpected)


@pytest.mark.parametrize(
    ("expression", "operation"),
    [
        ("draw.text(xy, phrase)", "text"),
        ("brush.multiline_text(xy, phrase)", "multiline_text"),
        ("get_canvas(image).text(xy, phrase)", "text"),
        ("PIL.ImageDraw.Draw(image).text(xy, phrase)", "text"),
        ("getattr(brush, 'text')(xy, phrase)", "text"),
        ("operator.methodcaller('multiline_text', xy, phrase)(brush)", "multiline_text"),
        ("paint = brush.text\n    paint(xy, phrase)", "text"),
        ("partial(brush.text, xy)(phrase)", "text"),
        ("f'drawtext=textfile={path}'", "drawtext"),
        ("subprocess.run(['ffmpeg', '-vf', f'subtitles={path}'])", "subtitles"),
        ("filters = '[0:v]ass=words.ass[v]'", "ass"),
        ("filters = 'sub' + f'titles@id={path}'", "subtitles"),
        ("ffmpeg.filter(stream, 'drawtext', text=phrase)", "drawtext"),
        ("stream.filter('ass', filename=path)", "ass"),
    ],
)
def test_synthetic_text_drawing_is_rejected(expression: str, operation: str) -> None:
    assert _unapproved_drawings("new.py", f"def wrapper():\n    {expression}\n") == [
        f"new.py:2: wrapper uses {operation}"
    ]


def test_aliased_pillow_wrapper_is_checked_at_its_definition() -> None:
    source = dedent("""\
        from PIL.ImageDraw import Draw as brush
        class Painter:
            def label(self, image, phrase):
                pen = brush(image)
                pen.text((0, 0), phrase)
    """)
    assert _unapproved_drawings("wrapper.py", source) == ["wrapper.py:5: Painter.label uses text"]


def test_wrapper_returning_a_bound_pillow_method_is_checked() -> None:
    source = dedent("""\
        from PIL import ImageDraw as graphics
        def wrapper(image):
            canvas = graphics.Draw(image)
            return canvas.text
    """)
    assert _unapproved_drawings("wrapper.py", source) == ["wrapper.py:4: wrapper uses text"]


def test_ffmpeg_command_file_is_scanned() -> None:
    assert _unapproved_drawings("new.sh", "ffmpeg -vf 'subtitles=words.srt' out.mp4") == [
        "new.sh:1: <script> uses subtitles"
    ]


def test_allow_list_is_limited_to_the_exact_file_function_and_operation() -> None:
    source = "def _subtitle_image():\n    draw.text(xy, phrase)\n"
    assert _unapproved_drawings(_ASSEMBLER, source) == []
    assert _unapproved_drawings("another.py", source) == [
        "another.py:2: _subtitle_image uses text"
    ]
    assert _unapproved_drawings(_ASSEMBLER, source.replace("_subtitle_image", "other")) == [
        f"{_ASSEMBLER}:2: other uses text"
    ]
    assert _unapproved_drawings(_ASSEMBLER, source.replace("text(", "multiline_text(")) == [
        f"{_ASSEMBLER}:2: _subtitle_image uses multiline_text"
    ]
    assert _unapproved_drawings(_ASSEMBLER, source + "    other.text(xy, phrase)\n") == [
        f"{_ASSEMBLER}:3: _subtitle_image uses text"
    ]


def test_shape_rendering_sql_and_comments_are_ignored() -> None:
    source = dedent('''\
        """Notes about an old subtitles= filter."""
        import sqlalchemy as sa
        from PIL import ImageDraw
        # drawer.text(xy, phrase)
        drawer = ImageDraw.Draw(image)
        drawer.rectangle(box)
        session.execute(sa.text("SELECT 1"))
    ''')
    assert _unapproved_drawings("new.py", source) == []
