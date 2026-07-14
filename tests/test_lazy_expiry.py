from datetime import date, timedelta

from app.models import Category, Recurrence, Status


async def test_overdue_one_off_becomes_expired(client, create_obligation):
    one_off = await create_obligation(
        title="Страховка ОСАГО",
        category=Category.insurance,
        recurrence=None,
        next_payment_date=date.today() - timedelta(days=3),
    )

    response = await client.get("/obligations")

    items = {item["id"]: item for item in response.json()}
    assert items[str(one_off.id)]["status"] == "expired"


async def test_overdue_recurring_stays_active(client, create_obligation):
    subscription = await create_obligation(
        title="Netflix",
        recurrence=Recurrence.monthly,
        next_payment_date=date.today() - timedelta(days=3),
    )

    response = await client.get("/obligations")

    items = {item["id"]: item for item in response.json()}
    assert items[str(subscription.id)]["status"] == "active", (
        "рекуррентная подписка продолжает действовать, даже если дата устарела"
    )


async def test_future_one_off_stays_active(client, create_obligation):
    future = await create_obligation(
        title="Коммуналка",
        category=Category.bill,
        recurrence=None,
        next_payment_date=date.today() + timedelta(days=3),
    )

    response = await client.get("/obligations")

    items = {item["id"]: item for item in response.json()}
    assert items[str(future.id)]["status"] == "active"


async def test_expiry_is_persisted(client, create_obligation, get_obligation):
    one_off = await create_obligation(
        recurrence=None, next_payment_date=date.today() - timedelta(days=1)
    )

    await client.get("/obligations")

    stored = await get_obligation(one_off.id)
    assert stored.status == Status.expired


async def test_list_sorted_by_next_payment_date(client, create_obligation):
    await create_obligation(title="B", next_payment_date=date.today() + timedelta(days=10))
    await create_obligation(title="A", next_payment_date=date.today() + timedelta(days=1))
    await create_obligation(title="C", next_payment_date=date.today() + timedelta(days=20))

    response = await client.get("/obligations")

    titles = [item["title"] for item in response.json()]
    assert titles == ["A", "B", "C"]


async def test_filters_category_and_status_together(client, create_obligation):
    await create_obligation(title="Netflix", category=Category.subscription)
    await create_obligation(
        title="Spotify", category=Category.subscription, status=Status.cancelled
    )
    await create_obligation(title="Коммуналка", category=Category.bill)

    response = await client.get(
        "/obligations", params={"category": "subscription", "status": "active"}
    )

    titles = [item["title"] for item in response.json()]
    assert titles == ["Netflix"]
