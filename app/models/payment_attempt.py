
import uuid

from sqlalchemy import (
    Column,
    Integer,
    String,
    Numeric,
    DateTime,
    JSON,
    CheckConstraint,
    func
)

from app.core.database import Base


class PaymentAttempt(Base):
    __tablename__ = "payment_attempts"

    id = Column(Integer, primary_key=True, index=True)

    # Unique identifier for this payment attempt.
    payment_id = Column(
        String(36),
        unique=True,
        nullable=False,
        default=lambda: str(uuid.uuid4())
    )

    # Same key must always return the same payment result.
    idempotency_key = Column(
        String(100),
        unique=True,
        nullable=False
    )

    amount = Column(
        Numeric(12, 2),
        nullable=False
    )

    status = Column(
        String(20),
        nullable=False
    )

    provider_response = Column(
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
            name="ck_payment_positive_amount"
        ),
        CheckConstraint(
            "status IN ('APPROVED', 'DECLINED', 'UNKNOWN')",
            name="ck_payment_valid_status"
        ),
    )
