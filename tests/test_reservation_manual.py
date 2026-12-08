
from app.core.database import SessionLocal
from app.services.reservation_service import reserve_inventory


def test_reservation():
    db = SessionLocal()

    try:
        result = reserve_inventory(
            db=db,
            sku_id="LAPTOP001",
            node_id="DELHI",
            quantity=5
        )

        if result:
            print("Reservation successful!")
            print(result)
        else:
            print("Reservation failed: insufficient stock.")

    finally:
        db.close()


if __name__ == "__main__":
    test_reservation()
