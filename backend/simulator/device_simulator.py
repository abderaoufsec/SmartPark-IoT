"""SmartPark-IoT device simulator (M5)."""
from __future__ import annotations

import json
import random
import time
from dataclasses import dataclass
from enum import Enum
from typing import Callable, Optional

import paho.mqtt.client as mqtt


class EventType(str, Enum):
    ENTRY_APPROACH = "ENTRY_APPROACH"
    ENTRY_APPROACH_CANCELLED = "ENTRY_APPROACH_CANCELLED"
    EXIT_APPROACH = "EXIT_APPROACH"
    EXIT_APPROACH_CANCELLED = "EXIT_APPROACH_CANCELLED"
    PASSAGE_CONFIRMED_ENTRY = "PASSAGE_CONFIRMED_ENTRY"
    PASSAGE_CONFIRMED_EXIT = "PASSAGE_CONFIRMED_EXIT"
    OCCUPANCY_RECONCILED = "OCCUPANCY_RECONCILED"
    OCCUPANCY_CHANGE_REJECTED = "OCCUPANCY_CHANGE_REJECTED"
    ADMISSION_DENIED = "ADMISSION_DENIED"
    BARRIER_STATE_CHANGED = "BARRIER_STATE_CHANGED"
    SENSOR_CHANGED = "SENSOR_CHANGED"
    SENSOR_FAULT = "SENSOR_FAULT"
    OCCUPANCY_RESTORED = "OCCUPANCY_RESTORED"


@dataclass
class SimConfig:
    facility_id: str = "fac-demo"
    device_id: str = "esp32-001"
    capacity: int = 6
    mqtt_host: str = "localhost"
    mqtt_port: int = 1883
    mqtt_username: str = ""
    mqtt_password: str = ""
    mode: str = "direct"  # "mqtt" or "direct"
    api_base: str = "http://localhost:8000"
    seed: Optional[int] = None


@dataclass
class SimEvent:
    type: EventType
    sensor_id: int
    value: int
    at_ms: int
    seq: int

    def to_envelope(self) -> dict:
        return {
            "t": self.type.value,
            "s": self.sensor_id,
            "v": self.value,
            "a": self.at_ms,
            "q": self.seq,
        }


