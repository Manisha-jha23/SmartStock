\
import uuid
import pytest

from app.core.database import SessionLocal
from app.models.inventory import Inventory
from app.services.reservation_service import reserve_inventory
from app.services.idempotency_service import create_checkout


def test_idempotency():
    db = SessionLocal()

    try:
        # Create unique inventory for this test.
        sku_id = "IDEMPOTENCY-" + uuid.uuid4().hex[:12]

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

        idempotency_key = f"ORDER-{uuid.uuid4()}"

        # STEP 1: Create reservation.
        reservation = reserve_inventory(
            db=db,
            sku_id=sku_id,
            node_id="DELHI",
            quantity=2
        )

        assert reservation is not None, "Reservation creation failed!"

        reservation_id = reservation["reservation_id"]

        # STEP 2: First checkout request.
        first, created_first = create_checkout(
            db=db,
            idempotency_key=idempotency_key,
            reservation_id=reservation_id,
            amount=2000
        )

        # STEP 3: Repeat the exact same request.
        second, created_second = create_checkout(
            db=db,
            idempotency_key=idempotency_key,
            reservation_id=reservation_id,
            amount=2000
        )

        # STEP 4: Verify duplicate request protection.
        assert first.checkout_id == second.checkout_id
        assert created_first is True
        assert created_second is False

        print("PASS: Duplicate checkout request prevented!")

        # STEP 5: Same key with a different amount.
        with pytest.raises(ValueError):
            create_checkout(
                db=db,
                idempotency_key=idempotency_key,
                reservation_id=reservation_id,
                amount=3000
            )

        print("PASS: Different amount rejected!")

        # STEP 6: Same key with a different reservation.
        with pytest.raises(ValueError):
            create_checkout(
                db=db,
                idempotency_key=idempotency_key,
                reservation_id="different-reservation-id",
                amount=2000
            )

        print("PASS: Different reservation rejected!")
        print("ALL IDEMPOTENCY TESTS PASSED!")

    finally:
        db.close()


if __name__ == "__main__":
    test_idempotency()
