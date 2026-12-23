# WaveCounter

WaveCounter is a planned browser-based people counter and consent-based video resume recorder for an Android tablet and a Raspberry Pi 5. This repository contains the approved [architecture](ARCHITECTURE.md), [requirements](REQUIREMENTS.md), technical contracts and development tooling. See the [engineering rules](AGENTS.md) and [Phase 2 backlog](TASKS.md#phase-2--implementation).

## Development setup

Use Git, PowerShell, Python 3.13, `uv` 0.12.7, and Node.js 24 LTS with npm 11. CI uses the Node version in [`.node-version`](.node-version) and the Python minor in [`.python-version`](.python-version). Open the repository root in VS Code and select `.venv/Scripts/python.exe` as the interpreter after setup.

Run these commands in PowerShell from the repository root. `npm.cmd` works even when the PowerShell policy blocks npm's `.ps1` shim.

```powershell
uv sync --locked
npm.cmd ci --no-audit
npm.cmd run browser:install
```

If you use uv to install Python and want it stored in this checkout, set `$env:UV_PYTHON_INSTALL_DIR = Join-Path $PWD '.tooling/python'` before `uv python install 3.13` and keep it set for setup in that shell. The browser command installs the headless Chromium shell. For a checkout-local browser, set `$env:PLAYWRIGHT_BROWSERS_PATH = '0'` for both browser installation and test runs. Run the browser-install command again after `npm ci` when using that setting. The optional [environment template](.env.example) contains no application secrets.

## Run the application locally

```powershell
& .\scripts\dev.ps1 Status
& .\scripts\dev.ps1 Start
& .\scripts\dev.ps1 Health
& .\scripts\dev.ps1 Restart
& .\scripts\dev.ps1 Stop
```

Run individual commands from the repository root after setup. The Windows workflow inspects port 8000, reports the listening PID, and reuses a healthy instance it already manages. Use Restart after editing server code or changing environment settings. Stop requests a graceful shutdown. If another listener owns port 8000, inspect it with `Get-CimInstance Win32_Process -Filter 'ProcessId = <PID>' | Select-Object ProcessId,CommandLine`. For a previous WaveCounter run started in a terminal, use Ctrl+C in that terminal. Startup and shutdown logs are in `.tooling/dev-server/stderr.log`.

Open `http://127.0.0.1:8000/` for the shell or `http://127.0.0.1:8000/api/v1/health/live` for the liveness check. Health checks both HTTP responses. Set `$env:WAVECOUNTER_LOG_LEVEL = 'WARNING'` to reduce application log output, or `$env:WAVECOUNTER_EXPOSE_OPENAPI = 'true'` to enable `/openapi.json` on the next Start or Restart. Playwright starts its own test server on port `8765` with an isolated database.

### SQLite setup

Startup initializes `private/wavecounter.sqlite3` relative to the working directory. To select a different local file or busy timeout, set `WAVECOUNTER_DATABASE_PATH` or `WAVECOUNTER_DATABASE_BUSY_TIMEOUT_MS` in the PowerShell environment before launching Uvicorn. The timeout defaults to `1000` ms and accepts `1`–`5000` ms. Keep the database on local storage in a service-private directory outside the web root. Playwright uses an isolated temporary file.

Startup applies [numbered migrations](wavecounter/migrations/) before serving traffic. Version 1 creates the 14-table schema and seeds the three fixed roles. Version 2 seeds disabled retention flags and preserves an existing policy row. Version 3 adds named calibration presets per tablet. Deployment must supply a complete approved policy before enabling live recording or count pruning. Stop the previous service and take a consistent backup before deploying a newer schema. If startup reports drift or an unknown version, preserve the database and investigate the migration history. See the [database contract](docs/contracts/database.md#wal-and-migrations).

### Provision staff and enroll a tablet

Run from the repository root in a trusted interactive terminal, with the same database settings used by the application.

```powershell
uv run --locked --no-sync python -m wavecounter.provision create-user waveadmin --role admin
```

The command prompts twice without echoing the password. Use a password manager to generate a unique password of at least 15 characters. Substitute `operator` or `viewer` for staff who need those roles. Disable an account and invalidate all of its sessions with `uv run --locked --no-sync python -m wavecounter.provision disable-user waveadmin`.

Open `http://127.0.0.1:8000/admin`, sign in, register a tablet, and issue an enrollment code. Deliver the tablet ID and code through the approved channel. Open `/kiosk` on the authorized browser and enter both. Keep the tablet ID for later lookup and re-enrollment. An issued code invalidates older codes and the prior session for that tablet. A revoked tablet ID stays revoked.

The local authentication origin is `http://127.0.0.1:8000` and accepts loopback clients only. Browser pages opened via `http://localhost:8000` redirect to the canonical address. For deployment, set `WAVECOUNTER_AUTH_ORIGIN` to the exact trusted HTTPS origin. The reverse proxy must preserve the original Host and pass the original scheme through the trusted proxy configuration. Set environment overrides before `scripts/dev.ps1 Restart`. See [ADR 0002](docs/adr/0002-device-enrollment-and-consent.md) for defaults and open production decisions.

### Try the kiosk camera

Open Chrome on the device whose camera you want to test. On this PC, open `http://127.0.0.1:8000/kiosk`. On an Android tablet, use the trusted HTTPS address of the application. Enroll the browser, select **Start camera**, and allow Camera access when Chrome asks. Verify the preview, actual resolution and measured frame rate. Switch tabs and return to check that the preview resumes. **Stop camera** releases the device camera. If Chrome blocks it, allow Camera access from the site's permissions and select **Try again**.

### Calibrate a tablet

Sign in as an administrator or operator. On the enrolled tablet, select **Calibrate on this tablet** in the staff workspace, then start the camera. Select the shape to edit and drag its handles. Choose the entry order, preview the geometry, and select **Publish calibration**. Crossing line endpoints snap to the counting zone boundary. To reuse a layout later, create a named preset.

From a separate computer, open **Camera calibration** and enter the tablet ID. Edit the diagram and publish it for that tablet. Check the resulting overlay on the tablet before using the layout. If another operator publishes first, load the latest revision before editing again.

## Quality checks

| Task | PowerShell command |
| --- | --- |
| Python lint | `uv run --locked --no-sync ruff check .` |
| Python formatting check | `uv run --locked --no-sync ruff format --check .` |
| Apply Python formatting | `uv run --locked --no-sync ruff format .` |
| Python type checks | `uv run --locked --no-sync mypy .` |
| Backend tests | `uv run --locked --no-sync pytest` |
| Exercise pytest-cov on smoke code | `uv run --locked --no-sync pytest --cov=tests/python/unit` |
| JavaScript lint | `npm.cmd run lint` |
| Frontend formatting check | `npm.cmd run format:check` |
| Apply frontend formatting | `npm.cmd run format` |
| JavaScript unit tests | `npm.cmd test` |
| Chromium smoke tests | `npm.cmd run test:browser` |
| Python security lint | `uv run --locked --no-sync bandit -c pyproject.toml -r .` |
| Python dependency audit | `uv run --locked --no-sync pip-audit --strict` |
| JavaScript dependency audit | `npm.cmd run audit` |
| Run all quality checks | `& .\scripts\check.ps1` |

After installing dependencies, optionally enable staged-file checks with `uv run --locked --no-sync pre-commit install`. The full checks include online advisory queries. The pytest-cov command verifies plugin wiring against smoke code while application modules are pending.

## Test layout

| Directory | Purpose |
| --- | --- |
| `tests/python/unit/` | Python smoke and unit tests. The current smoke checks SQLite WAL and rollback. |
| `tests/python/integration/` | API and SQLite startup, migrations, rollback, persistence and safe errors. |
| `tests/python/security/` | Future backend security regression tests. |
| `tests/javascript/unit/` | JavaScript unit tests. The current smoke checks ES module loading in Vitest. |
| `tests/browser/` | Playwright covers the running shell, liveness, localization, recovery and layout in desktop Chromium. The tooling fixture checks module loading. Recording tests are pending. |
| `tests/fixtures/vision/` | Deterministic detection and landmark fixtures. Use synthetic inputs without personal data. |
| `tests/fixtures/tooling/` | Synthetic HTML and ES modules shared by the tooling tests. |
| `tests/performance/` | Future benchmark procedures and sanitized results for the Android tablet and Pi. |

Desktop browser simulation checks the tooling. Real Android hardware validation must cover camera and microphone permissions, capture and codec behavior, inference and recording under sustained load. GitHub Actions uses x86-64 Linux and cannot certify Raspberry Pi runtime compatibility. Verify actual installs, imports, SQLite behavior and representative resource use on Debian 13 ARM64 before deployment.

## Dependency management

Pin Python direct dependencies in `pyproject.toml` and commit `uv.lock` with any dependency change. Use `uv lock` to resolve manifest changes or `uv lock --upgrade-package <name>` for a targeted transitive update. Update npm direct dependencies with `npm.cmd install --save-dev --save-exact <name>@<version>` and review the `package-lock.json` changes before running `npm.cmd ci`. Keep both lockfiles under version control. Review dependency license, compatibility and advisories when updating. See the [toolchain decision](docs/adr/0001-locked-development-toolchains.md). [uv locking documentation](https://docs.astral.sh/uv/concepts/projects/sync/) · [npm ci documentation](https://docs.npmjs.com/cli/v11/commands/npm-ci/)

Production uses Python 3.13 and `uv sync --locked --no-dev --no-build` on the Raspberry Pi. FastAPI and base Uvicorn are the only direct runtime packages. The Python development group, npm packages and Playwright browsers stay on developer machines and CI. Nginx, systemd, and SQLite are part of the deployment environment. CI checks changes without deploying.
