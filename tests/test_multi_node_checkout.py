
from app.core.database import SessionLocal
from app.models.inventory import Inventory
from app.models.reservation import Reservation

from app.services.reservation_service import reserve_allocations
from app.services.checkout_saga import execute_checkout


def test_multi_node_checkout_success(monkeypatch):

    db = SessionLocal()

    sku_id = "MULTICHECKOUT001"

    try:
        # STEP 1: Clean previous test data.
        old_reservations = (
            db.query(Reservation)
            .filter(Reservation.sku_id == sku_id)
            .all()
        )

        for reservation in old_reservations:
            db.delete(reservation)

        db.flush()

        db.query(Inventory).filter(
            Inventory.sku_id == sku_id
        ).delete(synchronize_session=False)

        db.commit()

        # STEP 2: Create inventory at two nodes.
        db.add_all([
            Inventory(
                sku_id=sku_id,
                node_id="DELHI",
                initial_quantity=40,
                available=40,
                reserved=0,
                sold=0,
                safety_stock=10
            ),
            Inventory(
                sku_id=sku_id,
                node_id="MUMBAI",
                initial_quantity=30,
                available=30,
                reserved=0,
                sold=0,
                safety_stock=10
            )
        ])

        db.commit()

        # STEP 3: Reserve stock from both nodes.
        reservations = reserve_allocations(
            db=db,
            sku_id=sku_id,
            allocations=[
                {"node_id": "DELHI", "quantity": 20},
                {"node_id": "MUMBAI", "quantity": 15}
            ]
        )

        assert reservations is not None
        assert len(reservations) == 2

        reservation_ids = [
            item["reservation_id"] for item in reservations
        ]

        # STEP 4: Force payment approval.
        monkeypatch.setattr(
            "app.services.payment_service.random.random",
            lambda: 0.5
        )

        # STEP 5: Execute checkout.
        result = execute_checkout(
            db=db,
            reservation_ids=reservation_ids,
            amount=3500,
            idempotency_key=f"MULTI-CHECKOUT-SUCCESS-{reservation_ids[0]}"
        )

        assert result["checkout_status"] == "SUCCESS"
        assert len(result["confirmations"]) == 2

        # STEP 6: Verify both inventory nodes.
        inventories = (
            db.query(Inventory)
            .filter(Inventory.sku_id == sku_id)
            .order_by(Inventory.node_id)
            .all()
        )

        for inventory in inventories:
            assert inventory.reserved == 0
            assert inventory.available + inventory.sold == (
                inventory.initial_quantity
            )

        assert sum(item.sold for item in inventories) == 35

        # STEP 7: Verify both reservations were confirmed.
        for reservation_id in reservation_ids:
            reservation = (
                db.query(Reservation)
                .filter(
                    Reservation.reservation_id == reservation_id
                )
                .first()
            )

            assert reservation.status == "CONFIRMED"

    finally:
        db.close()

def test_multi_node_checkout_declined(monkeypatch):

    db = SessionLocal()

    sku_id = "MULTICHECKOUT002"

    try:
        # STEP 1: Clean previous test data.
        old_reservations = (
            db.query(Reservation)
            .filter(Reservation.sku_id == sku_id)
            .all()
        )

        for reservation in old_reservations:
            db.delete(reservation)

        db.flush()

        db.query(Inventory).filter(
            Inventory.sku_id == sku_id
        ).delete(synchronize_session=False)

        db.commit()

        # STEP 2: Create inventory at two nodes.
        db.add_all([
            Inventory(
                sku_id=sku_id,
                node_id="DELHI",
                initial_quantity=40,
                available=40,
                reserved=0,
                sold=0,
                safety_stock=10
            ),
            Inventory(
                sku_id=sku_id,
                node_id="MUMBAI",
                initial_quantity=30,
                available=30,
                reserved=0,
                sold=0,
                safety_stock=10
            )
        ])

        db.commit()

        # STEP 3: Reserve stock from both nodes.
        reservations = reserve_allocations(
            db=db,
            sku_id=sku_id,
            allocations=[
                {"node_id": "DELHI", "quantity": 20},
                {"node_id": "MUMBAI", "quantity": 15}
            ]
        )

        assert reservations is not None
        assert len(reservations) == 2

        reservation_ids = [
            item["reservation_id"] for item in reservations
        ]

        # STEP 4: Force payment decline.
        monkeypatch.setattr(
            "app.services.payment_service.random.random",
            lambda: 0.01
        )

        # STEP 5: Execute checkout.
        result = execute_checkout(
            db=db,
            reservation_ids=reservation_ids,
            amount=3500,
            idempotency_key=f"MULTI-CHECKOUT-DECLINED-{reservation_ids[0]}"
        )

        assert result["checkout_status"] == "FAILED"
        assert len(result["compensation"]) == 2

        # STEP 6: Verify inventory was restored.
        inventories = (
            db.query(Inventory)
            .filter(Inventory.sku_id == sku_id)
            .order_by(Inventory.node_id)
            .all()
        )

        for inventory in inventories:
            assert inventory.available == inventory.initial_quantity
            assert inventory.reserved == 0
            assert inventory.sold == 0

        # STEP 7: Verify both reservations were cancelled.
        for reservation_id in reservation_ids:
            reservation = (
                db.query(Reservation)
                .filter(
                    Reservation.reservation_id == reservation_id
                )
                .first()
            )

            assert reservation.status == "CANCELLED"

    finally:
        db.close()
