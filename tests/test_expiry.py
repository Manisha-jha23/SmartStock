
from datetime import datetime, timedelta, timezone

from app.core.database import SessionLocal
from app.models.reservation import Reservation
from app.models.inventory import Inventory
from app.workers.expiry_worker import release_expired_reservations


def test_expiry():
    db = SessionLocal()

    try:
        # Find an active reservation.
        reservation = (
            db.query(Reservation)
            .filter(Reservation.status == "ACTIVE")
            .first()
        )

        if reservation is None:
            print("No active reservation found!")
            return

        # Make its expiry time five minutes in the past.
        reservation.expires_at = (
            datetime.now(timezone.utc) - timedelta(minutes=5)
        )
        db.commit()

        print("Reservation expiry time moved into the past.")

        # Inspect all expired active reservations BEFORE running worker.
        expired_reservations = (
            db.query(Reservation)
            .filter(
                Reservation.status == "ACTIVE",
                Reservation.expires_at <= datetime.now(timezone.utc)
            )
            .all()
        )

        print("\nALL EXPIRED ACTIVE RESERVATIONS:")

        for item in expired_reservations:
            stock = (
                db.query(Inventory)
                .filter(
                    Inventory.sku_id == item.sku_id,
                    Inventory.node_id == item.node_id
                )
                .first()
            )

            print(
                "ID:", item.reservation_id,
                "| SKU:", item.sku_id,
                "| Node:", item.node_id,
                "| Quantity:", item.quantity,
                "| Inventory reserved:", stock.reserved
            )

        # Run the expiry worker.
        count = release_expired_reservations(db)

        print("\nExpired reservations released:", count)

        # Run the worker again to check duplicate protection.
        second_count = release_expired_reservations(db)

        print("Second run released:", second_count)

        assert second_count == 0

        print("PASS: Duplicate expiry processing prevented!")

        # Check reservation status.
        db.refresh(reservation)
        print("Reservation status:", reservation.status)

        # Check inventory.
        inventory = (
            db.query(Inventory)
            .filter_by(
                sku_id=reservation.sku_id,
                node_id=reservation.node_id
            )
            .first()
        )

        print("Available:", inventory.available)
        print("Reserved:", inventory.reserved)
        print("Sold:", inventory.sold)

        # Verify inventory balance.
        assert (
            inventory.available
            + inventory.reserved
            + inventory.sold
            == inventory.initial_quantity
        )

        assert reservation.status == "EXPIRED"

        print("PASS: Expired reservation released successfully!")

    finally:
        db.close()


if __name__ == "__main__":
    test_expiry()
