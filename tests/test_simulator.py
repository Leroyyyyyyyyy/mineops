from datetime import UTC, datetime

from mineops.simulator import FleetSimulator


def test_simulator_generates_one_valid_event_per_device() -> None:
    simulator = FleetSimulator(device_count=3, seed=7, fault_probability=0)
    events = simulator.next_events(datetime(2026, 6, 11, 6, 0, tzinfo=UTC))

    assert len(events) == 3
    assert {event.device_id for event in events} == {
        "haul-truck-001",
        "haul-truck-002",
        "haul-truck-003",
    }
    assert all(event.sequence == 1 for event in events)
    assert all(event.fault_code is None for event in events)


def test_simulator_increments_sequences() -> None:
    simulator = FleetSimulator(device_count=1, seed=7)

    first = simulator.next_events()[0]
    second = simulator.next_events()[0]

    assert second.sequence == first.sequence + 1
