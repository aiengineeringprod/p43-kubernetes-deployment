"""Fixtures. Database tests need TEST_DATABASE_URL pointing at a database whose name contains p43_test."""

from __future__ import annotations

import os

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.db import Base, create_schema
from app.main import create_app
from tests.support import make_settings


@pytest.fixture
def db_url() -> str:
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL is not set; database tests need the native Postgres test database")
    if "p43_test" not in url:
        raise RuntimeError("refusing to reset a database whose name does not contain p43_test")
    return url


@pytest_asyncio.fixture
async def app(db_url: str):
    application = create_app(make_settings(db_url))
    engine = application.state.engine
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
    await create_schema(engine)
    yield application
    await engine.dispose()


@pytest_asyncio.fixture
async def client(app):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        yield http
