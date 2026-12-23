---
name: wavecounter-gesture
description: Recognize intentional hand waves from browser hand landmarks and open WaveCounter's recording consent flow.
---

# WaveCounter gesture

## Purpose

Open the recording workflow once per intentional wave while keeping recording gated by explicit consent.

## Activation conditions

Use for hand landmark inference, wave recognition, gesture zones, cooldown, or the recording entry point.

## Mandatory engineering rules

- Run hand landmark detection in the browser against the shared camera stream. Gate candidates by a configurable zone mapped to source-frame coordinates.
- Recognize a temporal sequence using reliable landmarks for one consistent hand. Use monotonic time, minimum movement and direction reversals, and a bounded observation window. Normalize movement for hand size where stable.
- Use explicit `idle`, `candidate`, `triggered`, and `cooldown` states. Debounce noisy transitions and require a fresh candidate after cooldown and flow dismissal.
- A trigger opens the consent screen. Microphone acquisition and recording require an explicit user action in the recording workflow.
- Suppress new triggers throughout an active recording flow. Keep gesture inference within the shared browser performance budget.

## Implementation workflow

1. Calibrate the zone against the source frame and preview transformation. Record timing, confidence, and motion thresholds as configuration.
2. Move from `idle` to `candidate` on a reliable in-zone hand. Accumulate alternating motion while hand continuity holds. Reset on timeout, prolonged landmark loss, or zone exit.
3. Emit one action on entry to `triggered`. Enter `cooldown` and re-arm when the flow is closed, cooldown has elapsed, and the qualifying motion has ended.
4. Tune with deliberate waves and ordinary activity on the target tablet. Measure false triggers, missed waves, and time to trigger.

## Edge cases

- Test passersby, a static raised hand, one-off reaches, multiple hands, brief landmark loss, and continuous waving.
- Reset candidates on stream interruption or geometry changes. Handle irregular frame intervals and tab suspension using elapsed time.

## Validation checklist

- [ ] A qualifying wave opens one consent screen. Rejected candidates and cooldown repeats cause no action.
- [ ] Gesture detection alone never requests microphone access or starts recording.

## Anti-patterns

- Single-frame triggers, frame-count timers, or combining observations from different hands.
- Linking the gesture callback directly to `MediaRecorder.start()`.
