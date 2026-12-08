
from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.inventory import Inventory
from app.models.reservation import Reservation


def release_expired_reservations(db: Session):
    released_count = 0

    try:
        # Find expired active reservations and lock them.
        statement = (
            select(Reservation)
            .where(
                Reservation.status == "ACTIVE",
                Reservation.expires_at <= datetime.now(timezone.utc)
            )
            .order_by(Reservation.expires_at)
            .with_for_update(skip_locked=True)
        )

        reservations = db.execute(statement).scalars().all()

        for reservation in reservations:

            # Restore inventory for this reservation.
            inventory_update = (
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

            result = db.execute(inventory_update)

            if result.rowcount != 1:
                raise RuntimeError(
                    f"Could not release reservation {reservation.reservation_id}"
                )

            # Mark the reservation as expired.
            reservation.status = "EXPIRED"

            released_count += 1

        db.commit()

        return released_count

    except Exception:
        db.rollback()
        raise


if __name__ == "__main__":
    from app.core.database import SessionLocal

    db = SessionLocal()

    try:
        count = release_expired_reservations(db)
        print(f"Expired reservations released: {count}")
    finally:
        db.close()
