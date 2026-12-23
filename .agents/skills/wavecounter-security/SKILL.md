---
name: wavecounter-security
description: Apply WaveCounter safeguards for HTTPS, access control, uploads, recording consent, privacy, retention, and audit data.
---

# WaveCounter security

## Purpose

Protect tablet sessions, APIs, recordings, and operational data with secure defaults and least privilege.

## Activation conditions

Use for trust boundaries, access control, request or upload handling, privacy-sensitive data, and production hardening.

## Mandatory engineering rules

- Use trusted HTTPS and verify a secure browser context on the tablet. Limit backend exposure to the intended proxy path and run services with scoped filesystem and network access.
- Authenticate devices and users as applicable. Authorize every protected operation and resource server-side. Define credential provisioning, rotation, expiry, and revocation.
- Validate schemas and identifiers at the boundary. Apply bounded request sizes and rate limits to auth, uploads, and ingestion. Scope cross-origin access to configured origins.
- For cookie-authenticated mutations, enforce CSRF protection and use secure cookie attributes appropriate to the flow. Prevent XSS with contextual escaping, safe DOM APIs, and an appropriate Content Security Policy.
- Isolate uploads outside the public web root. Reject unsupported or malformed media using size, type, and container checks. Generate storage names server-side and keep resolved paths within the storage root. Serve recordings through authorized reads.
- Require explicit recording consent before capture and an explicit Save before upload. Minimize stored personal data and use configurable retention and deletion for recordings and related copies.
- Audit sensitive actions with timestamps, actor identifiers, outcomes, and request IDs. Exclude secrets, media, personal content, and raw request bodies from logs. Never commit credentials, recordings, or databases.
- Design with KVKK in mind. Document data purposes, access, retention, deletion, and notices for review by the responsible parties. Avoid claiming automatic legal compliance.

## Implementation workflow

1. Map actors, trust boundaries, data flows, and storage points. Define allowed actions and failure behavior for each boundary.
2. Apply controls where the data enters or crosses a boundary. Keep secrets outside the repository and scope service credentials to required access.
3. Verify authorization, upload rejection, retention, and audit redaction with negative tests and representative deployment settings.

## Edge cases

- Cover revoked devices reconnecting, expired sessions during save, oversized or mislabeled uploads, untrusted paths, and partial uploads.
- Coordinate deletion with active requests, staged files, and backups. Apply documented rules when restoring retained data.

## Validation checklist

- [ ] Verify tablet certificate trust, HTTPS, access isolation, and applicable CSRF, XSS, upload, and rate-limit controls.
- [ ] Verify consent, retention, deletion, repository exclusions, and logs with sensitive fields omitted.

## Anti-patterns

- Public recording directories, client-only access checks, or broadly shared device credentials.
- Logging upload bodies or inferring consent from a wave or browser permission.
