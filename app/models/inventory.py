
from sqlalchemy import (
    Column,
    Integer,
    String,
    DateTime,
    CheckConstraint,
    UniqueConstraint,
    func
)

from app.core.database import Base


class Inventory(Base):
    __tablename__ = "inventory"

    # Unique identifier for each inventory record
    id = Column(Integer, primary_key=True, index=True)

    # A product can exist at multiple fulfillment nodes
    sku_id = Column(String(50), nullable=False)
    node_id = Column(String(50), nullable=False)

    # Inventory quantities
    initial_quantity = Column(Integer, nullable=False)
    available = Column(Integer, nullable=False)
    reserved = Column(Integer, nullable=False, default=0)
    sold = Column(Integer, nullable=False, default=0)

    # Minimum stock that must remain available
    safety_stock = Column(Integer, nullable=False, default=0)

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

    # Database-level protections
    __table_args__ = (
        UniqueConstraint(
            "sku_id",
            "node_id",
            name="uq_inventory_sku_node"
        ),
        CheckConstraint(
            "initial_quantity >= 0 AND available >= 0 "
            "AND reserved >= 0 AND sold >= 0 "
            "AND safety_stock >= 0",
            name="ck_inventory_non_negative"
        ),
        CheckConstraint(
            "available + reserved + sold = initial_quantity",
            name="ck_inventory_balance"
        ),
        CheckConstraint(
            "available >= safety_stock",
            name="ck_inventory_safety_stock"
        )
    )
