from __future__ import annotations

from datetime import datetime
from statistics import fmean
from typing import Any

from pydantic import BaseModel

from mineops.copilot.models import EvidenceRecord, Severity
from mineops.models import DeviceSnapshot, TelemetryEvent
from mineops.repository import TelemetryRepository


class DeviceRisk(BaseModel):
    device_id: str
    severity: Severity
    reasons: list[str]
    observed_at: datetime
    engine_temp_c: float
    vibration_mms: float
    fuel_pct: float
    fault_code: str | None


class OperationsTools:
    def __init__(self, repository: TelemetryRepository) -> None:
        self._repository = repository

    @staticmethod
    def definitions() -> list[dict[str, Any]]:
        return [
            {
                "type": "function",
                "name": "fleet_risk_snapshot",
                "description": (
                    "Read the latest fleet state and rank devices using deterministic "
                    "safety thresholds. Use this first for fleet-wide investigation. "
                    "This tool is read-only and has no side effects."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {},
                    "required": [],
                    "additionalProperties": False,
                },
                "strict": True,
            },
            {
                "type": "function",
                "name": "device_history_summary",
                "description": (
                    "Read recent telemetry for one device and return bounded statistics "
                    "and fault evidence. Use it to verify a suspected device before "
                    "recommending action. This tool is read-only."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "device_id": {
                            "type": "string",
                            "description": "Exact device ID from fleet_risk_snapshot.",
                        },
                        "limit": {
                            "type": "integer",
                            "description": "Number of recent events to inspect, from 1 to 100.",
                        },
                    },
                    "required": ["device_id", "limit"],
                    "additionalProperties": False,
                },
                "strict": True,
            },
        ]

    def call(self, name: str, arguments: dict[str, Any]) -> EvidenceRecord:
        if name == "fleet_risk_snapshot":
            return self.fleet_risk_snapshot()
        if name == "device_history_summary":
            return self.device_history_summary(
                device_id=str(arguments["device_id"]),
                limit=max(1, min(int(arguments["limit"]), 100)),
            )
        raise ValueError(f"unknown copilot tool: {name}")

    def fleet_risk_snapshot(self) -> EvidenceRecord:
        devices = self._repository.list_latest()
        risks = [self._risk_for_device(device) for device in devices]
        risks.sort(key=lambda item: (-self._severity_rank(item.severity), item.device_id))
        counts = {
            severity: sum(item.severity == severity for item in risks)
            for severity in ("critical", "warning", "normal")
        }
        evidence_id = "fleet-risk-snapshot"
        return EvidenceRecord(
            evidence_id=evidence_id,
            tool_name="fleet_risk_snapshot",
            summary=(
                f"Fleet contains {len(risks)} devices: {counts['critical']} critical, "
                f"{counts['warning']} warning, {counts['normal']} normal."
            ),
            data={
                "counts": counts,
                "devices": [item.model_dump(mode="json") for item in risks],
            },
        )

    def device_history_summary(self, device_id: str, limit: int) -> EvidenceRecord:
        events = self._repository.history(device_id, limit)
        evidence_id = f"device-history:{device_id}"
        if not events:
            return EvidenceRecord(
                evidence_id=evidence_id,
                tool_name="device_history_summary",
                summary=f"No telemetry history exists for {device_id}.",
                data={"device_id": device_id, "event_count": 0},
            )

        return EvidenceRecord(
            evidence_id=evidence_id,
            tool_name="device_history_summary",
            summary=(
                f"Inspected {len(events)} recent events for {device_id}; "
                f"max temperature {max(item.engine_temp_c for item in events):.1f} C, "
                f"max vibration {max(item.vibration_mms for item in events):.1f} mm/s."
            ),
            data=self._history_statistics(device_id, events),
        )

    @staticmethod
    def _risk_for_device(device: DeviceSnapshot) -> DeviceRisk:
        reasons: list[str] = []
        severity: Severity = "normal"
        if device.fault_code:
            severity = "critical"
            reasons.append(f"active fault code {device.fault_code}")
        if device.engine_temp_c >= 115:
            severity = "critical"
            reasons.append(f"engine temperature {device.engine_temp_c:.1f} C")
        elif device.engine_temp_c >= 100 and severity != "critical":
            severity = "warning"
            reasons.append(f"elevated engine temperature {device.engine_temp_c:.1f} C")
        if device.vibration_mms >= 15:
            severity = "critical"
            reasons.append(f"vibration {device.vibration_mms:.1f} mm/s")
        elif device.vibration_mms >= 8 and severity != "critical":
            severity = "warning"
            reasons.append(f"elevated vibration {device.vibration_mms:.1f} mm/s")
        if device.fuel_pct <= 10 and severity == "normal":
            severity = "warning"
            reasons.append(f"low fuel {device.fuel_pct:.1f}%")
        if not reasons:
            reasons.append("latest telemetry is within configured thresholds")
        return DeviceRisk(
            device_id=device.device_id,
            severity=severity,
            reasons=reasons,
            observed_at=device.observed_at,
            engine_temp_c=device.engine_temp_c,
            vibration_mms=device.vibration_mms,
            fuel_pct=device.fuel_pct,
            fault_code=device.fault_code,
        )

    @staticmethod
    def _history_statistics(
        device_id: str,
        events: list[TelemetryEvent],
    ) -> dict[str, Any]:
        return {
            "device_id": device_id,
            "event_count": len(events),
            "window_start": min(item.observed_at for item in events).isoformat(),
            "window_end": max(item.observed_at for item in events).isoformat(),
            "engine_temp_c": {
                "average": round(fmean(item.engine_temp_c for item in events), 2),
                "maximum": max(item.engine_temp_c for item in events),
            },
            "vibration_mms": {
                "average": round(fmean(item.vibration_mms for item in events), 2),
                "maximum": max(item.vibration_mms for item in events),
            },
            "fault_codes": sorted(
                {item.fault_code for item in events if item.fault_code is not None}
            ),
            "latest_sequence": max(item.sequence for item in events),
        }

    @staticmethod
    def _severity_rank(severity: Severity) -> int:
        return {"normal": 0, "warning": 1, "critical": 2}[severity]
