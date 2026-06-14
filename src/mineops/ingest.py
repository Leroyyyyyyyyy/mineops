from __future__ import annotations

import logging

import paho.mqtt.client as mqtt
from pydantic import ValidationError

from mineops.config import Settings
from mineops.models import TelemetryEvent
from mineops.repository import PostgresTelemetryRepository

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("mineops.ingest")


def main() -> None:
    settings = Settings()
    repository = PostgresTelemetryRepository(settings.database_url)
    repository.initialize()

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)

    def on_connect(
        mqtt_client: mqtt.Client,
        _userdata: object,
        _flags: mqtt.ConnectFlags,
        reason_code: mqtt.ReasonCode,
        _properties: mqtt.Properties | None,
    ) -> None:
        if reason_code.is_failure:
            logger.error("mqtt connection failed: %s", reason_code)
            return
        mqtt_client.subscribe(settings.mqtt_topic, qos=1)
        logger.info("subscribed topic=%s", settings.mqtt_topic)

    def on_message(
        _mqtt_client: mqtt.Client,
        _userdata: object,
        message: mqtt.MQTTMessage,
    ) -> None:
        try:
            event = TelemetryEvent.model_validate_json(message.payload)
            inserted = repository.save(event)
            logger.info(
                "telemetry_received device_id=%s sequence=%s inserted=%s",
                event.device_id,
                event.sequence,
                inserted,
            )
        except ValidationError as exc:
            logger.warning("invalid_telemetry errors=%s", exc.error_count())
        except Exception:
            logger.exception("telemetry_ingest_failed")

    client.on_connect = on_connect
    client.on_message = on_message

    try:
        client.connect(settings.mqtt_host, settings.mqtt_port)
        client.loop_forever()
    except KeyboardInterrupt:
        pass
    finally:
        client.disconnect()
        repository.close()


if __name__ == "__main__":
    main()
