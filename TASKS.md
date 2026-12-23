# Engineering tasks

Completed items record verified work. Phase 2 tasks link to the [canonical requirements](REQUIREMENTS.md) and [traceability matrix](docs/validation/traceability-matrix.md).

## Phase 1.4 — Engineering tooling

- [x] Locked Python 3.13 and npm development installations and verified repeat installation without lockfile changes.
- [x] Configured Ruff, mypy, Pytest, pytest-cov, Bandit, pip-audit, ESLint, Prettier, Vitest and Playwright. Passed the full quality script on Windows and exercised pytest-cov separately.
- [x] Ran the SQLite, JavaScript and headless Chromium tooling smoke tests. Reserved directories for API integration, security, recording, vision fixtures and performance suites.
- [x] Validated the GitHub Actions workflow with actionlint and ran the four local pre-commit hooks against explicit source files.
- [x] Verified representative Git exclusions and confirmed that the environment template and both dependency lockfiles remain visible to Git.
- [x] Installed and imported the isolated production dependency set locally. Downloaded and hash-verified the complete Linux ARM64 Python 3.13 wheel set.
- [x] Documented PowerShell setup, runtime separation, and dependency updates in the [README](README.md) and [toolchain ADR](docs/adr/0001-locked-development-toolchains.md).

### Validation commands

Run from the repository root. The validation used a checkout-local Python and Playwright installation.

```powershell
$env:UV_PYTHON_INSTALL_DIR = Join-Path (Get-Location) '.tooling/python'
$env:PLAYWRIGHT_BROWSERS_PATH = '0'
uv python install 3.13
uv lock --python 3.13
uv sync --locked
npm.cmd install --package-lock-only --ignore-scripts --no-audit
npm.cmd ci --no-audit
npm.cmd run browser:install
& .\scripts\check.ps1
uv run --locked --no-sync pytest --cov=tests/python/unit
uv run --locked --no-sync pre-commit validate-config
uv run --locked --no-sync pre-commit run --files tests/python/unit/test_sqlite_tooling.py eslint.config.js playwright.config.js vitest.config.js tests/browser/tooling.spec.js tests/fixtures/tooling/index.html tests/fixtures/tooling/status.js tests/javascript/unit/tooling.test.js package.json .prettierrc.json
& .tooling/actionlint/actionlint.exe .github/workflows/ci.yml
uv export --locked --no-dev --no-emit-project --format requirements-txt --output-file .tooling/requirements-runtime.txt --quiet
python -m pip --disable-pip-version-check download --platform manylinux_2_17_aarch64 --platform manylinux_2_28_aarch64 --platform manylinux2014_aarch64 --python-version 3.13 --implementation cp --abi cp313 --only-binary=:all: --require-hashes --dest .tooling/arm64-wheels -r .tooling/requirements-runtime.txt
uv run --locked --no-sync pip-audit --strict --require-hashes -r .tooling/requirements-runtime.txt
git diff --check
```

Actionlint 1.7.12 was unpacked under the ignored `.tooling/` directory after verifying the release archive digest. Bandit and the Python and npm dependency audits reported no findings. GitHub-hosted execution and physical Pi and Android hardware validation were outside this local run.

## Phase 1.5 — Acceptance and foundation validation

