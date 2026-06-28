import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

# Fetch from environment variable, default to the one in docker-compose
DATABASE_URL = os.getenv(
    "DATABASE_URL", 
    "postgresql://growtrics:securepassword@db:5432/videodb"
)

# Added pool settings for better connection management with Postgres
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True, # Automatically reconnect if connection drops
    pool_size=5,
    max_overflow=10
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()