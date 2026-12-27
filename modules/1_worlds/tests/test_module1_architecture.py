from __future__ import annotations

import ast
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
ENGINE = ROOT / "modules" / "1_worlds" / "code" / "module1_world_engine"


def test_engine_modules_have_no_duplicate_top_level_function_definitions():
    duplicates = {}
    for source in sorted(ENGINE.glob("*.py")):
        if source.name == "__init__.py":
            continue
        tree = ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
        names = {}
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                names.setdefault(node.name, []).append(node.lineno)
        repeated = {name: lines for name, lines in names.items() if len(lines) > 1}
        if repeated:
            duplicates[source.name] = repeated
    assert not duplicates, f"Duplicate top-level helpers found: {duplicates}"
