
import uuid

from app.core.database import SessionLocal
from app.services.payment_service import process_payment


def test_payment():
    db = SessionLocal()

    approved = 0
    declined = 0
    unknown = 0

    total_requests = 100

    try:
        for i in range(total_requests):

            result = process_payment(
                db=db,
                amount=1000,
                idempotency_key="TEST-PAYMENT-" + str(uuid.uuid4())
            )

            if result["status"] == "APPROVED":
                approved += 1

            elif result["status"] == "DECLINED":
                declined += 1

            elif result["status"] == "UNKNOWN":
                unknown += 1

            else:
                raise AssertionError("Unexpected payment status")

        print("Total requests:", total_requests)
        print("Approved:", approved)
        print("Declined:", declined)
        print("Unknown:", unknown)

        assert approved + declined + unknown == total_requests

        print("PASS: All payment outcomes handled correctly!")

    finally:
        db.close()


if __name__ == "__main__":
    test_payment()
