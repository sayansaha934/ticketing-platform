# Architecture Decisions

## 1. Database Structure Choice

### Chosen Approach: Relational Database (PostgreSQL/SQLite) with Row-Level Locking

I chose a relational database structure with two main tables:

- **Events Table**: Stores event information including `total_tickets` and `available_tickets`
- **Bookings Table**: Stores individual bookings with `event_id`, `user_id`, `tickets_count`, and `status`

### Rationale:

1. **ACID Compliance**: Relational databases provide strong ACID guarantees, which are essential for financial transactions like ticket bookings. We need to ensure that ticket counts are never inconsistent.

2. **Row-Level Locking**: Using `SELECT FOR UPDATE` allows us to lock specific rows during transactions, preventing race conditions when multiple users try to book the last available tickets simultaneously.

3. **Data Integrity**: Foreign key constraints ensure referential integrity between bookings and events. The database enforces that bookings always reference valid events.

4. **Query Flexibility**: Relational databases allow complex queries (e.g., checking total tickets booked by a user for an event) efficiently with proper indexing.

5. **Audit Trail**: The bookings table maintains a complete history of all bookings, including cancelled ones, which is valuable for analytics and debugging.

### Database Schema Details:

- **Events**: `id`, `name`, `total_tickets`, `available_tickets`, `created_at`
- **Bookings**: `id`, `event_id`, `user_id`, `tickets_count`, `status`, `created_at`, `updated_at`
- **Indexes**: Created on `event_id`, `user_id`, and composite indexes for efficient lookups
- **Status Enum**: Uses an enum to track booking status (ACTIVE/CANCELLED) rather than soft deletes

## 2. Race Condition Handling Approaches Considered

### Approach 1: Database Row-Level Locking (SELECT FOR UPDATE) ✅ **CHOSEN**

**How it works:**
- Use `SELECT FOR UPDATE` to lock the event row when checking availability
- The lock is held until the transaction commits or rolls back
- Other transactions trying to access the same row must wait

**Why chosen:**
- ✅ Strong consistency guarantees
- ✅ Works well with ACID transactions
- ✅ Prevents lost updates (two transactions both reading "1 ticket left" and both booking it)
- ✅ Standard SQL feature, well-supported across databases
- ✅ Relatively simple to implement

**Trade-offs:**
- ⚠️ Can cause lock contention under high load
- ⚠️ Requires careful transaction management

### Approach 2: Optimistic Locking (Version Numbers) ❌ **REJECTED**

**How it works:**
- Add a `version` column to the events table
- Read the version when checking availability
- On update, check if version matches; if not, retry

**Why rejected:**
- ❌ Requires retry logic, which adds complexity
- ❌ Can lead to many failed transactions under high contention
- ❌ Less intuitive than pessimistic locking for this use case
- ❌ Performance degrades significantly when many conflicts occur

### Approach 3: Redis with Atomic Operations ❌ **REJECTED**

**How it works:**
- Store available ticket counts in Redis
- Use atomic operations like `DECR` or `INCR` to modify counts
- Use Redis transactions (MULTI/EXEC) for complex operations

**Why rejected:**
- ❌ Redis is eventually consistent by default (though can be configured for stronger consistency)
- ❌ Requires maintaining consistency between Redis and a persistent database
- ❌ More complex architecture (two data stores to manage)
- ❌ Redis persistence options (AOF/RDB) add latency
- ❌ For this use case, the simplicity of a single relational database outweighs the performance benefits

### Approach 4: Application-Level Locking (Python Locks) ❌ **REJECTED**

**How it works:**
- Use Python's `threading.Lock` or `asyncio.Lock` to serialize access

**Why rejected:**
- ❌ Only works within a single process
- ❌ Doesn't work across multiple server instances (horizontal scaling)
- ❌ Not suitable for distributed systems
- ❌ Can cause deadlocks if not carefully managed

### Approach 5: Database-Level Stored Procedures/Triggers ❌ **REJECTED**

**How it works:**
- Move booking logic into database stored procedures
- Use database triggers to enforce constraints

**Why rejected:**
- ❌ Less portable across different databases
- ❌ Harder to test and debug
- ❌ Business logic becomes tied to database implementation
- ❌ Modern ORMs make this less necessary

## 3. Bottlenecks at 1 Million Requests Per Second

