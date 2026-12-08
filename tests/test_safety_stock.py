
from app.core.database import SessionLocal
from app.models.inventory import Inventory
from app.models.reservation import Reservation
from app.services.reservation_service import reserve_inventory


def test_safety_stock():
    db = SessionLocal()

    try:
        # Clean up data from previous runs.
        db.query(Reservation).filter_by(
            sku_id="SAFETYTEST001",
            node_id="DELHI",
            status="ACTIVE"
        ).update(
            {"status": "CANCELLED"},
            synchronize_session=False
        )

        db.query(Inventory).filter_by(
            sku_id="SAFETYTEST001",
            node_id="DELHI"
        ).delete(synchronize_session=False)

        # Create inventory with 95 available units.
        item = Inventory(
            sku_id="SAFETYTEST001",
            node_id="DELHI",
            initial_quantity=95,
            available=95,
            reserved=0,
            sold=0,
            safety_stock=10
        )

        db.add(item)
        db.commit()

        # Attempt to reserve 86 units.
        result = reserve_inventory(
            db=db,
            sku_id="SAFETYTEST001",
            node_id="DELHI",
            quantity=86
        )

        # 95 - 86 = 9, which is below safety stock of 10.
        assert result is None

        # Verify inventory remains unchanged.
        item = db.query(Inventory).filter_by(
            sku_id="SAFETYTEST001",
            node_id="DELHI"
        ).one()

        assert item.available == 95
        assert item.reserved == 0
        assert item.available >= item.safety_stock
        assert (
            item.available + item.reserved + item.sold
            == item.initial_quantity
        )

        print("PASS: Reservation rejected to protect safety stock!")

    finally:
        db.close()


if __name__ == "__main__":
    test_safety_stock()
