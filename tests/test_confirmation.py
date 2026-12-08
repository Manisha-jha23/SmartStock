
from app.core.database import SessionLocal
from app.models.reservation import Reservation
from app.models.inventory import Inventory
from app.services.reservation_service import reserve_inventory
from app.services.checkout_service import confirm_reservation


def test_confirmation():
    db = SessionLocal()

    try:
        # Create a fresh reservation.
        result = reserve_inventory(
            db=db,
            sku_id="LAPTOP001",
            node_id="DELHI",
            quantity=2
        )

        if result is None:
            print("Reservation failed!")
            return

        reservation_id = result["reservation_id"]

        # Confirm the reservation.
        confirmation = confirm_reservation(db, reservation_id)

        print("Confirmation result:", confirmation)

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

        assert reservation.status == "CONFIRMED"
        assert inventory.available + inventory.reserved + inventory.sold == inventory.initial_quantity

        print("PASS: Reservation confirmed successfully!")

    finally:
        db.close()


if __name__ == "__main__":
    test_confirmation()
