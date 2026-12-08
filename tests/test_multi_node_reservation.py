
from app.core.database import SessionLocal
from app.models.inventory import Inventory
from app.models.reservation import Reservation
from app.services.reservation_service import reserve_allocations


def setup_inventory(db):
    test_nodes = [
        ("MULTI_TEST_DELHI", 40),
        ("MULTI_TEST_MUMBAI", 30)
    ]

    for node_id, quantity in test_nodes:
        db.query(Reservation).filter_by(
            sku_id="MULTI_TEST001",
            node_id=node_id
        ).delete(synchronize_session=False)

        db.query(Inventory).filter_by(
            sku_id="MULTI_TEST001",
            node_id=node_id
        ).delete(synchronize_session=False)

        db.add(Inventory(
            sku_id="MULTI_TEST001",
            node_id=node_id,
            initial_quantity=quantity,
            available=quantity,
            reserved=0,
            sold=0,
            safety_stock=10
        ))

    db.commit()


def test_multi_node_reservation_success():
    db = SessionLocal()

    try:
        setup_inventory(db)

        allocations = [
            {"node_id": "MULTI_TEST_DELHI", "quantity": 20},
            {"node_id": "MULTI_TEST_MUMBAI", "quantity": 15}
        ]

        result = reserve_allocations(
            db=db,
            sku_id="MULTI_TEST001",
            allocations=allocations
        )

        assert result is not None
        assert len(result) == 2

        for node_id, expected_reserved in [
            ("MULTI_TEST_DELHI", 20),
            ("MULTI_TEST_MUMBAI", 15)
        ]:
            item = db.query(Inventory).filter_by(
                sku_id="MULTI_TEST001",
                node_id=node_id
            ).one()

            assert item.reserved == expected_reserved
            assert item.available + item.reserved + item.sold == item.initial_quantity
            assert item.available >= item.safety_stock

        print("PASS: Multi-node reservation succeeded!")

    finally:
        db.close()


def test_multi_node_reservation_rolls_back():
    db = SessionLocal()

    try:
        setup_inventory(db)

        allocations = [
            {"node_id": "MULTI_TEST_DELHI", "quantity": 20},
            {"node_id": "MULTI_TEST_MUMBAI", "quantity": 25}
        ]

        # Mumbai has only 20 allocatable units:
        # 30 available minus 10 safety stock.
        result = reserve_allocations(
            db=db,
            sku_id="MULTI_TEST001",
            allocations=allocations
        )

        assert result is None

        for node_id in [
            "MULTI_TEST_DELHI",
            "MULTI_TEST_MUMBAI"
        ]:
            item = db.query(Inventory).filter_by(
                sku_id="MULTI_TEST001",
                node_id=node_id
            ).one()

            assert item.available == item.initial_quantity
            assert item.reserved == 0
            assert item.sold == 0

        print("PASS: Failed allocation rolled back all nodes!")

    finally:
        db.close()
