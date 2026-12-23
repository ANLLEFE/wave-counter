---
name: wavecounter-backend
description: Build WaveCounter FastAPI contracts, SQLite persistence, device event ingestion, analytics, and durable recording storage.
---

# WaveCounter backend

## Purpose

Persist counting events and recordings reliably on the Raspberry Pi and expose stable APIs for the tablet and analytics consumers.

## Activation conditions

Use for FastAPI routes, schemas, authentication integration, database migrations, event ingestion, analytics, or recording persistence.

## Mandatory engineering rules

- Organize FastAPI routers, Pydantic request and response models, domain services, and repositories by feature. Use Python 3.13 type hints, versioned REST paths, and explicit OpenAPI response and error contracts.
- Authenticate devices and derive device identity from authenticated context. Authorize reads and mutations by scope. Return stable errors through centralized handlers and log structured outcomes with request IDs.
- Use SQLite WAL mode, versioned migrations, database constraints, and short transactions with bounded busy handling. Keep upload and network I/O outside write transactions.
- Require a UUID per count and enforce uniqueness in SQLite. Within a transaction, return the original result for a matching replay from its owning device. Report a conflict for a changed payload without exposing another device's data.
- Store event and receipt times in UTC. Define analytics direction, device filters, and time buckets explicitly. Use indexed queries and half-open time ranges so boundary events appear once.
- Stream uploads to an access-restricted staging file on the destination filesystem. Enforce byte limits, validate media, and use atomic rename to a server-generated final path. Expose only finalized, committed recordings.

## Implementation workflow

1. Define the API schema, auth scope, errors, and retry contract. Keep OpenAPI synchronized with implementation.
2. Add versioned schema changes and verify migration of existing data. Test concurrent writes and retry outcomes against constraints.
3. Reserve an upload identity in SQLite, stage and validate bytes, then atomically publish the file before marking metadata ready. Define durability and recovery for each crash point and preserve the original success response on replay.
4. Aggregate accepted events only. Check query plans and retention impact against representative data volumes.

## Edge cases

- Handle duplicate and conflicting UUIDs, response loss after commit, out-of-order events, clock skew, and local-day reporting across time-zone changes.
- Reconcile abandoned staging files and published files with pending metadata after restart. Cover disk-full errors and concurrent retries without exposing incomplete recordings.

## Validation checklist

- [ ] Verify OpenAPI, auth scope, migration, concurrent idempotency, UTC boundaries, and aggregate totals.
- [ ] Verify upload interruption, crash recovery, replay, and redacted structured logs.

## Anti-patterns

- Check-then-insert deduplication or updating analytics twice on replay.
- Holding database write locks while streaming uploads or assuming a file rename and database commit share a transaction.
