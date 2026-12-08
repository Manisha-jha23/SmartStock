# SmartStock – Distributed Inventory Reservation and Allocation Engine

## Overview

SmartStock is a Python-based inventory reservation and order allocation system designed to prevent overselling and support reliable checkout workflows across multiple fulfillment nodes.

## Tech Stack

- Python 3.10
- FastAPI
- PostgreSQL
- SQLAlchemy
- Docker and Docker Compose
- Nginx
- Pytest

## Key Features

- Inventory reservation with five-minute expiry.
- Atomic database updates to prevent overselling.
- Safety stock protection.
- Multi-node inventory allocation.
- Checkout saga with mock payment processing.
- Compensation when payment is declined.
- Idempotency protection for checkout requests.
- Recovery logic for interrupted checkouts.
- Nginx configuration for two FastAPI replicas.

## Architecture

```text
Client
  |
  v
Nginx Load Balancer
  |
  +---------------------+
  |                     |
  v                     v
FastAPI Replica 1    FastAPI Replica 2
  |                     |
  +----------+----------+
             |
             v
      Shared PostgreSQL
```

PostgreSQL is the source of truth for inventory. Conditional SQL updates and database constraints protect inventory consistency across application instances.

## Setup

### 1. Clone the repository

```bash
git clone https://github.com/Manisha-jha23/SmartStock.git
cd SmartStock
```

### 2. Create and activate a virtual environment

```bash
python -m venv venv
```

**Windows:**

```bash
venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
pip install -r requirements-dev.txt
```

### 4. Configure environment variables

Create a `.env` file in the project root:

```env
DB_HOST=localhost
DB_PORT=5432
DB_NAME=smartstock
DB_USER=postgres
DB_PASSWORD=your_password
```

Update the values according to your local PostgreSQL configuration.

Ensure PostgreSQL is running and the database specified by `DB_NAME` exists.

### 5. Initialize the database

```bash
python -m app.core.init_db
```

### 6. Start the API

```bash
uvicorn app.main:app --reload --port 8001
```

The API will be available at:

- **API Documentation:** http://127.0.0.1:8001/docs
- **Health Endpoint:** http://127.0.0.1:8001/health

## Run Tests

Run the automated test suite using:

```bash
python -m pytest -q
```

**Current test status:** 26 automated tests passing in the local development environment.

## Main API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/` | API status |
| GET | `/health` | Database health |
| POST | `/api/reservations` | Reserve inventory |
| POST | `/api/checkouts` | Checkout a reservation |
| POST | `/api/orders` | Place an order with allocation |

## Docker Deployment

The repository includes:

- `Dockerfile` for building the FastAPI application image.
- `docker-compose.yml` for configuring two API replicas and Nginx.
- `nginx/nginx.conf` for reverse proxy and load balancing.

The configured containers use PostgreSQL running on the host machine through `host.docker.internal`.

**Note:** Docker deployment has not yet been verified in the development environment.

## Design Decisions

- **Shared database:** PostgreSQL provides a consistent inventory state across application replicas.
- **Atomic reservations:** Conditional SQL updates help prevent overselling during concurrent requests.
- **Safety stock:** Reservations preserve configured safety stock levels.
- **Idempotency:** Idempotency keys prevent duplicate checkout processing.
- **Saga compensation:** Reservations are compensated when payments are declined.
- **Allocation strategy:** Allocation prioritizes fewer shipments and then shorter delivery distance.

## Known Limitations

- Unknown payment outcomes are retained for later reconciliation; automatic payment-provider reconciliation is not implemented.
- The allocation planner is intended for a relatively small number of fulfillment nodes.
- The 5,000-concurrent-checkout target has not been load-tested.
- The two-replica Docker deployment requires further deployment verification.

## Future Improvements

- Implement automatic reconciliation for unknown payment outcomes.
- Perform load testing with thousands of concurrent checkout requests.
- Verify multi-replica deployment and failure recovery.
- Optimize allocation for larger numbers of fulfillment nodes.
- Add monitoring and structured application logging.

## Project Repository

[GitHub – SmartStock](https://github.com/Manisha-jha23/SmartStock)

## Author

**Manisha**

[GitHub Profile](https://github.com/Manisha-jha23)
