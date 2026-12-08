# SmartStock – System Design Document

## 1. System Overview

SmartStock is a distributed inventory reservation and order allocation system built with Python, FastAPI, PostgreSQL, and SQLAlchemy. It is designed to prevent inventory overselling, support temporary reservations, and provide reliable checkout processing across multiple fulfillment nodes.

The system uses PostgreSQL as the single source of truth for inventory. Multiple FastAPI replicas share the same database, allowing inventory consistency to be maintained without relying on application-level locks.

## 2. Component Architecture

```text
                   Client
                     |
                     v
              Nginx Load Balancer
                     |
              +------+------+
              |             |
              v             v
         FastAPI         FastAPI
         Replica 1       Replica 2
              |             |
              +------+------+
                     |
                     v
              PostgreSQL
              Shared Database
                     |
        +------------+------------+
        |            |            |
        v            v            v
    Inventory   Reservations   Checkouts
                                  |
                                  v
                           Payment Attempts

       Background Expiry and Recovery Workers
```

**Component responsibilities:**

- **Nginx:** Distributes incoming requests between two configured FastAPI replicas.
- **FastAPI:** Exposes reservation, checkout, order, and health-check endpoints.
- **Reservation Service:** Creates temporary inventory reservations and enforces safety stock.
- **Checkout Saga:** Coordinates reservation confirmation, mock payment processing, fulfillment allocation, and order completion.
- **Payment Service:** Simulates payment outcomes and uses idempotency protection.
- **Allocation Service:** Selects fulfillment nodes while prioritizing fewer shipments and then shorter distance.
- **Recovery and Expiry Workers:** Handle expired reservations and interrupted checkout workflows.
- **PostgreSQL:** Stores shared inventory and transaction state.

## 3. Data Model

The main database entities are:

| Entity | Responsibility |
|---|---|
| Inventory | Stores SKU-level stock quantities across fulfillment nodes. |
| Reservation | Tracks reserved quantities, reservation status, and expiry information. |
| Checkout | Tracks checkout requests, their idempotency keys, and processing state. |
| PaymentAttempt | Records payment attempts and their outcomes. |

**Relationships:**

- A SKU can have inventory records at multiple fulfillment nodes.
- A reservation is associated with inventory and holds stock temporarily.
- A checkout coordinates reservation confirmation and payment processing.
- Payment attempts are associated with checkout processing.

The database uses constraints and conditional updates to protect important inventory and idempotency invariants.

## 4. Consistency Model

SmartStock follows a **database-backed strong consistency approach for inventory mutations**.

PostgreSQL acts as the authoritative source of inventory state across all application replicas.

Key consistency mechanisms:

1. **Atomic inventory updates:** Conditional SQL updates ensure stock is decremented only when sufficient available inventory remains.
2. **Safety stock:** Reservation operations preserve the configured safety stock rather than making all physical stock available for reservation.
3. **Shared state:** All application replicas use the same PostgreSQL database, avoiding independent in-memory inventory state.
4. **Transaction boundaries:** Database transactions protect related inventory and reservation changes.
5. **Idempotency:** Repeated requests with the same idempotency key are protected against duplicate processing.
6. **Multi-node locking order:** Inventory records are processed in a consistent node order to reduce deadlock risk.

Reservations have a five-minute expiry. Expiry and recovery logic help release or reconcile inventory held by incomplete workflows.

## 5. Failure Modes and Handling

| Failure scenario | Handling |
|---|---|
| Concurrent requests for the same SKU | Atomic conditional database updates prevent overselling. |
| Insufficient available inventory | Reservation is rejected when stock or safety-stock conditions are not satisfied. |
| Reservation expires | Expiry worker identifies expired reservations and releases held inventory. |
| Duplicate checkout request | Idempotency key prevents duplicate checkout processing. |
| Payment is declined | Saga compensation restores the reservation so inventory is not held indefinitely. |
| Payment outcome is unknown | The outcome is retained for later reconciliation rather than immediately treating it as a confirmed failure. |
| Checkout process is interrupted | Recovery logic identifies incomplete checkout states and attempts recovery. |
| Application replica fails | Another replica can continue serving requests using the shared database, subject to Nginx and database availability. |
| Database becomes unavailable | API health checks report database failure, and database-dependent operations cannot proceed. |

The payment service uses mock outcomes, including successful, declined, and unknown results. Automatic reconciliation with a real payment provider is not currently implemented.

## 6. Deliberately Excluded / Future Scope

The implementation prioritizes inventory correctness and checkout workflow reliability over production-scale infrastructure.

The following items were deliberately left outside the current scope:

- **Real payment integration:** Payment processing is simulated rather than connected to an external payment gateway.
- **Automatic payment reconciliation:** Unknown payment outcomes are retained, but automated provider reconciliation is not implemented.
- **Large-scale allocation optimization:** The allocation planner is intended for a relatively small number of fulfillment nodes; more advanced optimization can be introduced as scale increases.
- **Production deployment verification:** Docker Compose and Nginx configurations are included, but the two-replica deployment has not been verified in the development environment.
- **Large-scale performance validation:** The target of 5,000 concurrent checkouts has not yet been load-tested.
- **Production observability:** Advanced distributed tracing, centralized monitoring, and alerting are outside the current implementation.

## 7. Validation

The project currently has **26 automated tests passing** in the local development environment.

Testing covers reservation behavior, safety stock, concurrent inventory operations, idempotency, payment handling, checkout recovery, multi-node allocation, and order processing.

The implementation demonstrates the core consistency and recovery mechanisms, while large-scale performance and multi-replica deployment remain areas for further verification.

---

**Project Repository:** https://github.com/Manisha-jha23/SmartStock
