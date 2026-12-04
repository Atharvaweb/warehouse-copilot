import logging

from collections.abc import Generator
from contextlib import contextmanager
from time import perf_counter

from sqlalchemy import text
from sqlalchemy.engine import Connection

from backend.app.db.session import engine


logger = logging.getLogger(__name__)


DEFAULT_STATEMENT_TIMEOUT_MS = 3000

DEFAULT_LOCK_TIMEOUT_MS = 1000

MAX_STATEMENT_TIMEOUT_MS = 10000


@contextmanager
def readonly_connection(
    statement_timeout_ms: int = DEFAULT_STATEMENT_TIMEOUT_MS,
) -> Generator[Connection, None, None]:

    """
    Provide a consistent, read-only PostgreSQL transaction
    for trusted warehouse query services.
    """

    if (
        isinstance(statement_timeout_ms, bool)
        or not isinstance(statement_timeout_ms, int)
        or not 1 <= statement_timeout_ms
        <= MAX_STATEMENT_TIMEOUT_MS
    ):

        raise ValueError(
            "Invalid database statement timeout"
        )

    started = perf_counter()

    with engine.connect() as connection:

        transaction = connection.begin()

        try:

            # Prevent persistent database modifications
            # and maintain a consistent transaction snapshot.

            connection.execute(
                text(
                    "SET TRANSACTION "
                    "ISOLATION LEVEL REPEATABLE READ, "
                    "READ ONLY"
                )
            )

            # Limit the execution time of each SQL statement.

            connection.execute(
                text(
                    "SELECT set_config("
                    "'statement_timeout', "
                    ":timeout, true)"
                ),
                {
                    "timeout": f"{statement_timeout_ms}ms"
                },
            )

            # Prevent prolonged database lock waits.

            connection.execute(
                text(
                    "SELECT set_config("
                    "'lock_timeout', "
                    ":timeout, true)"
                ),
                {
                    "timeout": (
                        f"{DEFAULT_LOCK_TIMEOUT_MS}ms"
                    )
                },
            )

            yield connection

        except Exception as exc:

            logger.warning(
                "warehouse_read_query_failed",
                extra={
                    "error_type": type(exc).__name__,
                    "elapsed_ms": round(
                        (perf_counter() - started) * 1000,
                        3,
                    ),
                },
            )

            raise

        finally:

            if transaction.is_active:

                transaction.rollback()

            logger.debug(
                "warehouse_read_transaction_closed",
                extra={
                    "elapsed_ms": round(
                        (perf_counter() - started) * 1000,
                        3,
                    ),
                },
            )