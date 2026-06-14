from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import UUID

from fastapi import FastAPI, HTTPException, Query, Request, status
from fastapi.responses import HTMLResponse

from mineops.config import Settings, get_settings
from mineops.copilot.models import (
    ActionDecisionRequest,
    ActionDecisionResponse,
    InvestigationReport,
    InvestigationRequest,
)
from mineops.copilot.service import CopilotService, create_operations_agent
from mineops.demo import DemoFeed
from mineops.models import DeviceSnapshot, IngestResult, TelemetryEvent
from mineops.repository import (
    InMemoryTelemetryRepository,
    PostgresTelemetryRepository,
    TelemetryRepository,
)


def create_app(
    settings: Settings | None = None,
    repository: TelemetryRepository | None = None,
) -> FastAPI:
    resolved_settings = settings or get_settings()
    resolved_repository = repository or (
        InMemoryTelemetryRepository()
        if resolved_settings.profile == "demo"
        else PostgresTelemetryRepository(resolved_settings.database_url)
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        resolved_repository.initialize()
        feed = None
        if resolved_settings.profile == "demo" and resolved_settings.demo_autostart:
            feed = DemoFeed(
                resolved_repository,
                device_count=resolved_settings.device_count,
                interval_seconds=resolved_settings.publish_interval_seconds,
            )
            feed.start()
        try:
            yield
        finally:
            if feed is not None:
                feed.stop()
            resolved_repository.close()

    application = FastAPI(
        title="MineOps API",
        version="0.1.0",
        description="Mining fleet telemetry ingestion and operational queries.",
        lifespan=lifespan,
    )
    application.state.repository = resolved_repository
    application.state.settings = resolved_settings
    application.state.copilot = CopilotService(
        resolved_repository,
        create_operations_agent(resolved_settings),
    )

    @application.get("/", response_class=HTMLResponse, include_in_schema=False)
    def home() -> str:
        return """
        <!doctype html>
        <html lang="zh-CN">
          <head>
            <meta charset="utf-8">
            <meta name="viewport" content="width=device-width, initial-scale=1">
            <title>MineOps</title>
            <style>
              body {
                max-width: 760px;
                margin: 72px auto;
                padding: 0 24px;
                font: 16px/1.6 -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
                color: #17202a;
              }
              h1 { margin-bottom: 8px; font-size: 42px; }
              p { color: #4d5966; }
              a {
                display: inline-block;
                margin: 12px 12px 0 0;
                padding: 10px 16px;
                border-radius: 8px;
                background: #0b6e4f;
                color: white;
                text-decoration: none;
              }
              a.secondary { background: #263746; }
              code { background: #eef2f4; padding: 2px 5px; border-radius: 4px; }
            </style>
          </head>
          <body>
            <h1>MineOps is running</h1>
            <p>矿区设备遥测平台的本地开发服务已经启动。</p>
            <p>当前使用 <code>demo</code> 模式，后台会持续生成 10 台矿卡的模拟数据。</p>
            <a href="/docs">打开 API 文档</a>
            <a class="secondary" href="/api/v1/devices">查看设备数据</a>
          </body>
        </html>
        """

    @application.get("/health")
    def health(request: Request) -> dict[str, str | int]:
        repo: TelemetryRepository = request.app.state.repository
        return {
            "status": "ok",
            "profile": request.app.state.settings.profile,
            "event_count": repo.event_count(),
        }

    @application.post(
        "/api/v1/telemetry",
        response_model=IngestResult,
        status_code=status.HTTP_201_CREATED,
    )
    def ingest(event: TelemetryEvent, request: Request) -> IngestResult:
        repo: TelemetryRepository = request.app.state.repository
        inserted = repo.save(event)
        return IngestResult(inserted=inserted, event_id=event.event_id)

    @application.get("/api/v1/devices", response_model=list[DeviceSnapshot])
    def list_devices(request: Request) -> list[DeviceSnapshot]:
        repo: TelemetryRepository = request.app.state.repository
        return repo.list_latest()

    @application.get(
        "/api/v1/devices/{device_id}/telemetry",
        response_model=list[TelemetryEvent],
    )
    def device_history(
        device_id: str,
        request: Request,
        limit: int = Query(default=100, ge=1, le=1000),
    ) -> list[TelemetryEvent]:
        repo: TelemetryRepository = request.app.state.repository
        events = repo.history(device_id, limit)
        if not events:
            raise HTTPException(status_code=404, detail="device not found")
        return events

    @application.post(
        "/api/v1/copilot/investigations",
        response_model=InvestigationReport,
        status_code=status.HTTP_201_CREATED,
    )
    def investigate(
        investigation: InvestigationRequest,
        request: Request,
    ) -> InvestigationReport:
        copilot: CopilotService = request.app.state.copilot
        return copilot.investigate(investigation.goal)

    @application.get(
        "/api/v1/copilot/investigations/{run_id}",
        response_model=InvestigationReport,
    )
    def get_investigation(run_id: UUID, request: Request) -> InvestigationReport:
        copilot: CopilotService = request.app.state.copilot
        try:
            return copilot.get_run(run_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="investigation not found") from exc

    @application.post(
        "/api/v1/copilot/actions/{action_id}/decision",
        response_model=ActionDecisionResponse,
    )
    def decide_action(
        action_id: UUID,
        decision: ActionDecisionRequest,
        request: Request,
    ) -> ActionDecisionResponse:
        copilot: CopilotService = request.app.state.copilot
        try:
            return copilot.decide_action(action_id, decision)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="action not found") from exc
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    return application


app = create_app()
