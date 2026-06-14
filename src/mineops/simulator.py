from __future__ import annotations

import argparse
import json
import math
import random
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol
from uuid import uuid4

import paho.mqtt.client as mqtt

from mineops.config import Settings
from mineops.models import TelemetryEvent


@dataclass
class DeviceState:
    device_id: str
    latitude: float
    longitude: float
    heading_radians: float
    sequence: int = 0
    fuel_pct: float = 100.0


class FleetSimulator:
    def __init__(
        self,
        device_count: int,
        *,
        seed: int = 42,
        fault_probability: float = 0.02,
    ) -> None:
        self._random = random.Random(seed)
        self._fault_probability = fault_probability
        self._devices = [
            DeviceState(
                device_id=f"haul-truck-{index + 1:03d}",
                latitude=-22.295 + self._random.uniform(-0.02, 0.02),
                longitude=118.610 + self._random.uniform(-0.02, 0.02),
                heading_radians=self._random.uniform(0, math.tau),
            )
            for index in range(device_count)
        ]

    def next_events(self, observed_at: datetime | None = None) -> list[TelemetryEvent]:
        timestamp = observed_at or datetime.now(UTC)
        return [self._next_event(device, timestamp) for device in self._devices]

    def _next_event(self, device: DeviceState, observed_at: datetime) -> TelemetryEvent:
        device.sequence += 1
        device.heading_radians += self._random.uniform(-0.12, 0.12)
        device.latitude += math.cos(device.heading_radians) * 0.00012
        device.longitude += math.sin(device.heading_radians) * 0.00012
        device.fuel_pct = max(0.0, device.fuel_pct - self._random.uniform(0.01, 0.05))

        has_fault = self._random.random() < self._fault_probability
        fault_code = self._random.choice(["ENG_TEMP_HIGH", "VIBRATION_HIGH"]) if has_fault else None
        engine_temp = self._random.uniform(78, 96) + (35 if fault_code == "ENG_TEMP_HIGH" else 0)
        vibration = self._random.uniform(2.0, 6.0) + (
            16 if fault_code == "VIBRATION_HIGH" else 0
        )

        return TelemetryEvent(
            event_id=uuid4(),
            device_id=device.device_id,
            sequence=device.sequence,
            observed_at=observed_at,
            latitude=round(device.latitude, 6),
            longitude=round(device.longitude, 6),
            speed_kph=round(self._random.uniform(15, 48), 2),
            engine_temp_c=round(engine_temp, 2),
            vibration_mms=round(vibration, 2),
            payload_t=round(self._random.uniform(120, 280), 2),
            fuel_pct=round(device.fuel_pct, 2),
            fault_code=fault_code,
        )


class Publisher(Protocol):
    def publish(self, event: TelemetryEvent) -> None: ...

    def close(self) -> None: ...


class StdoutPublisher:
    def publish(self, event: TelemetryEvent) -> None:
        print(event.model_dump_json(), flush=True)

    def close(self) -> None:
        return None


class MqttPublisher:
    def __init__(self, settings: Settings) -> None:
        self._topic = settings.mqtt_topic
        self._client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        self._client.connect(settings.mqtt_host, settings.mqtt_port)
        self._client.loop_start()

    def publish(self, event: TelemetryEvent) -> None:
        payload = json.dumps(event.model_dump(mode="json"))
        result = self._client.publish(self._topic, payload, qos=1)
        result.wait_for_publish()

    def close(self) -> None:
        self._client.loop_stop()
        self._client.disconnect()


def main() -> None:
    parser = argparse.ArgumentParser(description="Publish simulated mine fleet telemetry")
    parser.add_argument("--transport", choices=["stdout", "mqtt"], default="stdout")
    parser.add_argument("--cycles", type=int, default=0, help="0 runs forever")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    settings = Settings()
    simulator = FleetSimulator(settings.device_count, seed=args.seed)
    publisher: Publisher = (
        MqttPublisher(settings) if args.transport == "mqtt" else StdoutPublisher()
    )

    cycle = 0
    try:
        while args.cycles == 0 or cycle < args.cycles:
            for event in simulator.next_events():
                publisher.publish(event)
            cycle += 1
            time.sleep(settings.publish_interval_seconds)
    except KeyboardInterrupt:
        pass
    finally:
        publisher.close()


if __name__ == "__main__":
    main()
