
import uuid

from app.core.database import SessionLocal
from app.models.checkout import Checkout
from app.models.inventory import Inventory
from app.models.reservation import Reservation
from app.models.payment_attempt import PaymentAttempt

from app.services.reservation_service import reserve_inventory
from app.services.idempotency_service import create_checkout
from app.services.recovery_service import recover_checkout


def test_recover_declined_payment():
    db = SessionLocal()

    try:
        # Create unique inventory for this test.
        sku_id = "DECLINED-" + uuid.uuid4().hex[:12]

        inventory_record = Inventory(
            sku_id=sku_id,
            node_id="DELHI",
            initial_quantity=100,
            available=100,
            reserved=0,
            sold=0,
            safety_stock=10
        )

        db.add(inventory_record)
        db.commit()

        # STEP 1: Create reservation.
        reservation_result = reserve_inventory(
            db=db,
            sku_id=sku_id,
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

        # STEP 3: Persist a declined payment.
        payment = {
            "payment_id": str(uuid.uuid4()),
            "amount": 2000.0,
            "status": "DECLINED"
        }

        attempt = PaymentAttempt(
            payment_id=payment["payment_id"],
            idempotency_key=checkout_id,
            amount=2000,
            status="DECLINED",
            provider_response=payment
        )

        db.add(attempt)
        db.commit()

        # STEP 4: Simulate crash.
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

        # STEP 5: Recover checkout.
        result = recover_checkout(
            db=db,
            checkout_id=checkout_id
        )

        assert result["checkout_status"] == "FAILED"

        db.expire_all()

        inventory = (
            db.query(Inventory)
            .filter_by(sku_id=sku_id, node_id="DELHI")
            .first()
        )

        available_after_first = inventory.available

        # STEP 6: Run recovery again.
        second_result = recover_checkout(
            db=db,
            checkout_id=checkout_id
        )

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
            .filter_by(sku_id=sku_id, node_id="DELHI")
            .first()
        )

        # STEP 7: Verify compensation and idempotency.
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

        print("PASS: Declined payment recovery succeeded!")
        print("PASS: Inventory was not released twice!")

    finally:
        db.close()


if __name__ == "__main__":
    test_recover_declined_payment()
