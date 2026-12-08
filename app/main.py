
from fastapi import FastAPI, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.services.reservation_service import reserve_inventory
from app.services.order_service import place_order
from app.services.checkout_saga import execute_checkout

app = FastAPI(
    title="SmartStock API",
    description="Distributed Inventory Reservation and Allocation Engine",
    version="1.0.0"
)


class ReservationRequest(BaseModel):
    sku_id: str
    node_id: str
    quantity: int = Field(gt=0)

class CheckoutRequest(BaseModel):
    reservation_id: str
    amount: float = Field(gt=0)
    idempotency_key: str = Field(min_length=1)

class DistanceRequest(BaseModel):
    node_id: str
    distance: float = Field(ge=0)


class OrderRequest(BaseModel):
    sku_id: str
    quantity: int = Field(gt=0)
    destination: str
    distances: list[DistanceRequest]
    amount: float = Field(gt=0)
    idempotency_key: str = Field(min_length=1)

@app.get("/")
def home():
    return {
        "message": "SmartStock API is running"
    }


@app.get("/health")
def health_check(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {
            "status": "healthy",
            "database": "connected"
        }
    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Database connection failed"
        )


@app.post("/api/reservations")
def create_reservation(
    request: ReservationRequest,
    db: Session = Depends(get_db)
):
    try:
        result = reserve_inventory(
            db=db,
            sku_id=request.sku_id,
            node_id=request.node_id,
            quantity=request.quantity
        )

        if result is None:
            raise HTTPException(
                status_code=409,
                detail="Insufficient inventory or safety stock restriction"
            )

        return result

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

@app.post("/api/checkouts")
def create_checkout_endpoint(
    request: CheckoutRequest,
    db: Session = Depends(get_db)
):
    try:
        result = execute_checkout(
            db=db,
            reservation_id=request.reservation_id,
            amount=request.amount,
            idempotency_key=request.idempotency_key
        )

        return result

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )
@app.post("/api/orders")
def create_order_endpoint(
    request: OrderRequest,
    db: Session = Depends(get_db)
):
    try:
        distances = {
            (request.destination, item.node_id): item.distance
            for item in request.distances
        }

        result = place_order(
            db=db,
            sku_id=request.sku_id,
            quantity=request.quantity,
            destination=request.destination,
            distances=distances,
            amount=request.amount,
            idempotency_key=request.idempotency_key
        )

        if result["order_status"] == "REJECTED":
            raise HTTPException(
                status_code=409,
                detail=result["reason"]
            )

        return result

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )