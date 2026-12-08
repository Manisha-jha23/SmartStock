
import random
import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.payment_attempt import PaymentAttempt


def process_payment(
    db: Session,
    amount: float,
    idempotency_key: str
):
    if amount <= 0:
        raise ValueError("Payment amount must be greater than zero")

    if not idempotency_key:
        raise ValueError("Payment idempotency key is required")

    # STEP 1: Check whether this payment already exists.
    existing = (
        db.query(PaymentAttempt)
        .filter(
            PaymentAttempt.idempotency_key == idempotency_key
        )
        .first()
    )

    if existing:
        if float(existing.amount) != float(amount):
            raise ValueError(
                "Payment key reused with a different amount"
            )

        return existing.provider_response

    # STEP 2: Simulate payment provider outcome.
    outcome = random.random()
    # outcome = 0.17
    if outcome < 0.15:
        status = "DECLINED"
    elif outcome < 0.20:
        status = "UNKNOWN"
    else:
        status = "APPROVED"

    # STEP 3: Generate payment result.
    payment_id = str(uuid.uuid4())

    payment_result = {
        "payment_id": payment_id,
        "amount": float(amount),
        "status": status
    }

    # STEP 4: Save payment result in PostgreSQL.
    payment_attempt = PaymentAttempt(
        payment_id=payment_id,
        idempotency_key=idempotency_key,
        amount=amount,
        status=status,
        provider_response=payment_result
    )

    try:
        db.add(payment_attempt)
        db.commit()
        db.refresh(payment_attempt)

        return payment_attempt.provider_response

    except IntegrityError:
        # Another request may have inserted the same key.
        db.rollback()

        existing = (
            db.query(PaymentAttempt)
            .filter(
                PaymentAttempt.idempotency_key == idempotency_key
            )
            .first()
        )

        if existing:
            if float(existing.amount) != float(amount):
                raise ValueError(
                    "Payment key reused with a different amount"
                )

            return existing.provider_response

        raise
