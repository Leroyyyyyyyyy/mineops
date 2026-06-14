from fastapi.testclient import TestClient

from mineops.api import create_app
from mineops.config import Settings
from mineops.models import TelemetryEvent
from mineops.repository import InMemoryTelemetryRepository


def test_ingest_and_query_event(event: TelemetryEvent) -> None:
    repository = InMemoryTelemetryRepository()
    settings = Settings(profile="demo", demo_autostart=False)
    app = create_app(settings=settings, repository=repository)

    with TestClient(app) as client:
        home = client.get("/")
        assert home.status_code == 200
        assert "MineOps is running" in home.text

        response = client.post("/api/v1/telemetry", json=event.model_dump(mode="json"))
        assert response.status_code == 201
        assert response.json()["inserted"] is True

        duplicate = client.post("/api/v1/telemetry", json=event.model_dump(mode="json"))
        assert duplicate.status_code == 201
        assert duplicate.json()["inserted"] is False

        devices = client.get("/api/v1/devices")
        assert devices.status_code == 200
        assert devices.json()[0]["device_id"] == event.device_id

        history = client.get(f"/api/v1/devices/{event.device_id}/telemetry")
        assert history.status_code == 200
        assert history.json()[0]["sequence"] == event.sequence
