import json
import logging
import sys

from datetime import datetime, timezone


class JSONFormatter(logging.Formatter):

    def format(
        self,
        record: logging.LogRecord,
    ) -> str:

        payload = {

            "timestamp": datetime.fromtimestamp(
                record.created,
                tz=timezone.utc,
            ).isoformat(),

            "level": record.levelname,

            "logger": record.name,

            "message": record.getMessage(),
        }

        optional_fields = [

            "request_id",

            "conversation_id",

            "method",

            "path",

            "status_code",

            "duration_ms",

            "tool_name",

            "event",
        ]

        for field in optional_fields:

            if hasattr(record, field):

                payload[field] = getattr(
                    record,
                    field,
                )

        if record.exc_info:

            payload["exception"] = (
                self.formatException(
                    record.exc_info
                )
            )

        return json.dumps(
            payload,
            ensure_ascii=False,
            default=str,
        )


def configure_logging(
    level: str = "INFO",
) -> None:

    handler = logging.StreamHandler(
        sys.stdout
    )

    handler.setFormatter(
        JSONFormatter()
    )

    root_logger = logging.getLogger()

    root_logger.handlers.clear()

    root_logger.addHandler(handler)

    root_logger.setLevel(
        level.upper()
    )

    logging.getLogger(
        "httpx"
    ).setLevel(logging.WARNING)

    logging.getLogger(
        "httpcore"
    ).setLevel(logging.WARNING)