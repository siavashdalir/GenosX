# GenosX

GenosX is organized around its scientific modules. Each module has a short `module.mf` that records its role, interfaces, artifacts and validation command. Module-owned adapters remain in the module that owns the boundary; `integrations/module_flow.mf` is the cross-module map.

## Repository layout

```text
GenosX/
├── modules/
│   ├── 0_registry/       # Current Module 0 V3 implementation
│   ├── 1_worlds/         # Active Module 1 v3.1.0 Final Hybrid
│   ├── 2_chemistry/      # Build pending; three-model candidate comparison
│   ├── 3a_evolution/     # Build pending; three-model candidate comparison
│   └── 3b_lore/          # Normalized single-file Gemini/Drive runner
├── integrations/         # Cross-module flow and contract tests
├── tests/                # Tests grouped by module and integration boundary
└── archive/v0/           # Historical code and small output snapshots only
```

Module 1 is active on `main` as release `v3.1.0-final-hybrid`. Begin with the [Module 1 Independent Technical Review Brief](modules/1_worlds/docs/INDEPENDENT_REVIEW_BRIEF.md) for a structured overview suitable for an independent LLM review. The [Complete Technical and Operating Guide](modules/1_worlds/docs/MODULE1_COMPLETE_GUIDE.md) provides the detailed scientific procedure, interfaces, artifacts, validation steps, known limitations and downstream compatibility evidence.

Module 2 derives biome chemistry, viable chemical backbones, realm layers and unique solvent registries from Module 1 world/biome outputs. Its new three-model implementation is still pending.

Module 3A consumes Module 1 world context and Module 2 chemistry/realm outputs to simulate life, lineages, ecology, abilities and evolution. Its new three-model implementation is still pending. Historical evidence shows the Module 3A input loader accepted all six reference worlds, but the full evolutionary simulation remains blocked by downstream adapter/evaluator defects; input compatibility must not be mistaken for a completed life simulation.

The separate EV-01/EV-02 stellar-system ensemble extension is being developed on its own branch and is not silently included in the v3.1.0 release. Its code and tests exist on `feat/module1-ensemble-validation`, but full production generation and the batch EV-02 audit report remain pending. The review brief documents the extension architecture and evidence boundary.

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
