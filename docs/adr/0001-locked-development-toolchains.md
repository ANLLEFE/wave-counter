# ADR 0001 — Locked development toolchains

**Status.** Accepted for Phase 1.4 tooling.

## Context

WaveCounter develops on Windows PowerShell and runs on Debian 13 ARM64 with 2 GB RAM. CI needs repeatable installs and must keep the development toolchain off the production Pi. The browser uses native ES modules. Python 3.13 and the FastAPI/Uvicorn baseline come from [AGENTS.md](../../AGENTS.md).

## Decision

Use `uv` with one checked-in `uv.lock` and separate project dependencies and development groups. Sync the locked dependencies with `--no-dev --no-build` in production. Use npm and `package-lock.json` for frontend development and CI only. Use standard tool commands for individual checks and a small PowerShell script to aggregate results. Pin CI action sources to commit SHAs and cache package downloads using the lockfiles.

## Trade-offs and validation

Separate hand-maintained requirements sets would avoid a project manager dependency but would duplicate manifests or require a separate compile workflow. The uv lock covers the Windows and Linux environments centrally, and ARM64 artifact availability can be checked from the same lock. npm provides a clean lockfile install while preserving native JavaScript delivery. Validate actual Pi installations and native imports separately from wheel availability checks. Revisit the production dependency set when app code requires a new library or when a supported ARM64 wheel is unavailable.
