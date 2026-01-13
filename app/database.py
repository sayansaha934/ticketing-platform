from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import os
from dotenv import load_dotenv

load_dotenv()

# Database URL - PostgreSQL connection string
# Format: postgresql://postgres:[YOUR-PASSWORD]@db.jgvmngpghfyimmrqvgzz.supabase.co:5432/postgres
DATABASE_URL = os.getenv(
    "DATABASE_URL",
)


# For PostgreSQL, use connection pooling and optimize for concurrent access
# SQLite doesn't support pool_size, max_overflow, or pool_pre_ping
is_postgresql = DATABASE_URL and "postgresql" in DATABASE_URL.lower()
if is_postgresql:
    engine = create_engine(
        DATABASE_URL,
        pool_size=10,  # Number of connections to maintain in the pool
        max_overflow=20,  # Maximum number of connections to create beyond pool_size
        pool_pre_ping=True,  # Verify connections before using them
        echo=False  # Set to True for SQL query logging
    )
else:
    # SQLite configuration
    engine = create_engine(
        DATABASE_URL,
        connect_args={"check_same_thread": False} if DATABASE_URL and "sqlite" in DATABASE_URL else {},
        echo=False
    )

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    """Dependency for getting database session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

