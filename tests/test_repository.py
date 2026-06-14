from datetime import timedelta

from mineops.models import TelemetryEvent
from mineops.repository import InMemoryTelemetryRepository


def test_repository_is_idempotent(event: TelemetryEvent) -> None:
    repository = InMemoryTelemetryRepository()

    assert repository.save(event) is True
    assert repository.save(event) is False
    assert repository.event_count() == 1


def test_older_event_does_not_replace_latest(event: TelemetryEvent) -> None:
    repository = InMemoryTelemetryRepository()
    newer = event.model_copy(
        update={
            "event_id": "00000000-0000-0000-0000-000000000002",
            "sequence": 2,
            "observed_at": event.observed_at + timedelta(seconds=1),
        }
    )
    older = event.model_copy(
        update={
            "event_id": "00000000-0000-0000-0000-000000000003",
            "sequence": 0,
            "observed_at": event.observed_at - timedelta(seconds=1),
        }
    )

    repository.save(newer)
    repository.save(older)

    assert repository.list_latest()[0].sequence == 2
    assert repository.event_count() == 2
