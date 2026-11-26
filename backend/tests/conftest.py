"""Pytest session configuration: isolates all tests into 'foodflow_test' PostgreSQL database."""

import os

# Must be set BEFORE importing app.config or app.database
os.environ["DATABASE_URL"] = "postgresql+psycopg://foodflow:foodflow_dev@localhost:5432/foodflow_test"

import pytest
from app.database import Base, engine, SessionLocal
from app.seed import seed


@pytest.fixture(scope="session", autouse=True)
def isolated_test_database():
    """Creates a clean schema and fresh seed data in foodflow_test for every test session."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed(db)
    finally:
        db.close()
    yield
