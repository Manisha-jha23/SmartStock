
import uuid

from app.core.database import SessionLocal
from app.models.inventory import Inventory
from app.models.reservation import Reservation
from app.services.reservation_service import reserve_inventory
from app.services.checkout_saga import execute_checkout
from app.services import payment_service


def create_test_reservation(db):
    reservation = reserve_inventory(
        db=db,
        sku_id="LAPTOP001",
        node_id="DELHI",
        quantity=2
    )

    assert reservation is not None

    return reservation["reservation_id"]


def fake_payment(status):
    # Updated signature: db, amount, idempotency_key
    def process_payment(db, amount, idempotency_key):
        return {
            "payment_id": "PAY-" + idempotency_key,
            "amount": amount,
            "status": status
        }

    return process_payment


def test_approved_payment(monkeypatch):
    db = SessionLocal()

    try:
        reservation_id = create_test_reservation(db)
        key = str(uuid.uuid4())

        monkeypatch.setattr(
            payment_service,
            "process_payment",
            fake_payment("APPROVED")
        )

        result = execute_checkout(db, reservation_id, 2000, key)

        assert result["checkout_status"] == "SUCCESS"

        reservation = db.query(Reservation).filter_by(
            reservation_id=reservation_id
        ).first()

        assert reservation.status == "CONFIRMED"

        inventory = db.query(Inventory).filter_by(
            sku_id="LAPTOP001",
            node_id="DELHI"
        ).first()

        assert (
            inventory.available
            + inventory.reserved
            + inventory.sold
            == inventory.initial_quantity
        )

        print("PASS: Approved payment confirmed reservation!")

    finally:
        db.close()


def test_declined_payment(monkeypatch):
    db = SessionLocal()

    try:
        reservation_id = create_test_reservation(db)
        key = str(uuid.uuid4())

        monkeypatch.setattr(
            payment_service,
            "process_payment",
            fake_payment("DECLINED")
        )

        result = execute_checkout(db, reservation_id, 2000, key)

        assert result["checkout_status"] == "FAILED"

        reservation = db.query(Reservation).filter_by(
            reservation_id=reservation_id
        ).first()

        assert reservation.status == "CANCELLED"

        print("PASS: Declined payment released reserved inventory!")

    finally:
        db.close()


def test_unknown_payment(monkeypatch):
    db = SessionLocal()

    try:
        reservation_id = create_test_reservation(db)
        key = str(uuid.uuid4())

        monkeypatch.setattr(
            payment_service,
            "process_payment",
            fake_payment("UNKNOWN")
        )

        result = execute_checkout(db, reservation_id, 2000, key)

        assert result["checkout_status"] == "PAYMENT_UNKNOWN"

        reservation = db.query(Reservation).filter_by(
            reservation_id=reservation_id
        ).first()

        assert reservation.status == "ACTIVE"

        print("PASS: Unknown payment kept reservation active!")

    finally:
        db.close()


def test_duplicate_checkout_does_not_process_payment_again(monkeypatch):
    db = SessionLocal()

    try:
        reservation_id = create_test_reservation(db)
        key = str(uuid.uuid4())

        payment_call_count = 0

        # Updated signature: db, amount, idempotency_key
        def counted_payment(db, amount, idempotency_key):
            nonlocal payment_call_count
            payment_call_count += 1

            return {
                "payment_id": "PAY-" + idempotency_key,
                "amount": amount,
                "status": "APPROVED"
            }

        monkeypatch.setattr(
            payment_service,
            "process_payment",
            counted_payment
        )

        first_result = execute_checkout(
            db, reservation_id, 2000, key
        )

        second_result = execute_checkout(
            db, reservation_id, 2000, key
        )

        assert first_result == second_result
        assert payment_call_count == 1

        print("Payment calls:", payment_call_count)
        print("PASS: Duplicate checkout did not process payment again!")

    finally:
        db.close()
