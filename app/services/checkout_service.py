
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models.inventory import Inventory
from app.models.reservation import Reservation


def confirm_reservation_in_transaction(
    db: Session,
    reservation_id: str
):
    """
    Confirm a reservation without committing.
    The caller controls the transaction.
    """

    reservation = (
        db.query(Reservation)
        .filter(Reservation.reservation_id == reservation_id)
        .with_for_update()
        .first()
    )

    if reservation is None:
        raise ValueError("Reservation not found")

    # Retry safety.
    if reservation.status == "CONFIRMED":
        return {
            "reservation_id": reservation.reservation_id,
            "status": reservation.status,
            "quantity": reservation.quantity
        }

    if reservation.status != "ACTIVE":
        raise ValueError(
            f"Cannot confirm reservation with status {reservation.status}"
        )

    result = db.execute(
        update(Inventory)
        .where(
            Inventory.sku_id == reservation.sku_id,
            Inventory.node_id == reservation.node_id,
            Inventory.reserved >= reservation.quantity
        )
        .values(
            reserved=Inventory.reserved - reservation.quantity,
            sold=Inventory.sold + reservation.quantity
        )
    )

    if result.rowcount != 1:
        raise RuntimeError("Inventory confirmation failed")

    reservation.status = "CONFIRMED"

    return {
        "reservation_id": reservation.reservation_id,
        "status": reservation.status,
        "quantity": reservation.quantity
    }


def cancel_reservation_in_transaction(
    db: Session,
    reservation_id: str
):
    """
    Cancel a reservation without committing.
    The caller controls the transaction.
    """

    reservation = (
        db.query(Reservation)
        .filter(Reservation.reservation_id == reservation_id)
        .with_for_update()
        .first()
    )

    if reservation is None:
        raise ValueError("Reservation not found")

    # Retry safety.
    if reservation.status == "CANCELLED":
        return {
            "reservation_id": reservation.reservation_id,
            "status": reservation.status,
            "quantity": reservation.quantity
        }

    if reservation.status != "ACTIVE":
        raise ValueError(
            f"Cannot cancel reservation with status {reservation.status}"
        )

    result = db.execute(
        update(Inventory)
        .where(
            Inventory.sku_id == reservation.sku_id,
            Inventory.node_id == reservation.node_id,
            Inventory.reserved >= reservation.quantity
        )
        .values(
            available=Inventory.available + reservation.quantity,
            reserved=Inventory.reserved - reservation.quantity
        )
    )

    if result.rowcount != 1:
        raise RuntimeError("Inventory cancellation failed")

    reservation.status = "CANCELLED"

    return {
        "reservation_id": reservation.reservation_id,
        "status": reservation.status,
        "quantity": reservation.quantity
    }


# Existing public functions remain compatible with your tests.

def confirm_reservation(db: Session, reservation_id: str):
    try:
        result = confirm_reservation_in_transaction(
            db, reservation_id
        )
        db.commit()
        return result

    except Exception:
        db.rollback()
        raise


def cancel_reservation(db: Session, reservation_id: str):
    try:
        result = cancel_reservation_in_transaction(
            db, reservation_id
        )
        db.commit()
        return result

    except Exception:
        db.rollback()
        raise

def confirm_multiple_reservations_in_transaction(
    db: Session,
    reservation_ids: list
):
    """Confirm multiple reservations in one transaction."""

    results = []

    for reservation_id in sorted(reservation_ids):
        result = confirm_reservation_in_transaction(
            db=db,
            reservation_id=reservation_id
        )
        results.append(result)

    return results


def cancel_multiple_reservations_in_transaction(
    db: Session,
    reservation_ids: list
):
    """Cancel multiple reservations in one transaction."""

    results = []

    for reservation_id in sorted(reservation_ids):
        result = cancel_reservation_in_transaction(
            db=db,
            reservation_id=reservation_id
        )
        results.append(result)

    return results
