
import uuid

from sqlalchemy import (
    Column,
    Integer,
    String,
    Numeric,
    DateTime,
    JSON,
    CheckConstraint,
    UniqueConstraint,
    func
)

from app.core.database import Base


class Checkout(Base):
    __tablename__ = "checkouts"

    id = Column(Integer, primary_key=True, index=True)

    checkout_id = Column(
        String(36),
        unique=True,
        nullable=False,
        default=lambda: str(uuid.uuid4())
    )

    # Client-generated key to identify repeated requests.
    idempotency_key = Column(
        String(100),
        nullable=False,
        unique=True
    )

    reservation_id = Column(
        String(36),
        nullable=False,
        unique=True
    )
    request_data = Column(JSON, nullable=True)
    # Supports multiple fulfillment-node reservations.
    reservation_ids = Column(
        JSON,
        nullable=False,
        default=list
    )

    amount = Column(
        Numeric(12, 2),
        nullable=False
    )

    status = Column(
        String(30),
        nullable=False,
        default="PENDING"
    )

    payment_id = Column(
        String(100),
        nullable=True
    )

    payment_status = Column(
        String(20),
        nullable=True
    )

    response_data = Column(
        JSON,
        nullable=True
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )

    __table_args__ = (
        CheckConstraint(
            "amount > 0",
            name="ck_checkout_positive_amount"
        ),
        CheckConstraint(
            "status IN ('PENDING', 'PAYMENT_UNKNOWN', 'SUCCESS', 'FAILED')",
            name="ck_checkout_valid_status"
        ),
    )
