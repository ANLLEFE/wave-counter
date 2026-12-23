---
name: wavecounter-testing
description: Validate WaveCounter with Pytest, Playwright, deterministic vision fixtures, and benchmarks on the real Android tablet.
---

# WaveCounter testing

## Purpose

Verify counting accuracy, consent and recording flows, persistence, and device performance through normal entry points.

## Activation conditions

Use for test planning, regression coverage, release validation, or performance measurement.

## Mandatory engineering rules

- Use Pytest for domain and API integration tests and Playwright for browser E2E flows. Use a temporary SQLite database with real migrations and isolated storage where relevant.
- Use deterministic timestamped detections and landmarks and controlled clocks for state-machine fixtures. Use synthetic or authorized prerecorded inputs for browser tests. Keep private recordings out of fixtures and artifacts.
- Cover permissions, recording timing, camera sharing, preview, retake, save, interrupted uploads, and retry. Use fake media where supported and cover hardware-sensitive behavior separately on the target Android tablet.
- Exercise the target tablet for sustained latency, throughput, count accuracy, memory behavior, and recording duration while counting and gesture inference are active. Record browser version, device, configuration, inputs, and conditions.
- Report commands, environments, results, and any skips or blocked checks. Report a test as passing only after execution confirms it.

## Implementation workflow

1. Turn each changed invariant into an observable assertion. Use unit tests for state transitions, integration tests for persistence and authorization, and browser E2E for user journeys.
2. Cover both crossing directions, jitter, U-turns, incomplete passages, occlusion and recovery, duplicate suppression, and valid repeat passages. Cover gesture false positives, resets, debounce, and cooldown.
3. Verify API idempotency with replayed and conflicting UUIDs, concurrent writes, and response loss after a successful commit. Verify upload interruption, recovery, and restart consistency.
4. Run security regressions for unauthorized access, invalid upload content and size, request validation, and applicable CSRF, XSS, and rate-limit protections. Check recording never starts without explicit consent.
5. Run the relevant suite and target-device benchmarks. Compare measurements against explicit acceptance thresholds and record the outcome.

## Edge cases

- Test denied or revoked permissions, missing tracks, recorder errors, and backgrounding. Check the three-second countdown and 20-second duration against separate start and stop observations.
- Reproduce intermittent connectivity and storage pressure with controlled failures. Assert that data, state, and UI recover without duplicate counts or recordings.

## Validation checklist

- [ ] Fixtures reproduce outcomes without live inputs. Tests cover success, failures, retries, and cleanup.
- [ ] Real tablet measurements and automated test results are reported with execution evidence and known gaps.

## Anti-patterns

- Fixed sleeps for state transitions or mock-only tests for SQLite concurrency, camera permissions, or device performance.
- Reporting a planned, skipped, or failed-to-run test as passing.
