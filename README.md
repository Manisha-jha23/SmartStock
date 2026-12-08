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
Client → Nginx → FastAPI Replica 1 / FastAPI Replica 2 → Shared PostgreSQL Database.

PostgreSQL is the source of truth for inventory. Conditional SQL updates and database constraints protect inventory consistency across application instances.

## Setup

### 1. Create and activate virtual environment
```bash
python -m venv venv
```

Windows:
```cmd
venv\Scripts\activate
```

### 2. Install dependencies
```bash
pip install -r requirements.txt
pip install pytest httpx
```

### 3. Configure environment
Create a `.env` file in the project root:
```env
DB_HOST=localhost
DB_PORT=5432
DB_NAME=smartstock
DB_USER=postgres
DB_PASSWORD=your_password
```

### 4. Initialize database
```bash
python -m app.core.init_db
```

### 5. Start API
```bash
uvicorn app.main:app --reload --port 8001
```

API documentation: `http://127.0.0.1:8001/docs`

Health endpoint: `http://127.0.0.1:8001/health`

## Run Tests
```bash
python -m pytest -q
```

## Main API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/` | API status |
| GET | `/health` | Database health |
| POST | `/api/reservations` | Reserve inventory |
| POST | `/api/checkouts` | Checkout a reservation |
| POST | `/api/orders` | Place an order with allocation |

## Docker Deployment
The repository includes a Dockerfile, Docker Compose configuration, and Nginx reverse-proxy configuration for two FastAPI replicas.

The configured containers use PostgreSQL running on the host machine through `host.docker.internal`. Docker deployment has not yet been verified in the development environment.

## Design Decisions
- PostgreSQL provides shared inventory state across replicas.
- Conditional SQL updates protect against overselling.
- Reservations preserve safety stock.
- Idempotency keys prevent duplicate checkout processing.
- Saga compensation restores reservations after declined payments.
- Allocation prioritizes fewer shipments and then shorter distance.

## Known Limitations
- Unknown payment outcomes are retained for later reconciliation; automatic provider reconciliation is not implemented.
- The allocation planner is intended for a relatively small number of fulfillment nodes.
- The 5,000-concurrent-checkout target and two-replica deployment require further load and deployment verification.

## Current Test Status
26 automated tests passing in the local development environment.
