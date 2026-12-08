
import uuid
from datetime import datetime, timedelta, timezone

from app.core.database import SessionLocal
from app.models.reservation import Reservation
from app.models.inventory import Inventory
from app.services.reservation_service import reserve_inventory
from app.workers.expiry_worker import release_expired_reservations


def test_expiry():
    db = SessionLocal()

    try:
        # Create unique inventory for this test.
        sku_id = "EXPIRY-" + uuid.uuid4().hex[:12]

        inventory = Inventory(
            sku_id=sku_id,
            node_id="DELHI",
            initial_quantity=100,
            available=100,
            reserved=0,
            sold=0,
            safety_stock=10
        )

        db.add(inventory)
        db.commit()

        # Create a reservation.
        result = reserve_inventory(
            db=db,
            sku_id=sku_id,
            node_id="DELHI",
            quantity=5
        )

        assert result is not None

        reservation_id = result["reservation_id"]

        reservation = (
            db.query(Reservation)
            .filter_by(reservation_id=reservation_id)
            .first()
        )

        # Move expiry time five minutes into the past.
        reservation.expires_at = (
            datetime.now(timezone.utc) - timedelta(minutes=5)
        )
        db.commit()

        print("Reservation expiry time moved into the past.")

        # Run expiry worker.
        count = release_expired_reservations(db)

        print("Expired reservations released:", count)

        assert count >=1

        # Run it again to verify duplicate protection.
        second_count = release_expired_reservations(db)

        print("Second run released:", second_count)

        assert second_count == 0

        db.refresh(reservation)

        assert reservation.status == "EXPIRED"

        inventory = (
            db.query(Inventory)
            .filter_by(sku_id=sku_id, node_id="DELHI")
            .first()
        )

        print("Reservation status:", reservation.status)
        print("Available:", inventory.available)
        print("Reserved:", inventory.reserved)
        print("Sold:", inventory.sold)

        assert inventory.available == 100
        assert inventory.reserved == 0
        assert inventory.sold == 0

        assert (
            inventory.available
            + inventory.reserved
            + inventory.sold
            == inventory.initial_quantity
        )

        print("PASS: Expiry and duplicate protection verified!")

    finally:
        db.close()


if __name__ == "__main__":
    test_expiry()
