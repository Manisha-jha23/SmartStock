
from app.services import payment_service

from app.services.idempotency_service import create_checkout

from app.services.checkout_service import (
    confirm_multiple_reservations_in_transaction,
    cancel_multiple_reservations_in_transaction
)


def execute_checkout(
    db,
    reservation_id: str = None,
    amount: float = None,
    idempotency_key: str = None,
    reservation_ids: list = None,
    request_data: dict = None
):
    # STEP 1: Support old and new checkout requests.
    if reservation_ids is None:
        if not reservation_id:
            raise ValueError("Reservation ID is required")

        reservation_ids = [reservation_id]

    if not reservation_ids:
        raise ValueError("At least one reservation is required")

    primary_reservation_id = reservation_ids[0]

    # STEP 2: Create or retrieve the checkout record.
    checkout, created = create_checkout(
        db=db,
        idempotency_key=idempotency_key,
        reservation_id=primary_reservation_id,
        reservation_ids=reservation_ids,
        amount=amount,
        request_data=request_data
    )

    reservation_ids = checkout.reservation_ids or [
        checkout.reservation_id
    ]

    # STEP 3: Return an already completed checkout.
    if not created and checkout.response_data is not None:
        return checkout.response_data

    # STEP 4: Do not blindly retry unknown payments.
    if checkout.status == "PAYMENT_UNKNOWN":
        return {
            "checkout_status": "PAYMENT_UNKNOWN",
            "checkout_id": checkout.checkout_id,
            "reservation_ids": reservation_ids
        }

    # STEP 5: Process payment using the checkout ID
    # as the payment provider idempotency key.
    payment = payment_service.process_payment(
        db=db,
        amount=float(checkout.amount),
        idempotency_key=checkout.checkout_id
    )

    checkout.payment_id = payment["payment_id"]
    checkout.payment_status = payment["status"]

    # STEP 6: Declined payment - cancel every reservation.
    if payment["status"] == "DECLINED":

        cancellation = cancel_multiple_reservations_in_transaction(
            db=db,
            reservation_ids=reservation_ids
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

    # STEP 7: Unknown payment - preserve reservations.
    if payment["status"] == "UNKNOWN":

        response = {
            "checkout_status": "PAYMENT_UNKNOWN",
            "checkout_id": checkout.checkout_id,
            "payment": payment,
            "reservation_ids": reservation_ids
        }

        checkout.status = "PAYMENT_UNKNOWN"
        checkout.response_data = response

        db.commit()

        return response

    # STEP 8: Approved payment - confirm every reservation.
    if payment["status"] == "APPROVED":

        confirmation = confirm_multiple_reservations_in_transaction(
            db=db,
            reservation_ids=reservation_ids
        )

        response = {
            "checkout_status": "SUCCESS",
            "checkout_id": checkout.checkout_id,
            "payment": payment,
            "confirmations": confirmation
        }

        checkout.status = "SUCCESS"
        checkout.response_data = response

        db.commit()

        return response

    raise RuntimeError("Unexpected payment status")
