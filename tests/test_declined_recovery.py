
import uuid

from app.core.database import SessionLocal
from app.models.checkout import Checkout
from app.models.inventory import Inventory
from app.models.reservation import Reservation

from app.services.reservation_service import reserve_inventory
from app.services.idempotency_service import create_checkout
from app.services.payment_service import process_payment
from app.services.recovery_service import recover_checkout


def test_recover_declined_payment():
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

        # STEP 2: Create checkout.
        key = "DECLINED-RECOVERY-" + str(uuid.uuid4())

        checkout, created = create_checkout(
            db=db,
            idempotency_key=key,
            reservation_id=reservation_id,
            amount=2000
        )

        assert created is True
        checkout_id = checkout.checkout_id

        # STEP 3: Simulate a declined payment.
        # Force the payment outcome to DECLINED.
        payment = {
            "payment_id": str(uuid.uuid4()),
            "amount": 2000.0,
            "status": "DECLINED"
        }

        from app.models.payment_attempt import PaymentAttempt

        attempt = PaymentAttempt(
            payment_id=payment["payment_id"],
            idempotency_key=checkout_id,
            amount=2000,
            status="DECLINED",
            provider_response=payment
        )

        db.add(attempt)
        db.commit()

        # STEP 4: Simulate a crash.
        # Payment is declined, but checkout is still PENDING.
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

        # STEP 5: Run recovery.
        result = recover_checkout(
            db=db,
            checkout_id=checkout_id
        )

        print("First recovery:", result)

        assert result["checkout_status"] == "FAILED"

        # Record inventory after first recovery.
        db.expire_all()

        inventory = (
            db.query(Inventory)
            .filter_by(
                sku_id="LAPTOP001",
                node_id="DELHI"
            )
            .first()
        )

        available_after_first = inventory.available

        # STEP 6: Run recovery again.
        second_result = recover_checkout(
            db=db,
            checkout_id=checkout_id
        )

        print("Second recovery:", second_result)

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

        inventory = (
            db.query(Inventory)
            .filter_by(
                sku_id="LAPTOP001",
                node_id="DELHI"
            )
            .first()
        )

        # STEP 7: Verify compensation.
        assert second_result == result
        assert inventory.available == available_after_first

        assert checkout.status == "FAILED"
        assert reservation.status == "CANCELLED"

        assert (
            inventory.available
            + inventory.reserved
            + inventory.sold
            == inventory.initial_quantity
        )

        print("Checkout:", checkout.status)
        print("Reservation:", reservation.status)
        print("Available:", inventory.available)
        print("Reserved:", inventory.reserved)
        print("Sold:", inventory.sold)

        print("PASS: Declined payment recovery succeeded!")
        print("PASS: Inventory was not released twice!")

    finally:
        db.close()


if __name__ == "__main__":
    test_recover_declined_payment()
