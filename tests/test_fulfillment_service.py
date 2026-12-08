
import pytest

from app.core.database import SessionLocal
from app.models.inventory import Inventory
from app.models.reservation import Reservation
from app.models.checkout import Checkout

from app.services.order_service import place_order


def test_order_success_and_idempotency():
    db = SessionLocal()
    sku_id = "ORDER_TEST001"
    idempotency_key = "ORDER-TEST-001"

    try:
        # Clean previous test data.
        old_checkout = db.query(Checkout).filter(
            Checkout.idempotency_key == idempotency_key
        ).first()

        if old_checkout:
            db.delete(old_checkout)
            db.commit()

        old_reservations = db.query(Reservation).filter(
            Reservation.sku_id == sku_id
        ).all()

        for reservation in old_reservations:
            db.delete(reservation)

        db.flush()

        db.query(Inventory).filter(
            Inventory.sku_id == sku_id
        ).delete(synchronize_session=False)

        db.commit()

        # Create inventory.
        db.add(
            Inventory(
                sku_id=sku_id,
                node_id="DELHI",
                initial_quantity=100,
                available=100,
                reserved=0,
                sold=0,
                safety_stock=10,
            )
        )
        db.commit()

        distances = {
            ("HYDERABAD", "DELHI"): 15
        }

        # Force payment approval.
        import app.services.payment_service as payment_service

        original_random = payment_service.random.random
        payment_service.random.random = lambda: 0.5

        try:
            result = place_order(
                db=db,
                sku_id=sku_id,
                quantity=20,
                destination="HYDERABAD",
                distances=distances,
                amount=2000,
                idempotency_key=idempotency_key,
            )

            assert result["order_status"] == "SUCCESS"

            inventory = db.query(Inventory).filter_by(
                sku_id=sku_id,
                node_id="DELHI"
            ).first()

            assert inventory.available == 80
            assert inventory.reserved == 0
            assert inventory.sold == 20

            reservation_count_before = db.query(
                Reservation
            ).filter_by(sku_id=sku_id).count()

            # Replay the exact same order.
            repeated_result = place_order(
                db=db,
                sku_id=sku_id,
                quantity=20,
                destination="HYDERABAD",
                distances=distances,
                amount=2000,
                idempotency_key=idempotency_key,
            )

            reservation_count_after = db.query(
                Reservation
            ).filter_by(sku_id=sku_id).count()

            assert reservation_count_after == reservation_count_before
            assert repeated_result["checkout_id"] == result["checkout_id"]

        finally:
            payment_service.random.random = original_random

    finally:
        db.close()


def test_order_rejects_changed_request_with_same_key():
    db = SessionLocal()
    sku_id = "ORDER_TEST002"
    idempotency_key = "ORDER-TEST-002"

    try:
        old_checkout = db.query(Checkout).filter(
            Checkout.idempotency_key == idempotency_key
        ).first()

        if old_checkout:
            db.delete(old_checkout)
            db.commit()

        old_reservations = db.query(Reservation).filter(
            Reservation.sku_id == sku_id
        ).all()

        for reservation in old_reservations:
            db.delete(reservation)

        db.flush()

        db.query(Inventory).filter(
            Inventory.sku_id == sku_id
        ).delete(synchronize_session=False)

        db.commit()

        db.add(
            Inventory(
                sku_id=sku_id,
                node_id="DELHI",
                initial_quantity=100,
                available=100,
                reserved=0,
                sold=0,
                safety_stock=10,
            )
        )
        db.commit()

        distances = {
            ("HYDERABAD", "DELHI"): 15
        }

        import app.services.payment_service as payment_service

        original_random = payment_service.random.random
        payment_service.random.random = lambda: 0.5

        try:
            place_order(
                db=db,
                sku_id=sku_id,
                quantity=20,
                destination="HYDERABAD",
                distances=distances,
                amount=2000,
                idempotency_key=idempotency_key,
            )

            with pytest.raises(ValueError):
                place_order(
                    db=db,
                    sku_id=sku_id,
                    quantity=25,
                    destination="HYDERABAD",
                    distances=distances,
                    amount=2500,
                    idempotency_key=idempotency_key,
                )

        finally:
            payment_service.random.random = original_random

    finally:
        db.close()
