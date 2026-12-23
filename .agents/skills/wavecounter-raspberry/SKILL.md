---
name: wavecounter-raspberry
description: Deploy and operate WaveCounter on Raspberry Pi 5 ARM64 with Debian 13, Nginx, systemd, and a 2 GB RAM budget.
---

# WaveCounter Raspberry Pi

## Purpose

Keep the application available and recoverable on the target Raspberry Pi 5 under sustained load.

## Activation conditions

Use for installation, service configuration, resource sizing, monitoring, upgrades, backup, or recovery.

## Mandatory engineering rules

- Use an isolated Python 3.13 virtual environment and reproducible dependency versions. Verify native packages and imports on Debian 13 ARM64 before deployment.
- Run Uvicorn through systemd under a dedicated unprivileged account. Configure startup at boot, bounded crash recovery, logs, and writable data paths. Size worker count and concurrency from measurements within 2 GB RAM.
- Terminate trusted HTTPS at Nginx and proxy to a local application listener. Align upload limits and timeouts with FastAPI and budget proxy buffering and temporary storage. Configure WebSocket upgrades only when used.
- Monitor CPU, RAM, temperature, disk bytes and inodes, and service restarts under representative load. Keep inference and video encoding in the browser. Avoid routine server-side transcoding.
- Set storage quotas and reserve headroom for SQLite WAL, staging files, logs, and backups. Bound log growth and reject new uploads before they threaten database writes.
- Back up SQLite using a consistent backup method and capture referenced finalized recordings with a consistency boundary. Test restoring both together with the required permissions.

## Implementation workflow

1. Verify the target OS, architecture, Python runtime, dependency builds, and service directory ownership.
2. Configure and validate Nginx and systemd. Verify HTTPS from the tablet and confirm service health after deployment and reboot.
3. Measure simultaneous counting and uploads at expected load. Set resource thresholds, quotas, alerts, and restart settings from the results.
4. Exercise restart, rollback, and restore with representative data before an operational release.

## Edge cases

- Handle abrupt power loss, thermal throttling, disk exhaustion, and stale upload staging files. Preserve counting data when rejecting uploads under storage pressure.
- Check certificate renewal, trusted proxy settings, migration failures, and bounded restart behavior.

## Validation checklist

- [ ] Verify boot startup, crash recovery, tablet HTTPS, and compatible Python dependencies on the Pi.
- [ ] Verify load headroom, storage exhaustion behavior, backup consistency, and a successful restore.

## Anti-patterns

- Root services, unbounded workers, or default proxy settings carried into production without measurement.
- Copying a live WAL database file alone as a backup or storing backups on the only failure-prone volume.
