

import uuid

from app.core.database import SessionLocal
from app.services.payment_service import process_payment


def test_payment_idempotency():
    key = "PAYMENT-" + str(uuid.uuid4())

    db = SessionLocal()

    try:
        first_payment = process_payment(
            db=db,
            amount=2000,
            idempotency_key=key
        )

        print("First payment:", first_payment)

    finally:
        db.close()

    db = SessionLocal()

    try:
        second_payment = process_payment(
            db=db,
            amount=2000,
            idempotency_key=key
        )

        assert first_payment == second_payment

        print("PASS: Duplicate payment prevented!")

    finally:
        db.close()

    # Test reuse of the same key with a different amount.
    db = SessionLocal()

    try:
        try:
            process_payment(
                db=db,
                amount=5000,
                idempotency_key=key
            )

            assert False, "Expected ValueError was not raised!"

        except ValueError as error:
            assert str(error) == (
                "Payment key reused with a different amount"
            )

            print("PASS: Different amount rejected!")

    finally:
        db.close()


if __name__ == "__main__":
    test_payment_idempotency()
