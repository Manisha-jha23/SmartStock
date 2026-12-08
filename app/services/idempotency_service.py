
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.checkout import Checkout


def get_existing_checkout(db: Session, idempotency_key: str):
    return (
        db.query(Checkout)
        .filter(
            Checkout.idempotency_key == idempotency_key
        )
        .first()
    )


def create_checkout(
    db: Session,
    idempotency_key: str,
    reservation_id: str,
    amount: float
):
    if not idempotency_key:
        raise ValueError("Idempotency key is required")

    if amount <= 0:
        raise ValueError("Amount must be greater than zero")

    existing = get_existing_checkout(db, idempotency_key)

    if existing:
        if (
            existing.reservation_id != reservation_id
            or float(existing.amount) != float(amount)
        ):
            raise ValueError(
                "Idempotency key reused with different checkout details"
            )

        return existing, False

    checkout = Checkout(
        idempotency_key=idempotency_key,
        reservation_id=reservation_id,
        amount=amount,
        status="PENDING"
    )

    try:
        db.add(checkout)
        db.commit()
        db.refresh(checkout)

        return checkout, True

    except IntegrityError:
        db.rollback()

        # Another request may have inserted the same key.
        existing = get_existing_checkout(db, idempotency_key)

        if existing:
            if (
                existing.reservation_id != reservation_id
                or float(existing.amount) != float(amount)
            ):
                raise ValueError(
                    "Idempotency key reused with different checkout details"
                )

            return existing, False

        raise
