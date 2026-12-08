
from app.core.database import SessionLocal
from app.models.inventory import Inventory
from app.models.reservation import Reservation
from app.models.checkout import Checkout

from app.services.reservation_service import reserve_allocations
from app.services.idempotency_service import create_checkout
from app.services import payment_service
from app.services.recovery_service import recover_checkout


def test_recover_multi_node_approved_payment(monkeypatch):

    db = SessionLocal()

    sku_id = "MULTIRECOVERY001"

    try:
        # STEP 1: Clean previous test data.
        old_reservations = (
            db.query(Reservation)
            .filter(Reservation.sku_id == sku_id)
            .all()
        )

        for reservation in old_reservations:
            db.delete(reservation)

        db.flush()

        db.query(Inventory).filter(
            Inventory.sku_id == sku_id
        ).delete(synchronize_session=False)

        db.commit()

        # STEP 2: Create inventory at two nodes.
        db.add_all([
            Inventory(
                sku_id=sku_id,
                node_id="DELHI",
                initial_quantity=40,
                available=40,
                reserved=0,
                sold=0,
                safety_stock=10
            ),
            Inventory(
                sku_id=sku_id,
                node_id="MUMBAI",
                initial_quantity=30,
                available=30,
                reserved=0,
                sold=0,
                safety_stock=10
            )
        ])

        db.commit()

        # STEP 3: Reserve stock at both nodes.
        reservations = reserve_allocations(
            db=db,
            sku_id=sku_id,
            allocations=[
                {"node_id": "DELHI", "quantity": 20},
                {"node_id": "MUMBAI", "quantity": 15}
            ]
        )

        assert reservations is not None
        assert len(reservations) == 2

        reservation_ids = [
            item["reservation_id"] for item in reservations
        ]

        # STEP 4: Create checkout record.
        checkout, created = create_checkout(
            db=db,
            idempotency_key=f"MULTI-RECOVERY-{reservation_ids[0]}",
            reservation_ids=reservation_ids,
            amount=3500
        )

        assert created is True

        # STEP 5: Force payment approval.
        monkeypatch.setattr(
            "app.services.payment_service.random.random",
            lambda: 0.5
        )

        payment = payment_service.process_payment(
            db=db,
            amount=3500,
            idempotency_key=checkout.checkout_id
        )

        assert payment["status"] == "APPROVED"

        # STEP 6: Simulate a crash before inventory confirmation.
        # Save the payment reference, but leave checkout pending.
        checkout_id = checkout.checkout_id

        db.query(Checkout).filter(
            Checkout.checkout_id == checkout_id
        ).update({
            "payment_id": payment["payment_id"],
            "payment_status": "APPROVED"
        })

        db.commit()

        # STEP 7: Run recovery.
        result = recover_checkout(
            db=db,
            checkout_id=checkout_id
        )

        assert result["checkout_status"] == "SUCCESS"
        assert len(result["confirmations"]) == 2

        # STEP 8: Verify both reservations are confirmed.
        for reservation_id in reservation_ids:
            reservation = (
                db.query(Reservation)
                .filter(
                    Reservation.reservation_id == reservation_id
                )
                .first()
            )

            assert reservation.status == "CONFIRMED"

        # STEP 9: Verify inventory balance.
        inventories = (
            db.query(Inventory)
            .filter(Inventory.sku_id == sku_id)
            .all()
        )

        assert sum(item.sold for item in inventories) == 35
        assert sum(item.reserved for item in inventories) == 0

        for inventory in inventories:
            assert (
                inventory.available
                + inventory.reserved
                + inventory.sold
                == inventory.initial_quantity
            )

    finally:
        db.close()