class DeviceSimulator:
    """Simulates one ESP32 device emitting parking events."""

    def __init__(self, config: SimConfig):
        self.config = config
        if config.seed is not None:
            random.seed(config.seed)
        self._seq = 0
        self._count = 0
        self._mqtt_client: Optional[mqtt.Client] = None
        self._connected = False
        self._publish_fn: Optional[Callable[[dict], None]] = None

    # ------------------------------------------------------------------
    # Sequence / envelope helpers
    # ------------------------------------------------------------------
    def _next_seq(self) -> int:
        self._seq += 1
        return self._seq

    def _make_event(
        self, type: EventType, sensor_id: int = 0xFF, value: int = 0
    ) -> SimEvent:
        return SimEvent(
            type=type,
            sensor_id=sensor_id,
            value=value,
            at_ms=int(time.time() * 1000),
            seq=self._next_seq(),
        )

    def _emit(self, event: SimEvent) -> None:
        envelope = event.to_envelope()
        payload = json.dumps(envelope)

        if self._publish_fn:
            self._publish_fn(envelope)
        elif self.config.mode == "mqtt":
            self._publish_mqtt(payload)
        elif self.config.mode == "direct":
            self._publish_direct(envelope)

    def _publish_mqtt(self, payload: str) -> None:
        if not self._connected:
            return
        topic = f"smartpark/{self.config.facility_id}/{self.config.device_id}/events"
        self._mqtt_client.publish(topic, payload, qos=1)

    def _publish_direct(self, envelope: dict) -> None:
        """Call the FastAPI /events endpoint directly (no broker needed)."""
        import urllib.request

        event_id = f"{self.config.device_id}-boot1-{envelope['q']:06d}"
        body = {
            "event_id": event_id,
            "device_id": self.config.device_id,
            "type": envelope["t"],
            "sensor_id": envelope["s"],
            "value": envelope["v"],
            "at_ms": envelope["a"],
            "seq": envelope["q"],
        }
        data = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(
            f"{self.config.api_base}/events/",
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            if resp.status not in (200, 201):
                raise RuntimeError(f"API returned {resp.status}")

    def set_publish_callback(self, fn: Callable[[dict], None]) -> None:
        """Register a callback to receive published envelopes (test mode)."""
        self._publish_fn = fn

    # ------------------------------------------------------------------
    # MQTT broker connection
    # ------------------------------------------------------------------
    def connect_mqtt(self) -> None:
        self._mqtt_client = mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION2)
        if self.config.mqtt_username:
            self._mqtt_client.username_pw_set(
                self.config.mqtt_username, self.config.mqtt_password
            )

        def on_connect(client, userdata, flags, rc, properties=None):
            self._connected = rc == 0
            print(f"[sim] MQTT connected: rc={rc}")

        def on_disconnect(client, userdata, disconnect_flags, rc, properties=None):
            self._connected = False
            print(f"[sim] MQTT disconnected: rc={rc}")

        self._mqtt_client.on_connect = on_connect
        self._mqtt_client.on_disconnect = on_disconnect
        self._mqtt_client.connect(self.config.mqtt_host, self.config.mqtt_port, keepalive=60)
        self._mqtt_client.loop_start()

    def disconnect_mqtt(self) -> None:
        if self._mqtt_client:
            self._mqtt_client.loop_stop()
            self._mqtt_client.disconnect()
            self._connected = False


    # ------------------------------------------------------------------
    # Scenarios
    # ------------------------------------------------------------------
    def scenario_normal(self, entries: int = 3, exits: int = 2) -> list[dict]:
        """Normal operation: vehicles enter and exit, count stays bounded."""
        emitted: list[dict] = []
        self._publish_fn = emitted.append

        # Entry approaches
        for i in range(entries):
            self._emit(self._make_event(EventType.ENTRY_APPROACH, sensor_id=0, value=1))
            # Vehicle passes second point -> confirmed entry
            self._emit(
                self._make_event(
                    EventType.PASSAGE_CONFIRMED_ENTRY, sensor_id=0, value=1
                )
            )
            self._count = min(self._count + 1, self.config.capacity)

        # Exit approaches
        for i in range(exits):
            self._emit(self._make_event(EventType.EXIT_APPROACH, sensor_id=3, value=1))
            self._emit(
                self._make_event(
                    EventType.PASSAGE_CONFIRMED_EXIT, sensor_id=3, value=-1
                )
            )
            self._count = max(self._count - 1, 0)

        return emitted

    def scenario_full(self) -> list[dict]:
        """Fill the lot to capacity; further entry is denied."""
        emitted: list[dict] = []
        self._publish_fn = emitted.append

        for i in range(self.config.capacity):
            self._emit(
                self._make_event(
                    EventType.PASSAGE_CONFIRMED_ENTRY, sensor_id=0, value=1
                )
            )
            self._count = min(self._count + 1, self.config.capacity)

        # Attempt one more entry while full -> ADMISSION_DENIED
        self._emit(
            self._make_event(
                EventType.ADMISSION_DENIED, sensor_id=0, value=0
            )
        )

        return emitted

    def scenario_sensor_failure(self) -> list[dict]:
        """Sensor times out -> UNKNOWN; system never invents free space."""
        emitted: list[dict] = []
        self._publish_fn = emitted.append

        # Sensor times out (invalid reading)
        self._emit(self._make_event(EventType.SENSOR_FAULT, sensor_id=0, value=0))
        # Occupancy stays as-is; no automatic free-space invention
        self._emit(self._make_event(EventType.SENSOR_CHANGED, sensor_id=0, value=0))

        return emitted

    def scenario_network_loss(self) -> list[dict]:
        """Simulate network loss: events queued, replayed on reconnect."""
        emitted: list[dict] = []
        self._publish_fn = emitted.append

        # Emit events before "network loss"
        for i in range(3):
            self._emit(
                self._make_event(
                    EventType.PASSAGE_CONFIRMED_ENTRY, sensor_id=0, value=1
                )
            )
            self._count = min(self._count + 1, self.config.capacity)

        # Simulate reconnect: same events replayed (idempotent ingest dedups)
        for i in range(3):
            self._emit(
                self._make_event(
                    EventType.PASSAGE_CONFIRMED_ENTRY, sensor_id=0, value=1
                )
            )

        return emitted

    def run(self, scenario: str = "normal", **kwargs) -> list[dict]:
        """Run a named scenario and return emitted envelopes."""
        scenarios = {
            "normal": self.scenario_normal,
            "full": self.scenario_full,
            "sensor_failure": self.scenario_sensor_failure,
            "network_loss": self.scenario_network_loss,
        }
        if scenario not in scenarios:
            raise ValueError(
                f"Unknown scenario '{scenario}'. Choose from: {list(scenarios)}"
            )
        return scenarios[scenario](**kwargs)