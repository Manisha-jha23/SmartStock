
from concurrent.futures import ThreadPoolExecutor
from app.core.database import SessionLocal
from app.models.inventory import Inventory
from app.services.reservation_service import reserve_inventory


def make_test_inventory():
    """Create a fresh inventory record for this test."""
    db = SessionLocal()

    try:
        db.query(Inventory).filter_by(
            sku_id="CONCURRENT001",
            node_id="DELHI"
        ).delete()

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

        if (
            item.available >= item.safety_stock
            and item.available + item.reserved + item.sold
            == item.initial_quantity
            and item.reserved <= 90
        ):
            print("\nPASS: No inventory overselling!")
        else:
            print("\nFAIL: Inventory consistency violated!")

    finally:
        db.close()


if __name__ == "__main__":
    test_concurrent_reservations()
