
import pytest

from app.core.database import SessionLocal
from app.models.inventory import Inventory
from app.models.reservation import Reservation
from app.models.checkout import Checkout
from app.services.order_service import place_order
import app.services.payment_service as payment_service


def clean_test_data(db, sku_id, idempotency_key):
    checkout = db.query(Checkout).filter_by(
        idempotency_key=idempotency_key
    ).first()

    if checkout:
        db.delete(checkout)
        db.commit()

    reservations = db.query(Reservation).filter_by(
        sku_id=sku_id
    ).all()

    for reservation in reservations:
        db.delete(reservation)

    db.flush()

    db.query(Inventory).filter_by(
        sku_id=sku_id
    ).delete(synchronize_session=False)

    db.commit()


def create_test_inventory(db, sku_id):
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


def test_order_success_and_idempotency():
    db = SessionLocal()
    sku_id = "ORDER_TEST001"
    key = "ORDER-TEST-001"

    original_random = payment_service.random.random

    try:
        clean_test_data(db, sku_id, key)
        create_test_inventory(db, sku_id)

        payment_service.random.random = lambda: 0.5

        distances = {
            ("HYDERABAD", "DELHI"): 15
        }

        result = place_order(
            db=db,
            sku_id=sku_id,
            quantity=20,
            destination="HYDERABAD",
            distances=distances,
            amount=2000,
            idempotency_key=key,
        )

        assert result["order_status"] == "SUCCESS"

        inventory = db.query(Inventory).filter_by(
            sku_id=sku_id,
            node_id="DELHI"
        ).first()

        assert inventory.available == 80
        assert inventory.reserved == 0
        assert inventory.sold == 20

        count_before = db.query(Reservation).filter_by(
            sku_id=sku_id
        ).count()

        repeated = place_order(
            db=db,
            sku_id=sku_id,
            quantity=20,
            destination="HYDERABAD",
            distances=distances,
            amount=2000,
            idempotency_key=key,
        )

        count_after = db.query(Reservation).filter_by(
            sku_id=sku_id
        ).count()

        assert count_after == count_before
        assert repeated["checkout_id"] == result["checkout_id"]

    finally:
        payment_service.random.random = original_random
        db.close()


def test_order_rejects_changed_request_with_same_key():
    db = SessionLocal()
    sku_id = "ORDER_TEST002"
    key = "ORDER-TEST-002"

    original_random = payment_service.random.random

    try:
        clean_test_data(db, sku_id, key)
        create_test_inventory(db, sku_id)

        payment_service.random.random = lambda: 0.5

        distances = {
            ("HYDERABAD", "DELHI"): 15
        }

        place_order(
            db=db,
            sku_id=sku_id,
            quantity=20,
            destination="HYDERABAD",
            distances=distances,
            amount=2000,
            idempotency_key=key,
        )

        with pytest.raises(ValueError):
            place_order(
                db=db,
                sku_id=sku_id,
                quantity=25,
                destination="HYDERABAD",
                distances=distances,
                amount=2500,
                idempotency_key=key,
            )

    finally:
        payment_service.random.random = original_random
        db.close()