- [x] Drafted and checked seven validation documents with 28 provisional obligations and 58 planned test or workload IDs. Recorded missing canonical sources and implementation IDs in the [traceability matrix](docs/validation/traceability-matrix.md).
- [x] Re-ran the Windows quality script, coverage smoke, four pre-commit hooks and actionlint. The [Phase 1.6 readiness report](docs/validation/foundation-readiness.md#verification) records the latest local verification and execution limits.
- [x] Verified all eight skill links and structures, 25 REST contracts, the 12-table DDL and selected constraints in memory, example calibration transforms, ten recording states, ignore rules, and the isolated runtime dependency set and Linux ARM64 wheels.

## Phase 1.6 — Foundation readiness

- [x] Established canonical requirements, approved architecture and a dependency-ordered Phase 2 backlog. Preserved QA IDs and all existing case IDs as traceability references.
- [x] Documented managed device enrollment, consent trust, durable upload abandonment and configurable retention. Kept production retention defaults pending owner approval.
- [x] Ran the locked Windows quality script and recorded structural contract validation and remaining evidence in the [foundation readiness report](docs/validation/foundation-readiness.md).

## Phase 2 — Implementation

| Task | Implementation and exit evidence | Dependencies |
| --- | --- | --- |
| P2-01 | **Complete. Scaffold the FastAPI ASGI application and native web shell.** Verified local startup and live health, the typed configuration and safe HTTP boundary, a bilingual same-origin shell, and responsive/browser recovery flows. The Windows quality script passed with nine Pytest, one Vitest and seven Playwright cases. See [P2-01 evidence](docs/validation/traceability-matrix.md#p2-01-implementation-evidence). | — |
| P2-02 | **Complete.** SQLite lifecycle, WAL, foreign keys, bounded writes and transactional migrations 001–002. Verified schema, concurrent startup, rollback, persistence and disabled retention bootstrap. The Windows quality script passed with 30 Pytest, one Vitest and seven Playwright cases. See [P2-02 evidence](docs/validation/traceability-matrix.md#p2-02-implementation-evidence). | P2-01 |
| P2-03 | **Complete.** Staff provisioning, role checks and sessions, tablet registration and one-time enrollment, revocation, CSRF and audit. Verified the bilingual interfaces and S01, S02, S07 and S08 on Windows. See [P2-03 evidence](docs/validation/traceability-matrix.md#p2-03-implementation-evidence). | P2-02 |
| P2-04 | **Complete.** Shared camera, local interruption intervals, bounded recovery, visibility and session cleanup, wake lock, and bilingual kiosk preview. Verified with deterministic fixtures and Chromium on port 8000. See [P2-04 evidence](docs/validation/traceability-matrix.md#p2-04-implementation-evidence). | P2-02, P2-03 |
| P2-05 | **Complete.** Bilingual calibration editor, named presets, normalized transforms, and atomic publication. Verified mouse and touch editing, concurrency, and separate staff and tablet workflows in Chromium on port 8000. See [P2-05 evidence](docs/validation/traceability-matrix.md#p2-05-implementation-evidence). | P2-02, P2-03, P2-04 |
| P2-06 | Build the local asset/model benchmark harness and nonoverlapping scheduler. Compare lightweight person candidates and evaluate Hand Landmarker on the real tablet. Record selection in an ADR only after measurements. | P2-04, P2-05 |
| P2-07 | Implement anonymous association, two-line crossing, timeout/recovery and direction tests. Keep candidate upgrades compatible with calibration and the fixture harness. | P2-05, P2-06 |
| P2-08 | Implement heartbeat/presence, raw count ingestion, committed receipts, IndexedDB replay, storage exhaustion feedback and retired count handling. | P2-02, P2-03, P2-07 |
| P2-09 | Implement hand-wave recognition, gesture suppression, locale-aware versioned notice and consent state. | P2-04, P2-05, P2-06 |
| P2-10 | Implement countdown, MediaRecorder capture, preview/retake/cancel and resource cleanup. | P2-04, P2-09 |
| P2-11 | Implement private media upload, idempotent Save, abandon/reconcile, playback/deletion and retention jobs. Verify interruption, race and restart outcomes. | P2-02, P2-03, P2-10 |
| P2-12 | Implement dashboard polling, analytics, auditable count corrections, bounded CSV, localized operator views and settings. | P2-03, P2-08 |
| P2-13 | Add Nginx/systemd configuration, disk safeguards, automated backups and restore rehearsal using the target Pi. | P2-08, P2-11, P2-12 |
| P2-14 | Run integrated acceptance, physical Android/Pi benchmarks, hosted CI, defensive security verification and 24-hour soak. Sign off production policy before real data collection. | P2-06, P2-07, P2-08, P2-09, P2-10, P2-11, P2-12, P2-13 |

P2-06 through P2-14 are unstarted. Optional PWA and kiosk work remains outside this backlog.
