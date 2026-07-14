from datetime import date, timedelta

PAYLOAD = {
    "title": "Yandex.plus",
    "amount": "399.00",
    "currency": "RUB",
    "category": "subscription",
    "recurrence": "monthly",
}


async def test_create_active(client):
    payload = PAYLOAD | {"next_payment_date": str(date.today() + timedelta(days=5))}
    response = await client.post("/obligations", json=payload)

    assert response.status_code == 201
    body = response.json()
    obligation = body["obligation"]
    assert obligation["status"] == "active"
    assert obligation["title"] == "Yandex.plus"
    assert obligation["id"]
    assert obligation["created_at"]
    assert obligation["updated_at"]
    assert body["warning"] is None


async def test_create_with_past_date_becomes_expired_not_error(client):
    payload = PAYLOAD | {"next_payment_date": str(date.today() - timedelta(days=30))}
    response = await client.post("/obligations", json=payload)

    assert response.status_code == 201
    assert response.json()["obligation"]["status"] == "expired"


async def test_create_today_is_active(client):
    payload = PAYLOAD | {"next_payment_date": str(date.today())}
    response = await client.post("/obligations", json=payload)

    assert response.status_code == 201
    assert response.json()["obligation"]["status"] == "active"


async def test_duplicate_active_title_returns_warning(client):
    payload = PAYLOAD | {"next_payment_date": str(date.today() + timedelta(days=5))}
    first = await client.post("/obligations", json=payload)
    assert first.json()["warning"] is None

    duplicate = await client.post(
        "/obligations", json=payload | {"title": "yandex.plus"}
    )

    assert duplicate.status_code == 201, "дубль — это не ошибка"
    assert duplicate.json()["warning"] == (
        "Активное обязательство с таким названием уже существует"
    )

    listing = await client.get("/obligations")
    assert len(listing.json()) == 2, "обе записи должны сохраниться"


async def test_duplicate_of_non_active_has_no_warning(client, create_obligation):
    from app.models import Status

    await create_obligation(title="Netflix", status=Status.cancelled)

    payload = PAYLOAD | {
        "title": "Netflix",
        "next_payment_date": str(date.today() + timedelta(days=5)),
    }
    response = await client.post("/obligations", json=payload)

    assert response.status_code == 201
    assert response.json()["warning"] is None


async def test_create_validation_errors(client):
    response = await client.post(
        "/obligations",
        json={
            "title": "X",
            "amount": "-5",
            "currency": "рубли",
            "category": "unknown",
            "next_payment_date": "not-a-date",
        },
    )
    assert response.status_code == 422
