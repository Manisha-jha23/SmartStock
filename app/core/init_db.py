
from app.core.database import Base, engine

from app.models import (
    Inventory,
    Reservation,
    Checkout,
    PaymentAttempt
)


def initialize_database():
    Base.metadata.create_all(bind=engine)

    print("SmartStock tables created successfully!")


if __name__ == "__main__":
    initialize_database()
