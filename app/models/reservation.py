
import uuid

from sqlalchemy import (
    Column,
    Integer,
    String,
    DateTime,
    CheckConstraint,
    func
)

from app.core.database import Base


class Reservation(Base):
    __tablename__ = "reservations"

    id = Column(Integer, primary_key=True, index=True)

    reservation_id = Column(
        String(36),
        unique=True,
        nullable=False,
        default=lambda: str(uuid.uuid4())
    )

    sku_id = Column(String(50), nullable=False)
    node_id = Column(String(50), nullable=False)

    quantity = Column(Integer, nullable=False)

    status = Column(
        String(20),
        nullable=False,
        default="ACTIVE"
    )

    expires_at = Column(
        DateTime(timezone=True),
        nullable=False
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    __table_args__ = (
        CheckConstraint(
            "quantity > 0",
            name="ck_reservation_positive_quantity"
        ),
        CheckConstraint(
            "status IN ('ACTIVE', 'CONFIRMED', 'EXPIRED', 'CANCELLED')",
            name="ck_reservation_valid_status"
        )
    )
