
from app.services.fulfillment_service import allocate_and_reserve
from app.services.checkout_saga import execute_checkout
from app.services.idempotency_service import get_existing_checkout
from app.services.checkout_service import (
    cancel_multiple_reservations_in_transaction
)

from app.models.payment_attempt import PaymentAttempt

def place_order(
    db,
    sku_id: str,
    quantity: int,
    destination: str,
    distances: dict,
    amount: float,
    idempotency_key: str
):
    if quantity <= 0:
        raise ValueError("Quantity must be greater than zero")

    if amount <= 0:
        raise ValueError("Amount must be greater than zero")

    if not idempotency_key:
        raise ValueError("Idempotency key is required")

    # STEP 1: Store the original order request.
    normalized_distances = [
    {
        "destination": destination_key,
        "node_id": node_id,
        "distance": distance
    }
    for (destination_key, node_id), distance
    in sorted(distances.items())
    ]

    request_data = {
        "sku_id": sku_id,
        "quantity": quantity,
        "destination": destination,
        "amount": float(amount),
        "distances": normalized_distances
    }

    # STEP 2: Check for an existing checkout BEFORE reserving.
    existing = get_existing_checkout(db, idempotency_key)
    if existing:
        if (
            existing.request_data != request_data
            or float(existing.amount) != float(amount)
        ):
            raise ValueError(
                "Idempotency key reused with different order details"
            )

        return {
            "order_status": existing.status,
            "checkout_id": existing.checkout_id,
            "fulfillment": None,
            "checkout": existing.response_data
        }

    # STEP 3: Allocate inventory and reserve stock.
    fulfillment = allocate_and_reserve(
        db=db,
        sku_id=sku_id,
        quantity=quantity,
        destination=destination,
        distances=distances
    )

    if fulfillment is None:
        return {
            "order_status": "REJECTED",
            "reason": "Insufficient available inventory"
        }

    reservation_ids = [
        item["reservation_id"]
        for item in fulfillment["reservations"]
    ]

    try:
        # STEP 4: Execute checkout with the original request data.
        checkout = execute_checkout(
            db=db,
            reservation_ids=reservation_ids,
            amount=amount,
            idempotency_key=idempotency_key,
            request_data=request_data
        )

        # STEP 5: Return the complete order result.
        return {
            "order_status": checkout["checkout_status"],
            "checkout_id": checkout["checkout_id"],
            "fulfillment": fulfillment,
            "checkout": checkout
        }

    except Exception:
        db.rollback()

        existing_checkout = get_existing_checkout(db, idempotency_key)

        payment_attempt = None

        if existing_checkout:
            payment_attempt = (
                db.query(PaymentAttempt)
                .filter(
                    PaymentAttempt.idempotency_key
                    == existing_checkout.checkout_id
                )
                .first()
            )

        # If payment processing has started, leave the checkout
        # for the recovery worker. Do not release its reservations.
        if payment_attempt is not None:
            raise

        # No payment attempt exists, so it is safe to release
        # the reservations created for this order.
        try:
            cancel_multiple_reservations_in_transaction(
                db, reservation_ids
            )
            db.commit()
        except Exception:
            db.rollback()
            raise

        raise