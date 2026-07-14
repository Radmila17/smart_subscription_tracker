from datetime import date, timedelta
from decimal import Decimal

from app.models import Category, Recurrence, Status


async def test_upcoming_window_totals_and_alerts(client, create_obligation):
    netflix = await create_obligation(
        title="Netflix",
        amount=Decimal("9.99"),
        currency="USD",
        category=Category.subscription,
        recurrence=Recurrence.monthly,
        next_payment_date=date.today() + timedelta(days=3),
    )
    await create_obligation(
        title="Яндекс.Плюс",
        amount=Decimal("399.00"),
        currency="RUB",
        category=Category.subscription,
        recurrence=Recurrence.monthly,
        next_payment_date=date.today() + timedelta(days=5),
    )
    # разовый счёт в окне: попадает в obligations и totals, но не в alerts
    await create_obligation(
        title="Коммуналка",
        amount=Decimal("1091.00"),
        currency="RUB",
        category=Category.bill,
        recurrence=None,
        next_payment_date=date.today() + timedelta(days=2),
    )
    # вне окна
    await create_obligation(
        title="Страховка",
        category=Category.insurance,
        next_payment_date=date.today() + timedelta(days=30),
    )

    response = await client.get("/obligations/upcoming")

    assert response.status_code == 200
    body = response.json()

    titles = {item["title"] for item in body["obligations"]}
    assert titles == {"Netflix", "Яндекс.Плюс", "Коммуналка"}

    assert Decimal(str(body["totals"]["RUB"])) == Decimal("1490.00")
    assert Decimal(str(body["totals"]["USD"])) == Decimal("9.99")

    alerts = body["renewal_alerts"]
    alert_titles = {a["title"] for a in alerts}
    assert alert_titles == {"Netflix", "Яндекс.Плюс"}, (
        "в renewal_alerts только подписки с recurrence != null"
    )
    netflix_alert = next(a for a in alerts if a["title"] == "Netflix")
    assert set(netflix_alert) == {"id", "title", "next_payment_date", "amount", "currency"}
    assert netflix_alert["id"] == str(netflix.id)


async def test_upcoming_respects_days_param(client, create_obligation):
    await create_obligation(
        title="Близко", next_payment_date=date.today() + timedelta(days=1)
    )
    await create_obligation(
        title="Далеко", next_payment_date=date.today() + timedelta(days=15)
    )

    default_window = await client.get("/obligations/upcoming")
    assert {o["title"] for o in default_window.json()["obligations"]} == {"Близко"}

    wide_window = await client.get("/obligations/upcoming", params={"days": 20})
    assert {o["title"] for o in wide_window.json()["obligations"]} == {
        "Близко",
        "Далеко",
    }


async def test_upcoming_window_boundaries_inclusive(client, create_obligation):
    await create_obligation(title="Сегодня", next_payment_date=date.today())
    await create_obligation(
        title="Граница", next_payment_date=date.today() + timedelta(days=7)
    )

    response = await client.get("/obligations/upcoming")

    assert {o["title"] for o in response.json()["obligations"]} == {
        "Сегодня",
        "Граница",
    }


async def test_upcoming_excludes_non_active(client, create_obligation):
    await create_obligation(
        title="Отменённая",
        status=Status.cancelled,
        next_payment_date=date.today() + timedelta(days=2),
    )

    response = await client.get("/obligations/upcoming")

    assert response.json()["obligations"] == []
    assert response.json()["renewal_alerts"] == []
