from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="MINEOPS_",
        extra="ignore",
    )

    profile: Literal["demo", "service"] = "demo"
    database_url: str = "postgresql://mineops:mineops@localhost:5432/mineops"
    mqtt_host: str = "localhost"
    mqtt_port: int = Field(default=1883, ge=1, le=65535)
    mqtt_topic: str = "mineops/v1/telemetry"
    device_count: int = Field(default=10, ge=1, le=500)
    publish_interval_seconds: float = Field(default=1.0, gt=0, le=60)
    demo_autostart: bool = True
    copilot_provider: Literal["deterministic", "openai"] = "deterministic"
    openai_api_key: str | None = None
    openai_model: str = "gpt-5.5"
    openai_reasoning_effort: Literal["low", "medium", "high", "xhigh"] = "low"
    copilot_max_tool_rounds: int = Field(default=6, ge=1, le=20)


@lru_cache
def get_settings() -> Settings:
    return Settings()
