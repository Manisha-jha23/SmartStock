
from app.services.allocation_service import allocate_inventory
from app.services.reservation_service import reserve_allocations


def allocate_and_reserve(
    db,
    sku_id: str,
    quantity: int,
    destination: str,
    distances: dict
):
    # STEP 1: Find the best fulfillment allocation.
    allocation = allocate_inventory(
        db=db,
        sku_id=sku_id,
        quantity=quantity,
        destination=destination,
        distances=distances
    )

    if allocation is None:
        return None

    # STEP 2: Extract the selected node quantities.
    selected_nodes = allocation["shipments"]

    # STEP 3: Reserve inventory at all selected nodes.
    reservations = reserve_allocations(
        db=db,
        sku_id=sku_id,
        allocations=selected_nodes
    )

    if reservations is None:
        return None

    # STEP 4: Return the allocation and reservations.
    return {
        "sku_id": sku_id,
        "requested_quantity": quantity,
        "destination": destination,
        "shipment_count": allocation["shipment_count"],
        "shipments": [
            {
                "node_id": shipment["node_id"],
                "quantity": shipment["quantity"]
            }
            for shipment in allocation["shipments"]
        ],
        "reservations": reservations
    }
