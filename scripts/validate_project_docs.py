#!/usr/bin/env python3
"""Validate the current GenosX knowledge base and its internal references."""
from __future__ import annotations

import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = [
    "docs/README.md",
    "docs/PROJECT_RAG_GUIDE.md",
    "docs/GENOSX_HANDOUT.md",
    "docs/DOCS_MAINTENANCE_PROTOCOL.md",
    "docs/PROMPT_ENGINEERING_PLAYBOOK.md",
    "docs/PLANETARY_EVOLUTION_MASTER_PLAN.md",
    "docs/SCIENTIFIC_SOURCES_AND_PRIORS.md",
    "docs/knowledge_index.json",
    "fixtures/project_state.json",
]
errors: list[str] = []
for rel in REQUIRED:
    if not (ROOT / rel).is_file():
        errors.append(f"missing required knowledge-base file: {rel}")

for rel in ("docs/knowledge_index.json", "fixtures/project_state.json"):
    path = ROOT / rel
    if path.exists():
        try:
            json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f"invalid JSON in {rel}: {exc}")

index_path = ROOT / "docs/knowledge_index.json"
if index_path.exists():
    index = json.loads(index_path.read_text(encoding="utf-8"))
    for rel in index.get("retrieval_order", []):
        if not (ROOT / rel).exists():
            errors.append(f"knowledge index retrieval path does not exist: {rel}")
    for layer, paths in index.get("layers", {}).items():
        for rel in paths:
            if not (ROOT / rel).exists():
                errors.append(f"knowledge index layer {layer} points to missing path: {rel}")

# Validate local Markdown links in canonical documentation.
for md in (ROOT / "docs").rglob("*.md"):
    content = md.read_text(encoding="utf-8")
    for target in re.findall(r"\[[^\]]*\]\(([^)]+)\)", content):
        target = target.split("#", 1)[0]
        if not target or "://" in target or target.startswith("mailto:"):
            continue
        resolved = (md.parent / target).resolve()
        if not resolved.exists():
            errors.append(f"broken local link in {md.relative_to(ROOT)}: {target}")

if errors:
    print("GenosX documentation/RAG validation FAILED:")
    for error in errors:
        print(f"- {error}")
    sys.exit(1)

print("GenosX documentation/RAG validation passed.")
print(f"Validated {len(REQUIRED)} required files, JSON indexes/state and local Markdown links.")