
from app.core.database import SessionLocal
from app.services.reservation_service import reserve_inventory


def test_safety_stock():
    db = SessionLocal()

    try:
        result = reserve_inventory(
            db=db,
            sku_id="LAPTOP001",
            node_id="DELHI",
            quantity=86
        )

        if result is None:
            print("PASS: Reservation rejected to protect safety stock!")
        else:
            print("FAIL: Safety stock was violated!")
            print(result)

    finally:
        db.close()


if __name__ == "__main__":
    test_safety_stock()
