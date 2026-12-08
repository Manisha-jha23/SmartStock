
from app.core.database import SessionLocal
from app.models.inventory import Inventory
from app.services.allocation_service import allocate_inventory


def test_allocation_minimizes_shipments():
    db = SessionLocal()

    try:
        # Create three test fulfillment nodes.
        test_nodes = [
            ("ALLOC_TEST_DELHI", 50),
            ("ALLOC_TEST_MUMBAI", 30),
            ("ALLOC_TEST_BENGALURU", 60)
        ]

        for node_id, quantity in test_nodes:
            existing = db.query(Inventory).filter_by(
                sku_id="ALLOC_TEST001",
                node_id=node_id
            ).first()

            if existing:
                db.delete(existing)
                db.flush()

            db.add(Inventory(
                sku_id="ALLOC_TEST001",
                node_id=node_id,
                initial_quantity=quantity,
                available=quantity,
                reserved=0,
                sold=0,
                safety_stock=10
            ))

        db.commit()

        # Distance from destination (DELHI) to each node.
        distances = {
            ("DELHI", "ALLOC_TEST_DELHI"): 0,
            ("DELHI", "ALLOC_TEST_MUMBAI"): 10,
            ("DELHI", "ALLOC_TEST_BENGALURU"): 20
        }

        result = allocate_inventory(
            db=db,
            sku_id="ALLOC_TEST001",
            quantity=45,
            destination="DELHI",
            distances=distances
        )

        print("\nAllocation result:")
        print(result)

        assert result is not None
        assert result["shipment_count"] == 1
        assert result["shipments"][0]["node_id"] == "ALLOC_TEST_BENGALURU"
        assert result["shipments"][0]["quantity"] == 45

        print("\nPASS: Allocation uses one shipment!")

    finally:
        db.close()

def test_allocation_uses_two_nodes_when_needed():
    db = SessionLocal()

    try:
        test_nodes = [
            ("ALLOC_TEST_DELHI", 40),
            ("ALLOC_TEST_MUMBAI", 30),
            ("ALLOC_TEST_BENGALURU", 35)
        ]

        for node_id, quantity in test_nodes:
            existing = db.query(Inventory).filter_by(
                sku_id="ALLOC_TEST002",
                node_id=node_id
            ).first()

            if existing:
                db.delete(existing)
                db.flush()

            db.add(Inventory(
                sku_id="ALLOC_TEST002",
                node_id=node_id,
                initial_quantity=quantity,
                available=quantity,
                reserved=0,
                sold=0,
                safety_stock=10
            ))

        db.commit()

        distances = {
            ("DELHI", "ALLOC_TEST_DELHI"): 10,
            ("DELHI", "ALLOC_TEST_MUMBAI"): 1,
            ("DELHI", "ALLOC_TEST_BENGALURU"): 2
        }

        result = allocate_inventory(
            db=db,
            sku_id="ALLOC_TEST002",
            quantity=45,
            destination="DELHI",
            distances=distances
        )

        print("\nTwo-node allocation result:")
        print(result)

        assert result is not None
        assert result["shipment_count"] == 2

        allocated_nodes = {
            shipment["node_id"]
            for shipment in result["shipments"]
        }

        assert allocated_nodes == {
            "ALLOC_TEST_MUMBAI",
            "ALLOC_TEST_BENGALURU"
        }

        assert sum(
            shipment["quantity"]
            for shipment in result["shipments"]
        ) == 45

        print("\nPASS: Two-node allocation and distance tie-breaker!")

    finally:
        db.close()
