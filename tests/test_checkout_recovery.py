
import uuid

from app.core.database import SessionLocal
from app.models.checkout import Checkout
from app.models.inventory import Inventory
from app.models.reservation import Reservation

from app.services.reservation_service import reserve_inventory
from app.services.idempotency_service import create_checkout
from app.services.payment_service import process_payment
from app.services.recovery_service import recover_checkout


def test_recover_approved_payment():
    db = SessionLocal()

    try:
        # STEP 1: Create a reservation.
        reservation_result = reserve_inventory(
            db=db,
            sku_id="LAPTOP001",
            node_id="DELHI",
            quantity=2
        )

        assert reservation_result is not None

        reservation_id = reservation_result["reservation_id"]

        # STEP 2: Create a checkout.
        key = "RECOVERY-" + str(uuid.uuid4())

        checkout, created = create_checkout(
            db=db,
            idempotency_key=key,
            reservation_id=reservation_id,
            amount=2000
        )

        assert created is True
        checkout_id = checkout.checkout_id

        # STEP 3: Persist an approved payment.
        payment = process_payment(
            db=db,
            amount=2000,
            idempotency_key=checkout_id
        )

        assert payment["status"] == "APPROVED"

        # STEP 4: Simulate a crash.
        # Payment exists, but checkout is still PENDING.
        db.expire_all()

        checkout = (
            db.query(Checkout)
            .filter_by(checkout_id=checkout_id)
            .first()
        )

        reservation = (
            db.query(Reservation)
            .filter_by(reservation_id=reservation_id)
            .first()
        )

        assert checkout.status == "PENDING"
        assert reservation.status == "ACTIVE"

        print("Simulated crash state:")
        print("Payment:", payment["status"])
        print("Checkout:", checkout.status)
        print("Reservation:", reservation.status)

        # STEP 5: Run recovery for the first time.
        result = recover_checkout(
            db=db,
            checkout_id=checkout_id
        )

        print("First recovery:", result)

        # Record sold quantity after first recovery.
        db.expire_all()

        inventory = (
            db.query(Inventory)
            .filter_by(sku_id="LAPTOP001", node_id="DELHI")
            .first()
        )

        sold_after_first_recovery = inventory.sold

        # STEP 6: Run recovery again.
        second_result = recover_checkout(
            db=db,
            checkout_id=checkout_id
        )

        print("Second recovery:", second_result)

        db.expire_all()

        # Reload all database records.
        checkout = (
            db.query(Checkout)
            .filter_by(checkout_id=checkout_id)
            .first()
        )

        reservation = (
            db.query(Reservation)
            .filter_by(reservation_id=reservation_id)
            .first()
        )

        inventory = (
            db.query(Inventory)
            .filter_by(sku_id="LAPTOP001", node_id="DELHI")
            .first()
        )

        # STEP 7: Verify duplicate recovery protection.
        assert second_result == result

        assert inventory.sold == sold_after_first_recovery

        assert checkout.status == "SUCCESS"
        assert reservation.status == "CONFIRMED"

        assert (
            inventory.available
            + inventory.reserved
            + inventory.sold
            == inventory.initial_quantity
        )

        print("PASS: Repeated recovery did not sell inventory twice!")

        print("Checkout:", checkout.status)
        print("Reservation:", reservation.status)
        print("Available:", inventory.available)
        print("Reserved:", inventory.reserved)
        print("Sold:", inventory.sold)

        print("PASS: Interrupted checkout recovered successfully!")

    finally:
        db.close()


if __name__ == "__main__":
    test_recover_approved_payment()