If this system had to scale to **1 million requests per second**, the following would create bottlenecks:

### Primary Bottlenecks:

1. **Database Write Contention** 🔴 **CRITICAL**
   - **Problem**: Every booking requires a write to both `events` (update `available_tickets`) and `bookings` (insert new row) tables. With row-level locking, concurrent requests for the same event will serialize.
   - **Impact**: As events become popular (few tickets left), lock contention increases dramatically. Requests queue up waiting for locks.
   - **Solutions**:
     - **Database Sharding**: Partition events across multiple database instances
     - **Read Replicas**: Use read replicas for GET requests, master for writes
     - **Connection Pooling**: Optimize connection pool size to handle concurrent transactions
     - **Partitioning**: Partition bookings table by event_id or date

2. **Transaction Duration** 🔴 **CRITICAL**
   - **Problem**: Long-running transactions hold locks longer, increasing contention.
   - **Impact**: Any slow query or network latency in the transaction path blocks other requests.
   - **Solutions**:
     - Minimize transaction scope (only lock what's necessary)
     - Use database connection pooling with appropriate timeouts
     - Implement query optimization and proper indexing
     - Consider async/await patterns to handle I/O efficiently

3. **Network Latency Between Application and Database** 🟡 **HIGH**
   - **Problem**: Each booking requires multiple round trips to the database (check availability, check user bookings, insert booking, update event).
   - **Impact**: Network latency multiplies with transaction duration.
   - **Solutions**:
     - Co-locate application servers with database (same data center)
     - Use connection pooling to reduce connection overhead
     - Batch operations where possible
     - Consider using database connection multiplexing

4. **Database Connection Pool Exhaustion** 🟡 **HIGH**
   - **Problem**: With 1M RPS, even with connection pooling, the pool can be exhausted if transactions take too long.
   - **Impact**: New requests fail to get database connections.
   - **Solutions**:
     - Increase connection pool size (but this has limits)
     - Use async database drivers (e.g., asyncpg for PostgreSQL)
     - Implement request queuing/throttling
     - Use read replicas to offload read traffic

5. **Index Contention** 🟡 **MEDIUM**
   - **Problem**: High write volume on indexed columns (especially `event_id`, `user_id`) can cause index lock contention.
   - **Impact**: Slower inserts and updates.
   - **Solutions**:
     - Use partial indexes where applicable
     - Consider index partitioning
     - Monitor and optimize index usage

6. **Application Server Capacity** 🟡 **MEDIUM**
   - **Problem**: 1M RPS requires significant compute resources.
   - **Impact**: CPU and memory become bottlenecks.
   - **Solutions**:
     - Horizontal scaling (multiple application instances)
     - Load balancing
     - Use async frameworks (FastAPI with async/await)
     - Optimize application code

### Scaling Strategies for 1M RPS:

1. **Caching Layer**:
   - Cache event availability counts in Redis (with TTL)
   - Use cache-aside pattern for reads
   - Invalidate cache on bookings/cancellations

2. **Message Queue for Async Processing**:
   - Accept booking requests immediately
   - Queue actual database writes
   - Process queue asynchronously
   - Trade-off: Eventual consistency vs. immediate confirmation

3. **Database Sharding**:
   - Shard events by ID or geographic region
   - Route requests to appropriate shard
   - Reduces lock contention per shard

4. **Event Sourcing**:
   - Store all booking events (book, cancel) as immutable events
   - Reconstruct state from events
   - Enables better scalability and auditability

5. **Rate Limiting**:
   - Implement per-user rate limiting
   - Prevent abuse and reduce load

6. **Circuit Breakers**:
   - Fail fast when database is overloaded
   - Prevent cascading failures

### Recommended Architecture for 1M RPS:

```
Load Balancer
    ↓
Multiple FastAPI Instances (Horizontal Scaling)
    ↓
Redis Cache (Event Availability)
    ↓
Message Queue (RabbitMQ/Kafka) for Booking Requests
    ↓
Worker Processes (Process bookings asynchronously)
    ↓
Sharded PostgreSQL Cluster
    ├── Shard 1 (Events 1-1000)
    ├── Shard 2 (Events 1001-2000)
    └── Shard N
```

**Note**: At this scale, you'd likely need to trade some consistency guarantees (e.g., eventual consistency) for availability and performance, depending on business requirements.

