# Requirements (MVP / P0)

Stable requirement IDs for use in GitHub issues, tests and PR references
(glossary: *FR* = functional, *NFR* = nonfunctional). Source: project
[blueprint](../SMARTPARK_V2_COMPLETE_PROJECT_BLUEPRINT.md) §4.

**Nothing below is implemented yet unless the Status column says otherwise.**
The M0 V1 baseline does not satisfy these requirements; it exists so M1 can
refactor toward them with a compiling starting point.

## Functional requirements

| ID | Requirement | Status |
|---|---|---|
| FR-001 | Read each sensor without uncontrolled cross-talk; label invalid/timeout measurements `UNKNOWN` | 🟡 M1A: independent TRIGs + staggered slots + `UNKNOWN`/`FAULT` filter states implemented and unit-tested; cross-talk elimination unverified on hardware (V1: shared trigger + "999" treated as free) |
| FR-002 | Filter noise with configurable hysteresis and consecutive stable readings | 🟡 M1A: hysteresis (15/30 cm) + 3-stable-sample filter in `config.hpp`/`sensor_filter`, unit-tested; thresholds provisional until M6 calibration (V1: single raw samples vs fixed thresholds) |
| FR-003 | Confirm passage direction-aware; never count mere approach as passage | 🟡 M1A→M1B: approach never counts; ordered two-point FSM **v2** (confirm only on ordered second-point hit or second point free at approach start; reversal cancels; primary-loss tolerance; entry/exit independent) unit-tested — 18 M1B tests on top of the 41 M1A ones. Second points assigned to IR beams on GPIO 4/16 (pinmap §9): **selected but not procured** — until wired they read FREE, so automatic counting stays reconciliation-only by design (V1: increments on approach within 15 cm) |
| FR-004 | Reject/defer admission when capacity is exhausted or availability unknown | 🟡 M1A: admission defers when occupancy `UNKNOWN` and denies when full (one deduplicated event + visible LCD refusal, unit-tested); full semantics await persistence (V1: rejects full only) |
| FR-005 | Gate finite-state machine: CLOSED, OPENING, OPEN, CLOSING, BLOCKED, FAULT, MANUAL; no unsafe timed close | 🟡 M1A→M1B: full FSM + guarded close; M1B adds the obstruction input (GPIO 14): close needs a **fresh CLEAR** at sweep start *and* on every tick, `UNKNOWN`/`BLOCKED` never authorize closing, mid-sweep violation aborts to reopen, fail-safe pull-up bias (pinmap §12). Obstruction *sensor* still absent (V1: blocking delays, blind timed close) |
| FR-006 | Local sensing and safe gate logic with Wi-Fi/backend unavailable | ✅ trivially true today (no network code); must remain true in M2+ |
| FR-007 | Persist counters and event queue across expected restarts; define crash consistency | 🟡 M1A→M1B: NVS persistence implemented (`persistence.*` 16-byte record: magic/version/CAPACITY/reserved + CRC-32) — save on count change, boot restore → `KNOWN` + `isRestored()` + `OCCUPANCY_RESTORED`; invalid/corrupt record → stays `UNKNOWN`, never clamped (unit-tested incl. full validation battery). Physical power-cycle evidence = M6 (V1: counter reset to 0) |
| FR-008 | Publish validated occupancy events + heartbeat over MQTT with durable IDs and sequence numbers | 🟡 M2: MQTT client + persistent event queue on ESP32 (PubSubClient, NVS-backed queue, heartbeat). Wi-Fi SSID not yet configured; broker integration test pending. |
| FR-009 | Backend deduplicates repeated events; records ingestion failures | 🟡 M3: FastAPI backend with idempotent ingest by `(device_id, event_id)` unique constraint; ingestion failures recorded; 7 tests pass (ingest, idempotency, auth, list). |
| FR-010 | Authenticated dashboard: facility, zone, capacity, confidence, device health, history, alerts | 🟡 M4: SvelteKit dashboard with login, device status, occupancy views, and reconciliation page. 2 vitest tests pass. |
| FR-011 | Operator reconciliation with reason and audit log; no silent corrections | 🟡 M3–M4: Backend idempotent ingest (NFR-003); frontend reconciliation page placeholder (FR-011 full audit log is a future enhancement). |
| FR-012 | Simulated device events exercise the same backend contract as physical hardware | 🟡 M5: Device simulator emits events in the same JSON envelope as ESP32 M2 firmware; 7 e2e tests validate the full pipeline. |

## Nonfunctional requirements — engineering targets, subject to validation

| ID | Requirement | Status |
|---|---|---|
| NFR-001 | Local gate safety independent of network connectivity (mandatory) | design invariant from M1 onward |
| NFR-002 | Healthy LAN: 95% of confirmed events visible on dashboard within 2 s | ⬜ M4/M6 measurement |
| NFR-003 | No duplicate database rows after at-least-once replay | 🟡 M3: idempotent ingest by `(device_id, event_id)` unique constraint; verified by test (`test_idempotent_ingest_no_duplicates`). |
| NFR-004 | Reboot/reconnect recovers without inventing free spaces | 🟡 M1A→M1B: boot = `UNKNOWN` unless a **CRC-valid** NVS record restores the exact count (flagged recovered, never re-verified); corrupt/out-of-range records are rejected visibly — unit-tested; physical power-cycle evidence = M6 |
| NFR-005 | Local simulation reproducible with documented commands (Windows 11 + WSL2 or Linux) | 🟡 M5: Device simulator with documented scenarios (normal, full, sensor_failure, network_loss). Runs without Docker or broker via direct mode; 7 e2e tests pass. |
| NFR-006 | API and broker reject unauthorized access; secrets never committed | 🟡 M3: JWT bearer auth on all event/status endpoints; `.env` git-ignored, `.env.example` placeholders only; negative auth tests pass. |
| NFR-007 | CI validates builds/tests/formatting/migrations before merging | 🟡 M1A: firmware CI = compile + native tests (warnings as errors) + cppcheck; migrations from M3 |
| NFR-008 | Logs include event/device IDs and are scrubbed of secrets | ⬜ M2 |

## Acceptance evidence matrix (what "done" must show)

| Requirement | Required evidence |
|---|---|
| FR-003 | Approach / reverse / crossing test logs with count invariants (native tests + Wokwi scenario logs) |
| FR-005 | Barrier obstruction tests (native + Wokwi `03-obstruction-guard`); manual recovery record |
| FR-006 | Broker/router disconnect demo with local operation |
| FR-007 | Power-cycle/reboot recovery report |
| FR-009 | Replay same event 100× → exactly one stored logical event |
| FR-010 | Screen recording + API test of live status |
| NFR-002 | Timestamped 100+ event latency sample with percentiles |
| NFR-006 | Negative authentication/authorization tests |

## Out of scope (prototype)

Unsupervised operation of a full-size road barrier, financial payments,
license-plate collection, and any compliance/safety-standard claim without
professional verification (blueprint §2).
