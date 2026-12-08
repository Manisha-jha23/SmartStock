
from sqlalchemy.orm import Session

from app.models.checkout import Checkout
from app.models.payment_attempt import PaymentAttempt

from app.services.checkout_service import (
    confirm_multiple_reservations_in_transaction,
    cancel_multiple_reservations_in_transaction
)


def recover_checkout(db: Session, checkout_id: str):

    try:
        checkout = (
            db.query(Checkout)
            .filter(Checkout.checkout_id == checkout_id)
            .with_for_update()
            .first()
        )

        if checkout is None:
            raise ValueError("Checkout not found")

        reservation_ids = checkout.reservation_ids or [
            checkout.reservation_id
        ]

        # Already completed: return the saved response.
        if checkout.status in ("SUCCESS", "FAILED"):
            if checkout.response_data:
                return checkout.response_data

        # Unknown payment requires provider reconciliation.
        if checkout.status == "PAYMENT_UNKNOWN":
            return {
                "checkout_status": "PAYMENT_UNKNOWN",
                "checkout_id": checkout.checkout_id,
                "reservation_ids": reservation_ids
            }

        # Find the previously persisted payment attempt.
        payment_attempt = (
            db.query(PaymentAttempt)
            .filter(
                PaymentAttempt.idempotency_key == checkout.checkout_id
            )
            .first()
        )

        if payment_attempt is None:
            return {
                "checkout_status": "RETRY_REQUIRED",
                "checkout_id": checkout.checkout_id,
                "reservation_ids": reservation_ids
            }

        payment = payment_attempt.provider_response

        if not payment:
            raise ValueError("Payment response is missing")

        checkout.payment_id = payment_attempt.payment_id
        checkout.payment_status = payment_attempt.status

        # Payment approved: confirm all reservations.
        if payment_attempt.status == "APPROVED":

            confirmations = confirm_multiple_reservations_in_transaction(
                db=db,
                reservation_ids=reservation_ids
            )

            response = {
                "checkout_status": "SUCCESS",
                "checkout_id": checkout.checkout_id,
                "payment": payment,
                "confirmations": confirmations
            }

            checkout.status = "SUCCESS"
            checkout.response_data = response

            db.commit()
            return response

        # Payment declined: cancel all reservations.
        if payment_attempt.status == "DECLINED":

            cancellations = cancel_multiple_reservations_in_transaction(
                db=db,
                reservation_ids=reservation_ids
            )

            response = {
                "checkout_status": "FAILED",
                "checkout_id": checkout.checkout_id,
                "payment": payment,
                "compensation": cancellations
            }

            checkout.status = "FAILED"
            checkout.response_data = response

            db.commit()
            return response

        # Unknown payment: preserve reservations.
        if payment_attempt.status == "UNKNOWN":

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

        raise RuntimeError("Unexpected payment status")

    except Exception:
        db.rollback()
        raise
