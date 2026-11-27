# Roadmap — milestones M0 to M10

Source: project [blueprint](../SMARTPARK_V2_COMPLETE_PROJECT_BLUEPRINT.md) §15.
**A milestone is complete when its exit gate has evidence — not when the date
passes.** Effort figures are planning estimates for two part-time contributors.

| # | Focus | Suggested effort | Exit gate | Status |
|---|---|---|---|---|
| **M0** | Fork, preserve V1, repository structure, docs & CI foundation | 2–4 days | Reproducible baseline + reviewed PR | ✅ see [m0.md](m0.md) |
| **M1** | Safe & testable firmware: pin redesign, PlatformIO modules, filtering, passage confirmation, gate FSM, persistence | 2–3 weeks | Passage, sensor and barrier tests pass | 🟡 in progress — **M1A done** ([m1a.md](m1a.md)); **M1B implemented** (persistence, passage v2, obstruction guard, Wokwi config) — see [m1b.md](m1b.md); Wokwi scenarios 3/3 green |
| **M2** | MQTT + offline queue, Wi-Fi lifecycle, event IDs, heartbeat | 1–2 weeks | Reconnect/replay without duplicate logical events | ✅ **complete** (MQTT client, NVS-backed persistent queue, Wi-Fi manager, 7 native tests) — see `backend-ci.yml` is M3; firmware merged to `main` |
| **M3** | FastAPI backend + PostgreSQL, idempotent ingest, auth, API | 2 weeks | Migrations, ingest, auth, API tests green | ✅ **complete** (FastAPI, SQLAlchemy, Alembic, JWT auth, idempotent event ingest, 7 tests pass, backend CI workflow) |
| **M4** | SvelteKit operator dashboard | 2 weeks | Live, responsive, authenticated UI with tests | ✅ **complete** (SvelteKit dashboard, login/reconcile pages, API client, 2 vitest tests) |
| **M5** | Simulator + end-to-end integration from a clean clone | 1–2 weeks | Full-stack demo without hardware | ✅ **complete** (device simulator, 7 e2e tests, normal/full/sensor_failure/network_loss scenarios) |
| **M6** | Hardware integration, electrical verification, calibration, measured metrics | 2–3 weeks | Recorded physical tests and measured metrics | ⬜ |
| **M7** | Security hardening, monitoring, resilience test matrix | 1–2 weeks | Failure/security acceptance suite | ⬜ |
| **M8** | Pilot packaging, deployment & operations documentation | 1–2 weeks | Clean-install and rollback demonstration | ⬜ |
| **M9** | *(optional)* Multi-facility, per-space sensing, RFID/QR | 2–4 weeks | Scoped feature tests + safety review | ⬜ |
| **M10** | *(optional)* Flutter app, analytics, research extensions | variable | Separate product/research acceptance criteria | ⬜ |

## M1 — step plan (M1A done, M1B in progress)

1. Record the exact ESP32 board, wiring, and revise the pin map (fixes F-01,
   H-01, H-03 design constraints from the [V1 audit](../hardware/v1-audit.md)).
   — **M1A: pin map specified in `pinmap-v2.md` (provisional, pre-power gate §10).**
2. Electrical safety: level-shift 5 V ECHO (H-02), servo supply design (H-04),
   verify LED resistors (H-06) — coordinate with M6 where physical work is
   needed. — **M1A: specified in `pinmap-v2.md` + `bom.csv` (not built).**
3. Restructure the PlatformIO firmware into modules; extract **pure logic**
   (sensor classification, hysteresis, state transitions, count bounds) so it
   can be unit-tested on the host (`native` env).
   — **M1A: done (`lib/smartpark_core` + 41 native tests).**
4. Independent per-sensor triggering + filtering (FR-001, FR-002).
   — **M1A: done in code (staggered slots, hysteresis filter); hardware
   cross-talk measurement remains M6.**
5. Direction-aware passage confirmation hardware/logic (FR-003).
   — **M1A: FSM with ordered two-point contract. M1B: FSM v2 (grace,
   tolerance, re-arm, entry+exit independent) unit-tested; second points
   selected as IR beams on GPIO 4/16 (pinmap §9, not procured); Wokwi
   diagram + 3 scenarios written (lint green; 3/3 runs green 2026-11-06).**
6. Non-blocking barrier FSM with obstruction response (FR-005).
   — **M1A: guarded close. M1B: obstruction input added (GPIO 14, fresh
   CLEAR required every tick, fail-safe pull-up, mid-sweep abort — pinmap
   §12); obstruction hardware still M6.**
7. Persistent occupancy + startup reconciliation (FR-007).
   — **M1B: done in code (NVS 16-byte CRC-32 record, restore/flag/reject,
   host-tested); physical power-cycle evidence = M6.**
8. Unit, simulation and hardware tests with documented results.
   — 🟡 **M1A: 41 unit tests green. M1B: 59 unit tests green + `pio check`
   green + Wokwi lint green + 3/3 scenario runs green (2026-11-06); hardware = M6.**

## M2 — step plan (summary)

Versioned JSON schema + topic ACL plan, Wi-Fi/broker lifecycle, durable bounded
event queue with acks, unique event IDs/heartbeat, outage & replay test
scenarios (offline 30 s / 10 min, reboot during publish, duplicates, queue full).

## Working agreements

- Milestone scope is fixed by its exit gate; new ideas go to the backlog or a
  later milestone, not into an in-flight PR.
- Evidence required to close: build logs, test output, recordings or
  measurements — see [requirements](../requirements/requirements.md) acceptance
  matrix.
- Sequence matters: **M1 (local firmware correctness) before M2 (MQTT) before
  M3 (backend).** The blueprint's firmware development sequence
  (§6) is authoritative for M1.
