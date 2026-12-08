
from datetime import datetime, timedelta, timezone

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models.inventory import Inventory
from app.models.reservation import Reservation


def reserve_inventory(
    db: Session,
    sku_id: str,
    node_id: str,
    quantity: int
):
    if quantity <= 0:
        raise ValueError("Quantity must be greater than zero")

    try:
        # Atomically update inventory.
        statement = (
            update(Inventory)
            .where(
                Inventory.sku_id == sku_id,
                Inventory.node_id == node_id,
                Inventory.available - quantity >= Inventory.safety_stock
            )
            .values(
                available=Inventory.available - quantity,
                reserved=Inventory.reserved + quantity
            )
            .returning(
                Inventory.sku_id,
                Inventory.node_id,
                Inventory.available,
                Inventory.reserved,
                Inventory.sold,
                Inventory.initial_quantity
            )
        )

        result = db.execute(statement).mappings().one_or_none()

        if result is None:
            db.rollback()
            return None

        # Create a reservation with a five-minute expiry.
        reservation = Reservation(
            sku_id=sku_id,
            node_id=node_id,
            quantity=quantity,
            status="ACTIVE",
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=5)
        )

        db.add(reservation)

        # Commit inventory and reservation together.
        db.commit()
        db.refresh(reservation)

        return {
            "reservation_id": reservation.reservation_id,
            "sku_id": sku_id,
            "node_id": node_id,
            "quantity": quantity,
            "status": reservation.status,
            "expires_at": reservation.expires_at,
            "inventory": dict(result)
        }

    except Exception:
        db.rollback()
        raise

def reserve_allocations(
    db: Session,
    sku_id: str,
    allocations: list
):
    """
    Reserve inventory across multiple fulfillment nodes
    in one atomic database transaction.
    """

    if not allocations:
        raise ValueError("Allocations cannot be empty")

    # Validate quantities and prevent duplicate node entries.
    node_ids = set()

    for allocation in allocations:
        node_id = allocation["node_id"]
        quantity = allocation["quantity"]

        if quantity <= 0:
            raise ValueError("Quantity must be greater than zero")

        if node_id in node_ids:
            raise ValueError("Duplicate fulfillment node")

        node_ids.add(node_id)

    reservations = []

    try:
        # Consistent ordering helps reduce deadlock risk
        # when multiple checkouts reserve the same nodes.
        sorted_allocations = sorted(
            allocations,
            key=lambda item: item["node_id"]
        )

        for allocation in sorted_allocations:
            node_id = allocation["node_id"]
            quantity = allocation["quantity"]

            # Atomically check and update available inventory.
            statement = (
                update(Inventory)
                .where(
                    Inventory.sku_id == sku_id,
                    Inventory.node_id == node_id,
                    Inventory.available - quantity
                    >= Inventory.safety_stock
                )
                .values(
                    available=Inventory.available - quantity,
                    reserved=Inventory.reserved + quantity
                )
                .returning(
                    Inventory.sku_id,
                    Inventory.node_id,
                    Inventory.available,
                    Inventory.reserved,
                    Inventory.sold,
                    Inventory.initial_quantity
                )
            )

            result = db.execute(
                statement
            ).mappings().one_or_none()

            # If any node cannot fulfill its allocation,
            # roll back every earlier inventory update.
            if result is None:
                db.rollback()
                return None

            reservation = Reservation(
                sku_id=sku_id,
                node_id=node_id,
                quantity=quantity,
                status="ACTIVE",
                expires_at=datetime.now(timezone.utc)
                + timedelta(minutes=5)
            )

            db.add(reservation)

            reservations.append({
                "reservation": reservation,
                "inventory": dict(result)
            })

        # All nodes succeeded. Commit everything together.
        db.commit()

        response = []

        for item in reservations:
            reservation = item["reservation"]
            db.refresh(reservation)

            response.append({
                "reservation_id": reservation.reservation_id,
                "sku_id": sku_id,
                "node_id": reservation.node_id,
                "quantity": reservation.quantity,
                "status": reservation.status,
                "expires_at": reservation.expires_at,
                "inventory": item["inventory"]
            })

        return response

    except Exception:
        db.rollback()
        raise
