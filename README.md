# Ticketing Platform API

A RESTful API for booking tickets for events with concurrency safety guarantees.

## Features

- **Initialize Events**: Create events with a specific number of available tickets
- **Book Tickets**: Book tickets with automatic concurrency handling and user limits (max 2 tickets per user per event)
- **Cancel Tickets**: Cancel bookings and return tickets to the available pool
- **Concurrency Safety**: Uses database row-level locking to prevent race conditions

## Tech Stack

- **FastAPI**: Modern, fast web framework for building APIs
- **SQLAlchemy**: SQL toolkit and ORM
- **PostgreSQL/SQLite**: Database (PostgreSQL recommended for production, SQLite for development)

## Installation

1. Install dependencies:

```bash
pip install -r requirements.txt
```

2. Set up environment variables:

Create a `.env` file in the project root:

```bash
# For PostgreSQL (Supabase)
DATABASE_URL=[DATABASE_URL]
```

Or export it directly:

```bash
export DATABASE_URL=[DATABASE_URL]
```

**Note**: Replace `[DATABASE_URL]` with your actual Supabase database password.

3. Run database migrations:

```bash
alembic upgrade head
```

4. Run the application:

**Option A: Directly (Development)**
```bash
uvicorn app.main:app --reload
```

**Option B: Using Docker Compose (Recommended)**
```bash
# Build and start the container
docker-compose up --build

# Or run in detached mode
docker-compose up -d --build
```

The API will be available at `http://localhost:8000`

## API Documentation

Once the server is running, visit:

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## API Endpoints

### 1. Initialize Event

```
POST /api/v1/events
Content-Type: application/json

{
  "name": "Concert 2024",
  "total_tickets": 100
}
```

### 2. Book Ticket

```
POST /api/v1/bookings
Content-Type: application/json

{
  "event_id": 1,
  "user_id": "user123",
  "tickets_count": 1
}
```

**Constraints:**

- Maximum 2 tickets per user per event (across all bookings)
- Tickets must be available
- Handles concurrent requests safely

### 3. Cancel Ticket

```
POST /api/v1/bookings/cancel
Content-Type: application/json

{
  "booking_id": 1,
  "user_id": "user123"
}
```

### 4. Get Event Details

```
GET /api/v1/events/{event_id}
```

## Concurrency Handling

The system uses **database row-level locking** (`SELECT FOR UPDATE`) to ensure:

- No race conditions when multiple users try to book the last available tickets
- Atomic updates to ticket counts
- Consistent state even under high concurrent load

See `decisions.md` for detailed architecture decisions.

## Testing

### Running Tests

The project includes comprehensive concurrency tests to prove the system handles concurrent requests correctly.

**Unit Tests (Fast, no server required):**
```bash
pytest -m unit
# Or use the helper script
./run_tests.sh unit
```

**Integration Tests (Requires running server):**
```bash
# Start server first
uvicorn app.main:app --reload

# In another terminal, run tests
pytest -m integration -v
# Or use the helper script
./run_tests.sh integration
```

**All Tests:**
```bash
./run_tests.sh all
```

**Concurrency Stress Test:**
```bash
./run_tests.sh concurrency
```

### Test Scenarios

The test suite includes:
- ✅ **Concurrent booking of last tickets**: 15 users competing for 10 tickets
- ✅ **Exact match scenario**: 20 users booking exactly 20 tickets
- ✅ **Two-ticket limit enforcement**: Users trying to exceed the limit
- ✅ **Mixed operations**: Concurrent bookings and cancellations
- ✅ **Race condition test**: 10 users competing for 1 ticket
- ✅ **High concurrency stress test**: 100 concurrent requests

All tests verify:
- No race conditions (exact number of successful bookings)
- No data corruption (ticket counts remain consistent)
- Proper error handling
- Database integrity

### Manual Testing

Example using `curl`:

```bash
# Create an event
curl -X POST "http://localhost:8000/api/v1/events" \
  -H "Content-Type: application/json" \
  -d '{"name": "Test Event", "total_tickets": 10}'

# Book a ticket
curl -X POST "http://localhost:8000/api/v1/bookings" \
  -H "Content-Type: application/json" \
  -d '{"event_id": 1, "user_id": "user1", "tickets_count": 1}'

# Cancel a booking
curl -X POST "http://localhost:8000/api/v1/bookings/cancel" \
  -H "Content-Type: application/json" \
  -d '{"booking_id": 1, "user_id": "user1"}'
```

## Docker Deployment

### Using Docker Compose

1. **Create `.env` file** with your database URL:
```bash
DATABASE_URL=postgresql://postgres:[YOUR-PASSWORD]@db.jgvmngpghfyimmrqvgzz.supabase.co:5432/postgres
```

2. **Build and run:**
```bash
docker-compose up --build
```

3. **View logs:**
```bash
docker-compose logs -f
```

4. **Stop the container:**
```bash
docker-compose down
```

### Docker Commands

```bash
# Build the image
docker-compose build

# Start services
docker-compose up

# Start in detached mode
docker-compose up -d

# Stop services
docker-compose down

# View logs
docker-compose logs -f app

# Restart services
docker-compose restart
```

The Docker setup automatically:
- Runs database migrations on startup
- Exposes the API on port 8000
- Includes health checks
- Restarts on failure

## Development

The project structure:

```
ticketing-platform/
├── app/
│   ├── __init__.py
│   ├── main.py          # FastAPI application
│   ├── database.py      # Database configuration
│   ├── models.py        # SQLAlchemy models
│   ├── schemas.py       # Pydantic schemas
│   └── routers/
│       ├── __init__.py
│       └── events.py    # API routes
├── tests/
│   ├── __init__.py
│   ├── conftest.py      # Test fixtures
│   ├── test_concurrency.py  # Concurrency tests
│   └── README.md        # Test documentation
├── alembic/             # Database migrations
├── Dockerfile           # Docker image definition
├── docker-compose.yml   # Docker Compose configuration
├── requirements.txt     # Python dependencies
├── pytest.ini          # Pytest configuration
├── run_tests.sh        # Test runner script
├── README.md
└── decisions.md        # Architecture decisions
```
