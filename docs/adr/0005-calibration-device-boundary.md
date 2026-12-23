# ADR 0005 — Tablet preview and remote calibration

**Status.** Accepted for P2-05.

The existing contract calls for a preview of the tablet frame. It defines no approved transfer or retrieval of imagery for a staff computer. Use the enrolled tablet's existing shared camera engine for live calibration. An administrator or operator signs in separately in the tablet browser to see or edit the live overlay. The kiosk's device session alone may retrieve its own configuration.

Staff on another computer use a labeled layout diagram and publish normalized geometry for the tablet to verify. The diagram uses a reference viewport. Tablet preview transforms use the delivered frame dimensions, orientation, mirror setting, and the letterboxed image boundary. Repositioning the camera still requires physical verification. A future remote image workflow would need approval of source identity, authorization, privacy, and lifecycle before implementation.

Published revisions are immutable. Named presets have independent per-device revisions. Loading a preset creates a draft. Publishing the draft requires the active camera ETag and emits a configuration revision atomically with its audit and event. The kiosk refreshes through its existing session lifecycle and swaps to the new revision on a fresh frame when the camera is live. Neither publishing nor orientation changes reopen the track.
