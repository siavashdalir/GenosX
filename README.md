# GenosX

GenosX is a modular scientific generation and evolution pipeline. Each module owns its scientific implementation and machine-readable contracts; shared execution and artifact infrastructure lives in `core/genosx_core`. Cross-module ownership and data flow are documented in `integrations/`.

## Repository layout

```text
GenosX/
├── contracts/            # Root contract registry and request/result schemas
├── core/genosx_core/     # Capability execution, PEE, signed artifact registry and validation
├── modules/
│   ├── 0_registry/       # Immutable scientific registry and planetary priors
│   ├── 1_worlds/         # World generation, system formation and EV-01–EV-07 tooling
│   ├── 2_chemistry/      # Chemistry and realm generation; implementation remains pending
│   ├── 3a_evolution/     # Life/evolution simulation; implementation remains pending
│   └── 3b_lore/          # Lore/content layer
├── integrations/         # Cross-module contracts and flow map
├── fixtures/             # Bounded generation and validation inputs
├── scripts/              # Explicit validation runners
├── tests/                # Shared execution/contract tests
└── archive/v0/           # Historical code and reference snapshots
```

## Current integration state

The EV-01 through EV-07 development work has been integrated into `main` while preserving the existing Module 1 v3.1.0 generation baseline and its canonical reference outputs. The integration adds:

- a reduced-order stellar-disk and planetary-system formation engine, system runner, sky catalogue, population statistics and formation audit/resolution diagnostics;
- planetary thermal, impact and geological-history utilities, Earth-analogue selection and downstream environment handoffs;
- Lupus 2016 and Kepler DR25 observation/acquisition tooling, calibration protocol validation and scientific request/result schemas;
- a shared capability registry/executor, progressive enrichment engine, signed artifact registry and module-owned capability adapters;
- bounded fixtures, tests, validation scripts and engineering documentation.

**Integration is not scientific release certification.** The source and tests are present, but this integration has not yet been independently reviewed or executed in a local sandbox. EV-01 renderer acceptance, EV-02 physical convergence/production audit, EV-04 live source reconciliation, EV-05 real-survey validation, EV-06 empirical calibration and EV-07 blind validation remain evidence gates. No production generation or scientific convergence certificate is implied.

Start with the [GenosX sandbox review handout](docs/reviews/GENOSX_MAIN_INTEGRATION_SANDBOX_REVIEW.md), then consult the [EV remediation specification](modules/1_worlds/docs/EV_REMEDIATION_AND_EV03_SPEC.md), [Module 1 operating guide](modules/1_worlds/docs/MODULE1_COMPLETE_GUIDE.md), and [shared contract architecture](docs/MACHINE_READABLE_CONTRACTS_AND_REGISTRIES.md).

## Setup

Python 3.11 or newer is required.

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev,kepler-dr25]"
```

The `kepler-dr25` extra installs the scientific/FITS stack used by the Kepler completeness-product tooling. The core package includes NumPy, JSON Schema validation and cryptographic support.

## Safe validation

From the repository root:

```bash
export PYTHONPATH="core:modules/0_registry/code:modules/1_worlds/code"
export MODULE0_DATA_DIR="modules/0_registry/data"
python -m compileall -q core modules/0_registry/code modules/1_worlds/code
python -m pytest -q tests/contracts tests/0_registry tests/test_genosx_pipeline.py modules/1_worlds/tests
```

Use the review handout for the staged test sequence and bounded EV smoke commands. Do not run production system/world generation, bulk catalogue generation, or live survey acquisition as part of an initial sandbox review.

## Module 3B Gemini and Google Drive support

```bash
python -m pip install -e ".[gemini]"
export GEMINI_API_KEY="..."
export GDRIVE_FOLDER_ID="..."
export GDRIVE_TOKEN_PATH="/secure/path/to/authorized-user-token.json"
python modules/3b_lore/code/module3b.py --input-roots /path/to/module3a/outputs --work-dir runs/3b_lore
```

Keep API keys, OAuth token JSON, credentials and runtime state outside the repository.
