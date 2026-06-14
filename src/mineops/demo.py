from __future__ import annotations

from threading import Event, Thread
from time import sleep

from mineops.repository import TelemetryRepository
from mineops.simulator import FleetSimulator


class DemoFeed:
    def __init__(
        self,
        repository: TelemetryRepository,
        device_count: int,
        interval_seconds: float,
    ) -> None:
        self._repository = repository
        self._interval_seconds = interval_seconds
        self._simulator = FleetSimulator(device_count=device_count)
        self._stop = Event()
        self._thread = Thread(target=self._run, name="mineops-demo-feed", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=max(2.0, self._interval_seconds * 2))

    def _run(self) -> None:
        while not self._stop.is_set():
            for event in self._simulator.next_events():
                self._repository.save(event)
            sleep(self._interval_seconds)
