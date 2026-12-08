
from app.core.database import SessionLocal
from app.models.inventory import Inventory


def seed_inventory():
    db = SessionLocal()

    try:
        existing = db.query(Inventory).filter_by(
            sku_id="LAPTOP001",
            node_id="DELHI"
        ).first()

        if existing:
            print("Sample inventory already exists!")
            return

        item = Inventory(
            sku_id="LAPTOP001",
            node_id="DELHI",
            initial_quantity=100,
            available=100,
            reserved=0,
            sold=0,
            safety_stock=10
        )

        db.add(item)
        db.commit()

        print("Sample inventory added successfully!")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    seed_inventory()
