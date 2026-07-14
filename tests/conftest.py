"""Тесты не требуют внешних зависимостей: вместо PostgreSQL используется
in-memory SQLite (aiosqlite), приложение вызывается напрямую через
ASGITransport без поднятия сервера."""

from datetime import date
from decimal import Decimal

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.db import get_session
from app.main import app
from app.models import Base, Category, Obligation, Status


@pytest_asyncio.fixture
async def engine():
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def session_maker(engine):
    return async_sessionmaker(engine, expire_on_commit=False)


@pytest_asyncio.fixture
async def client(session_maker):
    async def override_get_session():
        async with session_maker() as session:
            yield session

    app.dependency_overrides[get_session] = override_get_session
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def create_obligation(session_maker):
    """Прямая вставка в БД — для сценариев, недостижимых через API
    (например, active-запись с датой в прошлом)."""

    async def _create(**kwargs) -> Obligation:
        fields = dict(
            title="Netflix",
            amount=Decimal("9.99"),
            currency="USD",
            category=Category.subscription,
            recurrence=None,
            next_payment_date=date.today(),
            status=Status.active,
        )
        fields.update(kwargs)
        obligation = Obligation(**fields)
        async with session_maker() as session:
            session.add(obligation)
            await session.commit()
            await session.refresh(obligation)
        return obligation

    return _create


@pytest_asyncio.fixture
async def get_obligation(session_maker):
    async def _get(obligation_id) -> Obligation | None:
        async with session_maker() as session:
            return await session.get(Obligation, obligation_id)

    return _get
