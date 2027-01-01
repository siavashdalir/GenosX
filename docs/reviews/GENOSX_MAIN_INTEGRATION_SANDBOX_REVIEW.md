# GenosX — Main Integration Sandbox Review Handout

**Purpose:** independent technical and scientific review of the integrated GenosX \`main\` branch. This is a review handout, not an implementation report or release approval.

## 1. Repository and exact source state

- Repository: \`https://github.com/siavashdalir/GenosX\`
- Review branch: \`main\`
- Integration merge commit: \`9d60d889f548ddbf70add69c8eb9ba42b187f376\`
- Feature-branch head integrated as the second merge parent: \`41182f4ba5262a3ce392f141128a6002fb6db936\`
- Previous main parent: \`a2fdf52c91894afd6226e5be0499844d751dd235\`
- Original review PR: [#3](https://github.com/siavashdalir/GenosX/pull/3) — retargeted to \`main\` and reported by GitHub as closed/merged with the integration commit above.

The integration is a two-parent merge commit. Its tree was manually reconciled rather than force-replacing \`main\` with the feature branch. Relative to the pre-merge main parent, the integration commit changes 135 paths: 112 new paths, 22 selected feature-side versions of existing files, and the merged project configuration. GitHub reports 18,205 additions and 223 deletions for that tree delta.

Subsequent commits on \`main\` update canonical documentation and add this handout; they do not change the integration source baseline identified above. To review the exact integration tree, check out the integration commit. To review the current repository state, stay on \`main\` and record its actual HEAD.

## 2. Clone and verify before doing anything else

\`\`\`bash
git clone --single-branch --branch main https://github.com/siavashdalir/GenosX.git
cd GenosX

# Record the current main HEAD and verify the integration is in its history.
git status --short --branch
git rev-parse HEAD
git merge-base --is-ancestor 9d60d889f548ddbf70add69c8eb9ba42b187f376 HEAD

# Optional: inspect the exact merge parents and the merge summary.
git show --no-patch --pretty=raw 9d60d889f548ddbf70add69c8eb9ba42b187f376
git diff --stat 9d60d889f548ddbf70add69c8eb9ba42b187f376^1 9d60d889f548ddbf70add69c8eb9ba42b187f376
\`\`\`

If the checkout or ancestry check fails, stop and report the exact failure. Do not substitute an older extracted tree or a different branch. Keep the checkout clean and record the exact SHA used for every test result.

## 3. What was integrated

### Shared execution and contracts

- \`core/genosx_core/\`: capability registry/executor, progressive enrichment engine, signed artifact registry (SAR), SCPE, SDDG and SFMR components.
- \`contracts/\`: root capability registry and versioned request/result schemas.
- Module-owned adapters under \`modules/0_registry/code/module0_registry/\` and \`modules/1_worlds/code/module1_world_engine/\`.
- \`pyproject.toml\`: packages the shared core and Module 1, adds the \`genosx\` and \`module1-world-engine\` entry points, and declares NumPy, JSON Schema and cryptographic dependencies.

### Module 1 and EV workstreams

- Reduced-order stellar/disk/planet formation and system orchestration: \`system_generation.py\`, \`system_runner.py\`, \`planet_config_builder.py\`.
- EV-01 sky catalogue and viewing-field query: \`sky_catalogue.py\`.
- EV-02 formation accounting/replay audit: \`ensemble_audit.py\`.
- EV-03 deterministic population statistics and bounded smoke runner: \`ensemble_statistics.py\` and \`fixtures/ensemble/ev03_smoke_formation.json\`.
- EV-04 Lupus 2016 ingestion, source provenance and integrity verification.
- EV-05 Lupus continuum and Kepler DR25 acquisition/completeness/observation operators.
- EV-06 calibration protocol validation and leakage controls.
- EV-07 formation-mesh sensitivity diagnostics and schema.
- Impact, thermal and geological-history utilities; Earth-analogue selection; Module 3A environment handoff; module contracts, schemas, fixtures, tests and validation scripts.

The existing Module 1 v3.1.0 baseline and canonical six-world reference material remain in the repository. Selected Module 1 subsystem files were reconciled to support the new system/history/handoff path. Module 0B was extended to load and freeze the versioned planetary-science priors.

## 4. Important architecture and release boundaries

- System formation is a reduced-order disk-growth/population model, not an N-body integrator or hydrodynamic disk solver.
- Module 1 remains abiotic. Environmental eligibility is not evidence of organisms or realized life; Module 3A owns life/evolution outcomes.
- The six historical worlds remain reference/test material, not required population-generation targets or templates.
- Observation operators and calibration tools are opt-in. Their presence does not mean official survey data have been acquired, empirical calibration has been performed, or posterior uncertainty has been established.
- Full-world generation is fail-closed behind a signed production-readiness attestation bound to the exact reviewed commit. Do not create or bypass an approval during this review.
- Runtime artifacts, source-data downloads, SAR databases, credentials and review outputs must remain outside the Git checkout.

## 5. Validation sequence

Use Python 3.11 or newer. Do not rely on GitHub Actions as acceptance evidence; the existing Module 1 workflow uses a self-hosted runner and this review should be reproducible locally.

\`\`\`bash
python -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev,kepler-dr25]"

export PYTHONPATH="core:modules/0_registry/code:modules/1_worlds/code"
export MODULE0_DATA_DIR="modules/0_registry/data"

# 1. Syntax/import compilation.
python -m compileall -q core modules/0_registry/code modules/1_worlds/code

# 2. Canonical documentation and local-link checks.
python scripts/validate_project_docs.py

# 3. Contract, Module 0 and Module 1 tests.
python -m pytest -q \
  tests/contracts \
  tests/0_registry \
  tests/test_genosx_pipeline.py \
  modules/1_worlds/tests

# 4. Bounded EV-03 smoke only; output is outside the repository.
SMOKE_ROOT="$(mktemp -d /tmp/genosx-ev03-review.XXXXXX)"
python -m module1_world_engine.ensemble_statistics \
  --count 3 \
  --seed 222 \
  --bootstrap-seed 9 \
  --bootstrap-replicates 20 \
  --formation-json fixtures/ensemble/ev03_smoke_formation.json \
  --output "$SMOKE_ROOT/ev03"
\`\`\`

Record exact commands, exit codes, test counts, skips, warnings, generated manifest paths and hashes. Inspect the bounded smoke manifest and generated artifacts; command completion alone is not acceptance evidence. If dependencies or Module 0 data are missing, report the blocker and do not silently mock production registry behavior.

## 6. Review scope and open scientific gates

Assess EV-01 through EV-07 separately and assess the 15 cross-cutting engineering domains in \`docs/PLANETARY_EVOLUTION_MASTER_PLAN.md\` and \`modules/1_worlds/docs/EV_REMEDIATION_AND_EV03_SPEC.md\`.

At minimum, investigate:

- EV-01: catalogue observables, field-of-view/limiting-magnitude logic, ID namespace, renderer/camera integration and visual-density acceptance.
- EV-02: per-annulus mass conservation, replay trust boundary, audit enforcement, resolution caps and the known physical formation-mesh non-convergence. The previously reported B6 sensitivity remains a production blocker; the diagnostic is not a convergence certificate.
- EV-03: determinism, population denominators, zero-planet systems, statistics, artifact manifests, output isolation and bounded limits.
- EV-04: real CDS source retrieval, immutable raw data, hashes, row/detection-count reconciliation and provenance.
- EV-05: Kepler target/asset provenance, geometric transit probability vs pipeline completeness, Lupus selection/censoring/noise treatment and real-survey recovery.
- EV-06: protocol validation vs actual fitting, independent holdout separation, identifiability, posterior uncertainty and predictive checks. No empirical fit is claimed.
- EV-07: requested vs effective mesh resolution, cap behavior, audit failures, convergence metrics and independent physical benchmarks. No blind validation or certification is claimed.
- Shared core: capability registration, executor trust boundary, exact-SHA approval verification, source/runtime integrity, SAR signatures, path isolation, failure propagation and module contract ownership.
- Module 0/1 and downstream boundaries: immutable snapshot, prior validation, Module 1 → Module 2/3A schema compatibility and whether Module 2/3A implementations are actually active rather than merely described by contracts.

Do not run the full EV-02 production batch, the full 138-entry EV-01 catalogue, full-world generation, or live Lupus/Kepler acquisition during the initial review. Live source acquisition should be a separately bounded and explicitly authorized follow-up after code/test review.

## 7. Current known limitations and risks

- No compile, pytest, schema, smoke or runtime validation has yet been executed against the merged tree in this session.
- An attempted sandbox clone failed because the available environment could not resolve \`github.com\`; GitHub API inspection verified repository metadata/tree/PR state but is not runtime evidence.
- Physical formation-mesh convergence remains unresolved and blocks EV-02 production readiness.
- The formation and planetary models are reduced-order approximations; they are not N-body, hydrodynamic-disk or fully coupled geophysical simulations.
- Live Lupus and Kepler acquisition/reconciliation, empirical observation validation, posterior calibration and blind holdout validation remain outstanding.
- Module 2 and Module 3A implementation/compatibility must be verified independently; contracts and handoff schemas alone do not establish working downstream simulations.
- The self-hosted Module 1 CI workflow is not a substitute for local review and is not an acceptance dependency here.

## 8. Required review report

Return a review pinned to the exact SHA actually tested. Include:

1. Checkout SHA, clean/dirty status and merge-parent verification.
2. Python/platform/dependency versions and exact commands.
3. Compile, documentation, schema, contract, Module 0 and Module 1 test results with counts/skips/exit codes.
4. Bounded EV-03 smoke manifest and artifact-integrity findings.
5. EV-01 through EV-07 status individually: implemented, tested, scientifically validated, blocked or not run.
6. Assessment of all 15 engineering domains, with severity, file/line references and reproducible evidence.
7. Security findings, downstream compatibility, scientific assumptions and known model limitations.
8. A clear verdict: review complete/approved, changes required, or blocked/incomplete. Never infer a pass from source presence or authored tests.

**Release boundary:** this merge makes the integrated source available on \`main\` for independent sandbox review. It is not production approval, scientific certification, or authorization to run the full generation workload.
