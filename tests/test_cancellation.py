
from app.core.database import SessionLocal
from app.models.reservation import Reservation
from app.models.inventory import Inventory
from app.services.reservation_service import reserve_inventory
from app.services.checkout_service import cancel_reservation


def test_cancellation():
    db = SessionLocal()

    try:
        # Create a fresh reservation.
        result = reserve_inventory(
            db=db,
            sku_id="LAPTOP001",
            node_id="DELHI",
            quantity=3
        )

        if result is None:
            print("Reservation failed!")
            return

        reservation_id = result["reservation_id"]

        # Cancel the reservation.
        cancellation = cancel_reservation(db, reservation_id)

        print("Cancellation result:", cancellation)

        # Read updated inventory.
        inventory = db.query(Inventory).filter_by(
            sku_id="LAPTOP001",
            node_id="DELHI"
        ).first()

        reservation = db.query(Reservation).filter_by(
            reservation_id=reservation_id
        ).first()

        print("Available:", inventory.available)
        print("Reserved:", inventory.reserved)
        print("Sold:", inventory.sold)
        print("Status:", reservation.status)

        assert reservation.status == "CANCELLED"
        assert inventory.available + inventory.reserved + inventory.sold == inventory.initial_quantity

        print("PASS: Reservation cancelled successfully!")

    finally:
        db.close()


if __name__ == "__main__":
    test_cancellation()
