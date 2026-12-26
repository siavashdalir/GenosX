# GenosX

GenosX is organized around its scientific modules. Each module has a short `module.mf` that records its role, interfaces, artifacts and validation command. Module-owned adapters remain in the module that owns the boundary; `integrations/module_flow.mf` is the cross-module map.

## Repository layout

```text
GenosX/
├── modules/
│   ├── 0_registry/       # Current Module 0 V3 implementation
│   ├── 1_worlds/         # Build pending; three-model comparison
│   ├── 2_chemistry/      # Build pending; three-model comparison
│   ├── 3a_evolution/     # Build pending; three-model comparison
│   └── 3b_lore/          # Normalized single-file Gemini/Drive runner
├── integrations/         # Cross-module flow and contract tests
├── tests/                # Tests grouped by module and integration boundary
└── archive/v0/            # Historical code and small output snapshots only
```

There is deliberately no `src/GenosX` nesting. The current `modules/1_worlds`, `modules/2_chemistry` and `modules/3a_evolution` folders contain only their `module.mf` build plans; their old implementations live only under `archive/v0/`. This prevents a historical implementation from being mistaken for the pending three-model merge. Module 3B's single-file runner is a local execution baseline, not a claim that the three-model comparison is complete. The v0 Module 3A generated outputs, notebooks, Kaggle setup, handoff ZIPs, duplicate handoff folders, reports and large Module 3B run archive are excluded.

## Setup and tests

```bash
python -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
pytest -q
```

To enable Module 3B Gemini and Google Drive support:

```bash
pip install -e '.[gemini]'
export GEMINI_API_KEY='...'
export GDRIVE_FOLDER_ID='...'
export GDRIVE_TOKEN_PATH='/secure/path/to/authorized-user-token.json'
python modules/3b_lore/code/module3b.py --input-roots /path/to/module3a/outputs --work-dir runs/3b_lore
```

Module 3B keeps a local SQLite checkpoint and can pull/push it to Drive when Drive configuration is supplied. Keep API keys, OAuth token JSON, credentials and run-time state outside this repository.
