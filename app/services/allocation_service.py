
from itertools import combinations

from app.models.inventory import Inventory


def allocate_inventory(
    db,
    sku_id: str,
    quantity: int,
    destination: str,
    distances: dict
):
    """
    Find an allocation that uses the fewest fulfillment nodes.

    Safety stock is excluded from allocatable inventory.
    Distance is used to choose between equal-sized node combinations.
    """

    if quantity <= 0:
        raise ValueError("Quantity must be greater than zero")

    nodes = (
        db.query(Inventory)
        .filter(Inventory.sku_id == sku_id)
        .all()
    )

    # Only count inventory that can be reserved
    # without violating safety stock.
    candidates = []

    for node in nodes:
        allocatable = node.available - node.safety_stock

        if allocatable > 0:
            distance = distances.get(
                (destination, node.node_id),
                float("inf")
            )

            candidates.append({
                "node_id": node.node_id,
                "available": allocatable,
                "distance": distance
            })

    # Prefer fewer nodes first.
    for node_count in range(1, len(candidates) + 1):

        valid_allocations = []

        for group in combinations(candidates, node_count):

            total_available = sum(
                node["available"] for node in group
            )

            if total_available >= quantity:
                total_distance = sum(
                    node["distance"] for node in group
                )

                valid_allocations.append(
                    (total_distance, group)
                )

        if valid_allocations:

            # Among combinations using the same number
            # of nodes, prefer the shortest total distance.
            valid_allocations.sort(key=lambda item: item[0])

            _, selected_nodes = valid_allocations[0]

            remaining = quantity
            allocation = []

            for node in selected_nodes:
                allocated = min(
                    remaining,
                    node["available"]
                )

                allocation.append({
                    "node_id": node["node_id"],
                    "quantity": allocated
                })

                remaining -= allocated

                if remaining == 0:
                    break

            return {
                "sku_id": sku_id,
                "requested_quantity": quantity,
                "destination": destination,
                "shipments": allocation,
                "shipment_count": len(allocation)
            }

    return None
