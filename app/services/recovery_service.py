
from sqlalchemy.orm import Session

from app.models.checkout import Checkout
from app.models.payment_attempt import PaymentAttempt

from app.services.checkout_service import (
    confirm_reservation_in_transaction,
    cancel_reservation_in_transaction
)


def recover_checkout(db: Session, checkout_id: str):
    try:
        # STEP 1: Find and lock the interrupted checkout.
        checkout = (
            db.query(Checkout)
            .filter(Checkout.checkout_id == checkout_id)
            .with_for_update()
            .first()
        )

        if checkout is None:
            raise ValueError("Checkout not found")

        # STEP 2: Return an already completed checkout.
        if checkout.status in ("SUCCESS", "FAILED"):
            if checkout.response_data is not None:
                return checkout.response_data

        # Unknown payment requires reconciliation.
        if checkout.status == "PAYMENT_UNKNOWN":
            return {
                "checkout_status": "PAYMENT_UNKNOWN",
                "checkout_id": checkout.checkout_id,
                "reservation_id": checkout.reservation_id
            }

        # STEP 3: Find the previously persisted payment.
        # The checkout ID was used as its payment idempotency key.
        payment_attempt = (
            db.query(PaymentAttempt)
            .filter(
                PaymentAttempt.idempotency_key == checkout.checkout_id
            )
            .first()
        )

        # No payment was persisted before the crash.
        # The original checkout can safely be retried.
        if payment_attempt is None:
            return {
                "checkout_status": "RETRY_REQUIRED",
                "checkout_id": checkout.checkout_id,
                "message": "No persisted payment was found."
            }

        payment = payment_attempt.provider_response

        if not payment:
            raise RuntimeError("Persisted payment response is missing")

        checkout.payment_id = payment_attempt.payment_id
        checkout.payment_status = payment_attempt.status

        # STEP 4: Recover an approved payment.
        if payment_attempt.status == "APPROVED":

            confirmation = confirm_reservation_in_transaction(
                db, checkout.reservation_id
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

        # STEP 5: Recover a declined payment.
        if payment_attempt.status == "DECLINED":

            cancellation = cancel_reservation_in_transaction(
                db, checkout.reservation_id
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

        # STEP 6: An unknown payment cannot be guessed.
        if payment_attempt.status == "UNKNOWN":

            response = {
                "checkout_status": "PAYMENT_UNKNOWN",
                "checkout_id": checkout.checkout_id,
                "payment": payment,
                "reservation_id": checkout.reservation_id
            }

            checkout.status = "PAYMENT_UNKNOWN"
            checkout.response_data = response

            db.commit()

            return response

        raise RuntimeError("Unexpected payment status")

    except Exception:
        db.rollback()
        raise
