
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
    reservation_id: str = None,
    amount: float = None,
    reservation_ids: list = None,
    request_data: dict = None
):
    if not idempotency_key:
        raise ValueError("Idempotency key is required")

    if amount is None or amount <= 0:
        raise ValueError("Amount must be greater than zero")

    if reservation_ids is None:
        if not reservation_id:
            raise ValueError("Reservation ID is required")

        reservation_ids = [reservation_id]

    if not reservation_ids:
        raise ValueError("At least one reservation is required")

    if any(not item for item in reservation_ids):
        raise ValueError("Invalid reservation ID")

    if len(set(reservation_ids)) != len(reservation_ids):
        raise ValueError("Duplicate reservation IDs are not allowed")

    primary_reservation_id = reservation_ids[0]

    if reservation_id and reservation_id != primary_reservation_id:
        raise ValueError("Reservation ID does not match reservation list")

    existing = get_existing_checkout(db, idempotency_key)

    if existing:
        existing_ids = existing.reservation_ids or [
            existing.reservation_id
        ]

        if (
            existing_ids != reservation_ids
            or float(existing.amount) != float(amount)
            or existing.request_data != request_data
        ):
            raise ValueError(
                "Idempotency key reused with different checkout details"
            )

        return existing, False

    checkout = Checkout(
        idempotency_key=idempotency_key,
        reservation_id=primary_reservation_id,
        reservation_ids=reservation_ids,
        amount=amount,
        status="PENDING",
        request_data=request_data
    )

    try:
        db.add(checkout)
        db.commit()
        db.refresh(checkout)

        return checkout, True

    except IntegrityError:
        db.rollback()

        existing = get_existing_checkout(db, idempotency_key)

        if existing:
            existing_ids = existing.reservation_ids or [
                existing.reservation_id
            ]

            if (
                existing_ids != reservation_ids
                or float(existing.amount) != float(amount)
                or existing.request_data != request_data
            ):
                raise ValueError(
                    "Idempotency key reused with different checkout details"
                )

            return existing, False

        raise
