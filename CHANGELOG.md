# Changelog

All notable changes to SmartPark-IoT are documented here.
Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added — Milestone M2 (MQTT + offline event queue)
- **MQTT client** (src/mqtt_client.{hpp,cpp}): PubSubClient wrapper with non-blocking connect/reconnect, JSON event envelope, retained heartbeat, topic contract smartpark/{facility}/{device}/{events,heartbeat,commands}.
- **Persistent event queue** (lib/smartpark_core/persistent_queue.{hpp,cpp}): wraps EventQueue with NVS serialization — events survive reboot, seq numbers preserved, fail-closed decode.
- **Wi-Fi manager** (src/wifi_manager.{hpp,cpp}): non-blocking connect with exponential backoff; local operation fully independent of network.
- **NVS multi-key support** (src/nvs_store.hpp): load()/save() take an explicit key.
- **7 new native tests**: persistent queue round-trip, corruption rejection, dirty tracking.

### Added — Milestone M3 (FastAPI backend + PostgreSQL)
- **ackend/**: FastAPI app with SQLAlchemy models (Device, Event, OccupancySnapshot), Alembic migrations, JWT bearer auth, idempotent event ingest by (device_id, event_id), MQTT consumer.
- **API**: POST /events, GET /events, GET /status/{device_id}, GET /occupancy/{device_id}, GET /health, POST /token.
- **CI**: ackend-ci.yml runs pytest on push/PR.
- **7 tests passing**: ingest, idempotent dedup, auth required, invalid token rejected, list events, login, health.

### Added — Milestone M4 (SvelteKit operator dashboard)
- **rontend/**: SvelteKit app with Bearer token auth, dashboard (device health, occupancy, free spaces), reconciliation page, API client.
- **2 vitest tests**: login token storage, Bearer token on API requests.

### Added — Milestone M5 (device simulator + end-to-end integration)
- **ackend/simulator/device_simulator.py**: emits events in the same JSON envelope as ESP32 M2 firmware. Modes: direct (calls FastAPI), mqtt (publishes to broker). Scenarios: 
ormal, ull, sensor_failure, 
etwork_loss.
- **ackend/tests/test_e2e.py**: 7 end-to-end tests validating normal passage flow, idempotent replay, full-capacity denial, sensor failure, auth requirement.

### Fixed — Milestone M5
- ackend/app/api/status.py: occupancy endpoint orders by id.desc() instead of ecorded_at.desc() (second-level precision collisions).

### Added — Milestone M1B (passage v2, persistence, obstruction guard, simulation)
- **Two-point passage FSM v2** (passage_detector): confirms only ordered crossings (E1→E2 entry, X1→X2 exit); reversal cancels; missing second point never fabricates a count (FR-003).
- **Obstruction input** (GPIO 14): close needs fresh CLEAR at sweep start and every tick; BLOCKED/UNKNOWN never authorize closing; mid-sweep violation aborts to reopen.
- **NVS occupancy persistence** (persistence.{hpp,cpp}, src/nvs_store.hpp): 16-byte CRC-32 record; boot restore → KNOWN + isRestored(); corrupt record → stays UNKNOWN, never clamped.
- **FR-011 serial console**: R <0..255> reconcile, ? STATUS.
- **simulation/wokwi/**: headless Wokwi project running the real irmware.bin, 3 scenarios, lint green, 3/3 scenario runs green.
- **18 new native tests** (41 → **59 total**): entry/exit confirmation, reversal-cancel, gap crossing, fault handling, beam debounce, occupancy bounds, persistence validation, millis() rollover.

### Changed — Milestone M1B
- pins.hpp: GPIO 14 = obstruction input; GPIO 4 = beam E2; GPIO 16 = beam X2 (PSRAM-less board only).
- Obstruction input bias changed to INPUT_PULLUP (fail-safe: broken wire reads BLOCKED).
- Event seq widened uint16 → uint32; new sensor IDs SENSOR_BEAM_ENTRY=4, SENSOR_BEAM_EXIT=5, SENSOR_OBSTRUCTION=6; new event OCCUPANCY_RESTORED.

### Added — Milestone M1A (firmware architecture, safe hardware design, native tests)
- **Pure-logic core** (lib/smartpark_core/): config, event_types, event_queue, sensor_filter, passage_detector, occupancy_manager, arrier_controller, display_manager, parking_controller — no Arduino deps, no dynamic allocation, C++11.
- **ESP32 HAL** (src/): pins.hpp, sensor_reader, main.cpp rewritten with millis() scheduling (no delay() in loop()).
- **41 native unit tests** covering thresholds, timeouts, filtering, debounce, occupancy bounds, duplicate-event prevention, barrier transitions, millis() rollover.
- **CI**: 3 jobs — ESP32 compile, native tests, cppcheck (--fail-on-defect=medium).
- **Hardware design** (docs/hardware/pinmap-v2.md, om.csv): independent per-sensor TRIGs, staggered slots, 5 V→3.3 V ECHO dividers, servo power, LED/LCD checks.

### Changed — Milestone M1A (behavior vs V1)
- Timeouts are UNKNOWN, never "free" (V1 F-03).
- Approach is never counted (V1 F-02); occupancy changes only via explicit reconciliation.
- Occupancy boots UNKNOWN and defers admission (V1 F-06 invented free spaces).
- No blind timed close (V1 F-04); close requires observed valid FREE lane + fresh CLEAR.
- Independent staggered triggers (V1 F-01 shared one TRIG on GPIO 3 = UART0 RX).
- No delay() in loop(); unified hysteresis 15/30 cm; LCD lines always exactly 16 chars; visible ENTRY: FULL STOP refusal; occupancy bounds reject instead of clamping.

### Added — Milestone M0 (repository modernization)
- **legacy/v1/**: immutable archive of original academic project (parking_intelligent.ino, original-report.pdf, provenance README with SHA-256 checksums).
- **irmware/esp32/**: PlatformIO project compiling V1 logic unchanged; platformio.ini with pinned versions.
- **docs/**: architecture overview, requirements (FR/NFR IDs), hardware/V1 audit, M0–M10 roadmap, decision log (ADR-001), project blueprint.
- **Community files**: CONTRIBUTING.md, SECURITY.md, LICENSE (MIT), CHANGELOG.md, .github/workflows/firmware-ci.yml, .github/PULL_REQUEST_TEMPLATE.md.

### Removed — Milestone M0
- pasted_content_19.txt — verified byte-identical duplicate of parking_intelligent.ino; recoverable via git show.

## [Historical] — V1 academic prototype

The original project by Mehdi Koceir
([MehdiKoceir/Parking-intelligent-](https://github.com/MehdiKoceir/Parking-intelligent-))
is preserved at commit d566ec4e7529208aba63a7ea4ec09bb5d546878c. It predates this
changelog; its content is archived verbatim under legacy/v1/.
