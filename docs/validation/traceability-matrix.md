# Traceability matrix and foundation audit

## Requirement coverage

All **32 canonical requirements** in [REQUIREMENTS.md](../../REQUIREMENTS.md) are mapped below to the approved logical components, contract sources, [implementation tasks](../../TASKS.md#phase-2--implementation) and [acceptance criteria](acceptance-criteria.md). The 28 Phase 1.5 QA aliases and 58 planned test/workload IDs remain traceable. N01–N08 add coverage for Phase 1.6 scope. WC-032 and N08 remain deferred.

| Requirement | Baseline obligation | Logical component | Contract or source | Implementation task ID | Planned tests and criteria |
| --- | --- | --- | --- | --- | --- |
| WC-001 / QA-01 | Modular monolith, native client, shared stream and constrained deployment | Browser, API, persistence, ingress | [AGENTS](../../AGENTS.md), [architecture skill](../../.agents/skills/wavecounter-architecture/SKILL.md) | P2-01, P2-13 | F01, F07 · [acceptance](acceptance-criteria.md) |
| WC-002 / QA-02 | Configure/validate geometry, orientations and overlays | Calibration editor, transforms | [Calibration](../contracts/calibration.md) | P2-05 | V11, N01 · [acceptance](acceptance-criteria.md) |
| WC-003 / QA-03 | Revisioned calibration and optimistic updates | Config API, browser apply | [Calibration](../contracts/calibration.md), [sync](../contracts/synchronization.md) | P2-05, P2-08 | V11, F04, F06 · [acceptance](acceptance-criteria.md) |
| WC-004 / QA-04 | Accurately count entries and exits | Detector, tracker, crossing rules | [Events](../contracts/events.md), [vision skill](../../.agents/skills/wavecounter-vision/SKILL.md) | P2-06, P2-07 | V01–V10, V12, P01 · [acceptance](acceptance-criteria.md) |
| WC-005 / QA-05 | Robust crossing edge cases and cadence | Tracking, inference scheduling | [Calibration](../contracts/calibration.md), [vision skill](../../.agents/skills/wavecounter-vision/SKILL.md) | P2-06, P2-07 | V02–V08, V12 · [acceptance](acceptance-criteria.md) |
| WC-006 / QA-06 | Anonymous, session-scoped counting | Track store, event serializer | [Events](../contracts/events.md), [database](../contracts/database.md) | P2-07, P2-08 | V07, S12 · [acceptance](acceptance-criteria.md) |
| WC-007 / QA-07 | Recognize intentional waves and show consent | Gesture engine, consent UI | [Recording](../contracts/recording.md), [gesture skill](../../.agents/skills/wavecounter-gesture/SKILL.md) | P2-06, P2-09 | G01, G02, G04, P01 · [acceptance](acceptance-criteria.md) |
| WC-008 / QA-08 | Zone, cooldown, debounce and false activation control | Gesture temporal state | [Calibration](../contracts/calibration.md), [gesture skill](../../.agents/skills/wavecounter-gesture/SKILL.md) | P2-09 | G03–G06, G08, G09 · [acceptance](acceptance-criteria.md) |
| WC-009 / QA-09 | Explicit consent and Save | Consent UI, recorder, consent validator | [Recording](../contracts/recording.md), [API](../contracts/api.md#recordings) | P2-09, P2-10, P2-11 | G07, G08, M09, S09 · [acceptance](acceptance-criteria.md) |
| WC-010 / QA-10 | Shared camera and continuous counting | Camera owner, vision, recorder | [Recording](../contracts/recording.md), [media skill](../../.agents/skills/wavecounter-media/SKILL.md) | P2-04, P2-10 | M02, M10, V13 · [acceptance](acceptance-criteria.md) |
| WC-011 / QA-11 | Countdown, media duration, MIME, sync and resolution | Capture and media validation | [Recording](../contracts/recording.md), [API](../contracts/api.md#recordings) | P2-10 | M03–M05, P01 · [acceptance](acceptance-criteria.md) |
| WC-012 / QA-12 | Permissions, failures and cleanup | Camera owner, mic lifecycle, UI errors | [Recording](../contracts/recording.md), [errors](../contracts/errors.md) | P2-03, P2-04, P2-10 | M01, M03, G09, N02 · [acceptance](acceptance-criteria.md) |
| WC-013 / QA-13 | Preview, retake, cancel and volatile drafts | Browser recording flow | [Recording](../contracts/recording.md), [sync](../contracts/synchronization.md) | P2-10, P2-11 | M06, M07 · [acceptance](acceptance-criteria.md) |
| WC-014 / QA-14 | Bounded, idempotent and recoverable uploads | Upload API, staging, reconciler | [API](../contracts/api.md#recordings), [database](../contracts/database.md) | P2-11 | M07, M08, M11 · [acceptance](acceptance-criteria.md) |
| WC-015 / QA-15 | Private list/playback/delete and retention | Media readers, authorization, cleanup | [API](../contracts/api.md#recordings), [database](../contracts/database.md) | P2-11 | S03, S11, F04, M11 · [acceptance](acceptance-criteria.md) |
| WC-016 / QA-16 | Durable IndexedDB retry, partial batches and explicit exhaustion | Queue, sync owner, status UI | [Sync](../contracts/synchronization.md), [errors](../contracts/errors.md) | P2-08 | F06, M07, S10 · [acceptance](acceptance-criteria.md) |
| WC-017 / QA-17 | Count event replay and deduplication | Ingestion API, constraints | [Events](../contracts/events.md), [database](../contracts/database.md) | P2-08 | S10, F03, F06 · [acceptance](acceptance-criteria.md) |
| WC-018 / QA-18 | UTC event identity, presence and recovery | Heartbeat, domain events, health | [Events](../contracts/events.md), [API](../contracts/api.md) | P2-04, P2-08 | F04, F05, S02, N02 · [acceptance](acceptance-criteria.md) |
| WC-019 / QA-19 | Raw-source analytics and versioned OpenAPI | Analytics query, API schema | [API](../contracts/api.md), [database](../contracts/database.md) | P2-12 | F03, F04, P02, N03 · [acceptance](acceptance-criteria.md) |
| WC-020 / QA-20 | User and device access controls and HTTPS | Sessions, device provisioning, ingress | [API](../contracts/api.md), [security skill](../../.agents/skills/wavecounter-security/SKILL.md) | P2-03, P2-13 | S01–S03, S13 · [acceptance](acceptance-criteria.md) |
| WC-021 / QA-21 | Defensive input and request bounds | API validation, persistence, UI, Nginx | [API](../contracts/api.md), [errors](../contracts/errors.md) | P2-02, P2-03, P2-11, P2-12 | S04–S08 · [acceptance](acceptance-criteria.md) |
| WC-022 / QA-22 | Privacy, redaction and retention policy | Consent history, logs and settings | [Database](../contracts/database.md), [errors](../contracts/errors.md) | P2-03, P2-09, P2-11, P2-13 | S09, S11, S12, F04 · [acceptance](acceptance-criteria.md) |
| WC-023 / QA-23 | WAL, migrations, atomic storage and consistent restore | SQLite, private storage, backup and recovery | [Database](../contracts/database.md), [Pi skill](../../.agents/skills/wavecounter-raspberry/SKILL.md) | P2-02, P2-13 | F03, F07, M08, M11, N07 · [acceptance](acceptance-criteria.md) |
| WC-024 / QA-24 | Constrained Pi/tablet performance | Runtime, models, network, storage | [Budget](performance-budget.md), [architecture skill](../../.agents/skills/wavecounter-architecture/SKILL.md) | P2-06, P2-14 | P01–P03 · [acceptance](acceptance-criteria.md) |
| WC-025 / QA-25 | 24 h stability and integrity | End-to-end deployment | [Budget](performance-budget.md), [testing skill](../../.agents/skills/wavecounter-testing/SKILL.md) | P2-14 | P04 · [acceptance](acceptance-criteria.md) |
| WC-026 / QA-26 | Reproducible development, CI and privacy exclusions | Tooling and quality policy | [Toolchain ADR](../adr/0001-locked-development-toolchains.md), [TASKS](../../TASKS.md) | P2-01, P2-14 | F01, F02, F08 · [acceptance](acceptance-criteria.md) |
| WC-027 / QA-27 | Health, versioned admin settings and safe errors | Settings, health and centralized errors | [API](../contracts/api.md), [errors](../contracts/errors.md) | P2-01, P2-02, P2-12 | F04, F05, S08, S12 · [acceptance](acceptance-criteria.md) |
| WC-028 / QA-28 | Startup, crash, offline and context recovery | Deployment, browser, client/server recovery | [Pi skill](../../.agents/skills/wavecounter-raspberry/SKILL.md), [sync](../contracts/synchronization.md) | P2-04, P2-08, P2-13 | F01, F07, F08, G09, M11, P04 · [acceptance](acceptance-criteria.md) |
| WC-029 / QA-29 | Turkish and English locale and consent variants | Browser UI, notice catalog | [MVP extensions](../contracts/mvp-extensions.md) | P2-01, P2-04, P2-09, P2-12 | N04, S09 · [acceptance](acceptance-criteria.md) |
| WC-030 / QA-30 | Local, versioned model hosting | Browser loader, Nginx assets | [MVP extensions](../contracts/mvp-extensions.md) | P2-06, P2-13 | N05, G09 · [acceptance](acceptance-criteria.md) |
| WC-031 / QA-31 | Configurable and measured operating cadence | Browser scheduler, media, polling and presence | [Architecture](../../ARCHITECTURE.md#configurable-optimization-baseline) | P2-04, P2-06, P2-08, P2-10, P2-12 | N06, P01, P02 · [acceptance](acceptance-criteria.md) |
| WC-032 / QA-32 | Optional PWA and managed kiosk | Browser delivery | [Deferred scope](../../REQUIREMENTS.md#deferred-scope) | Deferred, no MVP task | N08 · [acceptance](acceptance-criteria.md) |

## Foundation methods

| ID | Method and success criterion |
| --- | --- |
| F01 | Inspect routing, scope, modular boundaries and file layout. Skills are named and linked correctly, and approved toolchain/contract docs agree with the supplied baseline. Actual deployed boundaries require F07. |
| F02 | Run the locked [quality script](../../scripts/check.ps1), coverage plugin smoke, and local hook suite. Pass only actual command results and record platform and versions. |
| F03 | Execute proposed DDL in an isolated in-memory DB. Verify FKs, count identity and recording lifecycle checks. For product, apply real migrations with representative fixtures and verify WAL, concurrent writes, analytics, integrity and restore. |
| F04 | Compare the versioned route contracts, wire schemas, event references and safe error envelopes. With product code, assert OpenAPI against requests, statuses, authorization, filtering, range behavior and redacted correlation IDs. |
| F05 | Drive heartbeat timeouts, session invalidation, domain transitions and policy changes with a controlled clock. Verify stale revision error, once-only events, authorized health details and availability outcomes. |
| F06 | Inject partial and malformed batch receipts, retries after commit and not-yet-committed requests, reload, blocked items, wall-clock jump, capacity exhaustion and incompatible configurations. Compare local queue and server state by immutable UUID after recovery. Confirm `413` splitting and retry intervals with a deterministic clock. |
| F07 | Check Pi installation and least privilege, TLS from actual tablet, startup/reboot, crash recovery, storage pressure and matched backup restore. Capture real ARM64 runtime imports, service states and elapsed recovery. |
| F08 | Validate CI workflow structure and pinned actions, ignored data types, runtime-only dependency sync and wheel availability. Run hosted CI separately once the branch is pushed by the project. |

## Phase 1.6 test extensions

| ID | Method and success criterion |
| --- | --- |
| N01 | Create two named profiles for one device and one on a second device. Edit a preset, try stale revision and cross-device writes, publish and change presets. Verify the earlier active snapshot and queued events still reference the original revision. |
| N02 | On the tablet, cycle camera loss, visibility, sleep/wake, denied wake lock and device session expiry. Confirm one reported interval per gap, no counting fabricated during a gap, stale state cleared, and a fresh frame/configuration boundary for recovery. Force offline replay and verify exact UUID reconciliation. |
| N03 | Use known entry/exit fixtures and opposing audited adjustments. Replay IDs and reverse a correction. Compare raw/adjustment/corrected totals and bounded localized dashboard/CSV output for each actor scope and UTC boundary. |
| N04 | Run all user-facing states in Turkish and English. Verify dictionary completeness, fallback, stable machine codes, and that displayed/accepted consent versions are retained across locale changes. |
| N05 | Load only versioned local assets. Simulate missing, corrupted and rollback versions. Verify failure is visible, fallback is explicit and no public CDN request is made. Keep artifact and license evidence. |
| N06 | Observe requested and delivered camera/media parameters, adaptation, in-flight job count, hand suspension, 3 s dashboard polling, and 30 s heartbeat under fake time and real workload. One in-flight job maximum and no hidden-page polling backlog. Use the separately approved hardware performance gates. |
| N07 | Schedule backup, inject high-water/critical disk thresholds, restore a matching DB/media fixture, and reconcile deletions and retired UUIDs before service resumes. Verify automatic backup logs and preservation of count-write headroom. |
| N08 | If optional work is approved, test install/update/cache eviction and kiosk entry/exit on the target managed tablet. Verify consent and authentication behavior stays identical to the website path. Deferred from MVP. |

See the [Phase 1.6 foundation readiness report](foundation-readiness.md) for current audit results, owner decisions and remaining release evidence.

## P2-01 implementation evidence

| Requirement slice | Verified scope and evidence |
| --- | --- |
| WC-001 / QA-01 | Local FastAPI factory and native same-origin shell started under Uvicorn. Integration tests cover independent factories and static route boundaries. Playwright rendered the actual app at 390, 768 and 1440 px. |
| WC-026 / QA-26 | Locked Windows quality script passed with nine Pytest, one Vitest and seven Playwright cases. Bandit, dependency audits and actionlint passed. Hosted CI remains unrun. |
| WC-027 / QA-27 | Minimal `GET /api/v1/health/live`, validated environment parameters, safe HTTP errors, server-issued UUIDv4, and redacted structured logging verified. Administrative settings and readiness remain assigned to later tasks. |
| WC-029 / QA-29 | The shell switches English/Turkish text and document language and restores the preference after reload. Notice and additional workflow localization remain assigned to later tasks. |

These results cover the P2-01 slice of each criterion. Hardware, hosted and product acceptance evidence remains tracked separately.

## P2-02 implementation evidence

| Requirement slice | Verified scope and evidence |
| --- | --- |
| WC-021 / QA-21 | Typed file and timeout configuration, database placement outside the web root and isolated files for tests. Lock contention returns the safe, retryable `DATABASE_BUSY` envelope. |
| WC-023 / QA-23 | F03 migration slice verified on temporary persistent SQLite databases. The initial migration matches the approved 14 tables and 22 explicit indexes. Tests cover WAL, foreign keys, `FULL` synchronization, ordered `user_version`, concurrent startup, rollback, repeat execution, schema drift and restart persistence. Backup restore and storage pressure on the Pi remain assigned to later tasks. |
| WC-027 / QA-27 | Internal settings bootstrap disables live recording and anonymous count pruning. Startup and HTTP errors keep raw database details out of client responses. Existing live health and shell tests still pass. |

The complete Windows quality script passed with 30 Pytest, one Vitest and seven Playwright cases. Bandit and the dependency audits reported no findings. No hosted CI or Pi runtime validation was performed.

### Local runtime verification before P2-03

- WC-026 / QA-26. On Windows, `scripts/dev.ps1` converged two concurrent starts on one listener, rejected a foreign listener without stopping it, surfaced invalid startup configuration, and gracefully stopped and restarted the application.
- WC-023 and WC-027 / QA-23 and QA-27. The managed listener on port 8000 returned HTTP 200 for the shell and liveness. The local SQLite file was in WAL mode at migration version 2 and passed read-only consistency checks.
- WC-029 / QA-29. Chromium loaded the managed instance independently of the suite's isolated server on port 8765. English/Turkish preferences, reload and offline recovery worked at 390, 768 and 1440 px with no console errors. The full quality script also passed.

## P2-03 implementation evidence

| Requirement and case | Verified scope |
| --- | --- |
| WC-020 / QA-20, S01 | Staff roles, account disablement, logout and absolute expiry verified. Operators and viewers receive HTTP 403 for tablet administration. Anonymous, expired and wrong-principal sessions receive 401. Chromium accepted separate host-only Secure, HttpOnly, SameSite Strict cookies on loopback. |
| WC-020 / QA-20, S02 | Conditional enrollment issuance, code expiry, one winning redemption under simultaneous requests, cross-device code rejection, reload, rotation and revocation verified. Revoking or rotating an online device emits its offline transition. Live Chromium verified two tablet enrollments, revocation and tablet session expiry. |
| WC-021 / QA-21, S07 and S08 | Missing, foreign or wrong-session CSRF evidence failed without a device registration. The inert tablet label rendered as text. Oversize input returned HTTP 413. Login and redemption enforced the per-source allowance with HTTP 429 and `Retry-After: 60`; a separate source could still submit a request. |
| WC-022 / QA-22 | Credential digests and redacted transactional audit records were checked on synthetic SQLite databases. The existing schema remained at version 2 and passed a foreign-key check. |
| WC-029 / QA-29 | English staff access and Turkish kiosk access worked across 390, 768 and 1440 px. Direct Chromium verification on the managed port 8000 observed zero unexpected browser errors. |

The full Windows `scripts/check.ps1` run passed with 33 Pytest, one Vitest and eight Playwright cases, plus Bandit and both dependency audits. The direct Chromium walkthrough used an isolated database and short synthetic session lifetimes. It verified administrator login, logout and expiry, tablet enrollment, reload, expiry and revocation, and viewer and kiosk permission isolation. Production HTTPS ingress, physical Android Chrome and hardware measurements remain release gates.

## P2-04 implementation evidence

| Requirement and case | Verified scope |
| --- | --- |
| WC-010 / QA-10, M02 | Deterministic fixtures verified overlapping starts use one acquisition, a second origin lock holder cannot acquire, late camera grants are stopped before reopening, and independent frame consumers receive fresh frames. The Chromium kiosk held one video track with audio disabled. Counting and recorder coexistence remain assigned to later tasks. |
| WC-012 / QA-12, M01 and N02 | Fixtures verified blocked permission, relaxed acquisition constraints, missing camera, frame-stall recovery and retry exhaustion, wake-lock release, and resource cleanup. Chromium verified denial and retry, stop/start, hidden-tab suspension and restoration, simulated track loss, and track release after actual server expiry and revocation. |
| WC-018 / QA-18 | Camera recovery emits one in-memory interval per gap. Durable synchronization and operator history remain open. |
| WC-029 and WC-031 | Verified English/Turkish preview behavior and inspected 390, 768 and 1440 px layouts. Chromium's fake source displayed 1280 × 720 at 20 measured FPS with a 30 FPS target. Hardware FPS and front-lens selection remain unmeasured. |

The full Windows `scripts/check.ps1` passed with 34 Pytest, 9 Vitest and 10 Playwright cases, including the P2-01 through P2-03 regressions. Both camera browser cases also passed against the managed application on port 8000 with an isolated SQLite database. The runs used simulated media and device events. Physical Android testing and trusted HTTPS deployment remain open.

## P2-05 implementation evidence

| Requirement | Verified scope |
| --- | --- |
| WC-002 / QA-02 | Python fixtures cover concave ROI, independent gesture polygon, self-intersection, degeneracy, boundary following, intersecting chords, and inadequate separation. Vitest covers rotation, mirror inversion, resolution invariance, letterbox rejection, and endpoint snapping. Chromium drove a touch handle on the staff diagram and a mouse handle over the tablet preview at the device's actual fake-frame dimensions. |
| WC-003 / QA-03 | Concurrent first publication yielded one HTTP 201 and one HTTP 412. Named profiles have separate revisions and changes preserve published configurations. The owning tablet retrieved the active revision conditionally. The tablet applied a new revision during its existing preview without a second camera request. |
| WC-020, WC-021, WC-022 | API checks covered administrator and operator permissions, viewer and unauthorized-device rejection, CSRF, conditional writes, and redacted publication audit and domain events. The separate staff browser never acquired a camera. |
| WC-029 | Chromium verified English/Turkish interaction and layout without horizontal overflow at 390, 768 and 1440 px. |

The Windows quality script passed with 52 Pytest, 12 Vitest and 11 Playwright tests. The calibration browser scenario also passed directly on the managed port-8000 instance using isolated SQLite and Chromium fake media. Physical tablet alignment, sample walks, and production tolerances remain unmeasured. [Tablet and staff workflow](../adr/0005-calibration-device-boundary.md)
