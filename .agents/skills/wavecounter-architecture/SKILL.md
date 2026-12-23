---
name: wavecounter-architecture
description: Design WaveCounter module boundaries, dependencies, integration contracts, and architecture decisions for the browser and Raspberry Pi.
---

# WaveCounter architecture

## Purpose

Keep browser-based people counting and video resume recording maintainable as a modular monolith on a 2 GB Raspberry Pi 5.

## Activation conditions

Use for project structure, cross-module changes, deployment topology, contracts, or new dependencies.

## Mandatory engineering rules

- Keep one FastAPI application served by Uvicorn, with SQLite in WAL mode. Deploy on Debian 13 ARM64 behind Nginx with HTTPS and manage the service with systemd.
- Keep inference and `MediaRecorder` in the Android tablet browser. Use modular HTML, CSS, and JavaScript. One camera owner shares the stream with vision and recording consumers.
- Separate counting, gesture, recording, authentication, and analytics responsibilities. Keep HTTP routes thin and domain logic independent of FastAPI, browser APIs, and storage details.
- Apply SOLID at boundaries, KISS and YAGNI to component count, and DRY to shared invariants. Add abstractions only for concrete reuse or isolation needs.
- Use versioned REST for durable operations. Use WebSocket only when a measured real-time requirement warrants the connection and reconnection cost.
- Review dependency purpose, license, maintenance, and pinned versions. Verify Python 3.13 and ARM64 compatibility for server dependencies and target-browser compatibility for client dependencies.

## Implementation workflow

1. Map component ownership, dependencies, data flow, and failure boundaries. Keep dependencies directed toward domain contracts.
2. Define request and event contracts, persistence ownership, and retry behavior before changing interfaces.
3. Estimate tablet and server resource costs. Measure the affected path with inference, recording, and uploads active where relevant.
4. Record consequential decisions in an ADR with context, options, evidence, trade-offs, and revisit criteria. Leave unmeasured choices open.

## Edge cases

- Define degraded behavior for camera loss, offline delivery, restart, and disk pressure. Keep counting available when recording alone fails.
- Bound queues and concurrent work when several features share CPU, memory, storage, or the camera.

## Validation checklist

- [ ] Module ownership and dependency direction are clear. Existing contracts remain compatible or have a migration plan.
- [ ] Decisions, dependency compatibility, and measured resource limits are documented.

## Anti-patterns

- Microservices, brokers, server-side inference, or framework layers without a demonstrated need.
- Circular imports, multiple camera owners, or shared mutable state without an owner.
