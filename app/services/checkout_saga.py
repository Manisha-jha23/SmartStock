
from app.services import payment_service

from app.services.idempotency_service import create_checkout

from app.services.checkout_service import (
    confirm_reservation,
    cancel_reservation
)


def execute_checkout(
    db,
    reservation_id: str,
    amount: float,
    idempotency_key: str
):
    # STEP 1: Create or retrieve the checkout record.
    checkout, created = create_checkout(
        db=db,
        idempotency_key=idempotency_key,
        reservation_id=reservation_id,
        amount=amount
    )

    # STEP 2: If checkout was already completed,
    # return the previously stored response.
    if not created and checkout.response_data is not None:
        return checkout.response_data

    # STEP 3: If payment is already unknown,
    # do not blindly process another payment.
    if checkout.status == "PAYMENT_UNKNOWN":
        return {
            "checkout_status": "PAYMENT_UNKNOWN",
            "reservation_id": reservation_id,
            "checkout_id": checkout.checkout_id
        }

    # STEP 4: Process payment using checkout ID
    # as the payment provider idempotency key.
    payment = payment_service.process_payment(
    db=db,
    amount=float(checkout.amount),
    idempotency_key=checkout.checkout_id
    )

    checkout.payment_id = payment["payment_id"]
    checkout.payment_status = payment["status"]

    # STEP 5: Handle declined payment.
    if payment["status"] == "DECLINED":

        cancellation = cancel_reservation(
            db,
            reservation_id
        )

        response = {
            "checkout_status": "FAILED",
            "checkout_id": checkout.checkout_id,
            "payment": payment,
            "compensation": cancellation
        }

        checkout.status = "FAILED"
        checkout.response_data = response

        db.commit()

        return response

    # STEP 6: Handle unknown payment.
    if payment["status"] == "UNKNOWN":

        response = {
            "checkout_status": "PAYMENT_UNKNOWN",
            "checkout_id": checkout.checkout_id,
            "payment": payment,
            "reservation_id": reservation_id
        }

        checkout.status = "PAYMENT_UNKNOWN"
        checkout.response_data = response

        db.commit()

        return response

    # STEP 7: Confirm reservation after approval.
    if payment["status"] == "APPROVED":

        confirmation = confirm_reservation(
            db,
            reservation_id
        )

        response = {
            "checkout_status": "SUCCESS",
            "checkout_id": checkout.checkout_id,
            "payment": payment,
            "confirmation": confirmation
        }

        checkout.status = "SUCCESS"
        checkout.response_data = response

        db.commit()

        return response

    raise RuntimeError("Unexpected payment status")
