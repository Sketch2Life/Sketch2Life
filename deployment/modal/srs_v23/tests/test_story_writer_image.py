"""The two story workers must carry the whole offline story writer."""

import ast
import subprocess
import sys
from pathlib import Path, PurePosixPath

import pytest

MODAL = Path(__file__).resolve().parents[1]


def _source_file(expression, assignments):
    if isinstance(expression, ast.Call) and isinstance(expression.func, ast.Name) and expression.func.id == "str":
        return _source_file(expression.args[0], assignments)
    if isinstance(expression, ast.Name):
        return MODAL if expression.id == "_MODULE_DIR" else _source_file(assignments[expression.id], assignments)
    if isinstance(expression, ast.BinOp) and isinstance(expression.op, ast.Div):
        return _source_file(expression.left, assignments) / ast.literal_eval(expression.right)
    raise ValueError(ast.unparse(expression))


@pytest.mark.parametrize("image_name", ["_story_text_image", "_qwen_vllm_image"])
def test_story_writer_imports_and_loads_prompts_with_only_image_files(image_name):
    tree = ast.parse((MODAL / "language_audio_app.py").read_text(encoding="utf-8"))
    assignments = [node for node in tree.body if isinstance(node, ast.Assign)
                   and isinstance(node.targets[0], ast.Name)]
    values = {node.targets[0].id: node.value for node in assignments}
    helper = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "_with_story_writer")
    namespace = {"_MODULE_DIR": MODAL, "_STORY_WRITER_FILES": ast.literal_eval(values["_STORY_WRITER_FILES"])}
    exec(compile(ast.Module(body=[helper], type_ignores=[]), "<image helper>", "exec"), namespace)

    class Image:
        def __init__(self):
            self.files = {}

        def add_local_file(self, source, destination):
            self.files[destination] = str(source)
            return self

    image = Image()
    for assignment in assignments:
        if assignment.targets[0].id != image_name:
            continue
        for call in ast.walk(assignment.value):
            if isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == "_with_story_writer":
                assert call.args[0].id == image_name
                namespace["_with_story_writer"](image)
            if (isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute)
                    and call.func.attr == "add_local_file" and len(call.args) >= 2):
                destination = ast.literal_eval(call.args[1])
                if destination in {"/root/video_director.py", "/root/learning_story.py", "/root/story_lint.py"}:
                    image.add_local_file(_source_file(call.args[0], values), destination)

    package = MODAL / "story_writer"
    expected = {
        f"/root/story_writer/{path.relative_to(package).as_posix()}": str(path)
        for path in package.rglob("*")
        if path.is_file() and "__pycache__" not in path.parts
    }
    assert {name: path for name, path in image.files.items() if name.startswith("/root/story_writer/")} == expected

    modules = {}
    for destination, path in image.files.items():
        relative = PurePosixPath(destination).relative_to("/root")
        if relative.suffix != ".py":
            continue
        is_package = relative.name == "__init__.py"
        name = ".".join(relative.parent.parts if is_package else relative.with_suffix("").parts)
        modules[name] = path, is_package

    # An isolated interpreter with no repository path can resolve only the mount list and the stdlib.
    program = f"modules = {modules!r}\n" + r"""
import importlib.abc
import importlib.util
import sys
from pathlib import Path

class MountedModules(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def find_spec(self, fullname, path=None, target=None):
        if fullname in modules:
            source, is_package = modules[fullname]
            return importlib.util.spec_from_loader(fullname, self, origin=source, is_package=is_package)

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        path = Path(module.__spec__.origin)
        module.__file__ = str(path)
        exec(compile(path.read_bytes(), str(path), "exec"), module.__dict__)

sys.meta_path.insert(0, MountedModules())
import video_director
from story_writer import checks, kinds, staging
from story_writer.prompts import prompt_text

assert callable(video_director.generate)
assert callable(video_director.review_input)
assert prompt_text("writer", "system")
assert prompt_text("reviewer", "quality_rubric")
assert prompt_text("rewrite", "quality_repair")
assert "modal" not in sys.modules
assert "sketch2life" not in sys.modules
"""
    result = subprocess.run([sys.executable, "-I", "-S", "-B", "-c", program],
                            capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stderr
