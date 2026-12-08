
from concurrent.futures import ThreadPoolExecutor
from app.core.database import SessionLocal
from app.models.reservation import Reservation
from app.models.inventory import Inventory
from app.services.reservation_service import reserve_inventory



def make_test_inventory():
    """Reset test inventory and deactivate previous test reservations."""

    db = SessionLocal()

    try:
        # Deactivate reservations from previous runs of this test.
        db.query(Reservation).filter_by(
            sku_id="CONCURRENT001",
            node_id="DELHI",
            status="ACTIVE"
        ).update(
            {"status": "CANCELLED"},
            synchronize_session=False
        )

        # Delete the previous test inventory.
        db.query(Inventory).filter_by(
            sku_id="CONCURRENT001",
            node_id="DELHI"
        ).delete(synchronize_session=False)

        # Create fresh inventory.
        item = Inventory(
            sku_id="CONCURRENT001",
            node_id="DELHI",
            initial_quantity=100,
            available=100,
            reserved=0,
            sold=0,
            safety_stock=10
        )

        db.add(item)
        db.commit()

        print("Previous test reservations deactivated.")
        print("Fresh concurrency inventory created.")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


def attempt_reservation():
    """Each request gets its own database session."""
    db = SessionLocal()

    try:
        result = reserve_inventory(
            db=db,
            sku_id="CONCURRENT001",
            node_id="DELHI",
            quantity=5
        )

        return result is not None

    finally:
        db.close()



def test_concurrent_reservations():
    make_test_inventory()

    # Run 30 reservation attempts concurrently.
    with ThreadPoolExecutor(max_workers=10) as executor:
        results = list(
            executor.map(
                lambda _: attempt_reservation(),
                range(30)
            )
        )

    successful = results.count(True)
    rejected = results.count(False)

    db = SessionLocal()

    try:
        item = db.query(Inventory).filter_by(
            sku_id="CONCURRENT001",
            node_id="DELHI"
        ).one()

        print("\nConcurrent Reservation Results")
        print("--------------------------------")
        print("Total requests:", len(results))
        print("Successful requests:", successful)
        print("Rejected requests:", rejected)
        print("Available:", item.available)
        print("Reserved:", item.reserved)
        print("Sold:", item.sold)
        print("Initial:", item.initial_quantity)

        # Every request must have either succeeded or been rejected.
        assert successful + rejected == 30

        # No reservation may consume safety stock.
        assert item.available >= item.safety_stock

        # Inventory balance must always remain correct.
        assert (
            item.available + item.reserved + item.sold
            == item.initial_quantity
        )

        # Maximum reservable inventory is 100 - 10 = 90.
        assert item.reserved <= 90

        # Each successful request reserves exactly 5 units.
        assert item.reserved == successful * 5

        # With 90 reservable units, exactly 18 requests can succeed.
        assert successful == 18
        assert rejected == 12

        print("\nPASS: No inventory overselling!")

    finally:
        db.close()




if __name__ == "__main__":
    test_concurrent_reservations()
