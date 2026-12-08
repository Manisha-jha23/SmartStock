
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models.inventory import Inventory


def reserve_inventory(
    db: Session,
    sku_id: str,
    node_id: str,
    quantity: int
):
    # Reject invalid quantities
    if quantity <= 0:
        raise ValueError("Quantity must be greater than zero")

    # Perform an atomic inventory update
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

    try:
        result = db.execute(statement).mappings().one_or_none()

        if result is None:
            db.rollback()
            return None

        db.commit()
        return dict(result)

    except Exception:
        db.rollback()
        raise
