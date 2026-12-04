from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from backend.app.db.readonly import readonly_connection


def main():

    print("\n========== READ-ONLY DATABASE CHECK ==========")

    with readonly_connection() as conn:

        settings = conn.execute(
            text(
                """
                SELECT
                    current_database() AS database,
                    current_setting(
                        'transaction_read_only'
                    ) AS read_only,
                    current_setting(
                        'transaction_isolation'
                    ) AS isolation_level,
                    current_setting(
                        'statement_timeout'
                    ) AS statement_timeout,
                    current_setting(
                        'lock_timeout'
                    ) AS lock_timeout
                """
            )
        ).mappings().one()

        for name, value in settings.items():

            print(f"{name}: {value}")

        inventory_count = conn.execute(
            text("SELECT COUNT(*) FROM inventory")
        ).scalar_one()

        print("Inventory records:", inventory_count)

        assert settings["read_only"] == "on"

        assert (
            settings["isolation_level"]
            == "repeatable read"
        )

        assert inventory_count > 0

    print("\n========== WRITE PROTECTION TEST ==========")

    try:

        with readonly_connection() as conn:

            # Even an UPDATE that matches no records
            # must be rejected by PostgreSQL.

            conn.execute(
                text(
                    """
                    UPDATE inventory
                    SET on_hand_quantity = on_hand_quantity
                    WHERE 1 = 0
                    """
                )
            )

    except DBAPIError as exc:

        sqlstate = getattr(
            exc.orig,
            "sqlstate",
            None,
        )

        if sqlstate != "25006":

            raise

        print("Write operation blocked: True")

        print("PostgreSQL SQLSTATE:", sqlstate)

    else:

        raise RuntimeError(
            "Read-only protection failed"
        )

    print("\n========== CONNECTION RECOVERY ==========")

    with readonly_connection() as conn:

        count_after = conn.execute(
            text("SELECT COUNT(*) FROM inventory")
        ).scalar_one()

    assert count_after == inventory_count

    print("Connection recovery: PASSED")

    print("Inventory record count unchanged: True")

    print("\nALL READ-ONLY CHECKS PASSED")


if __name__ == "__main__":

    main()