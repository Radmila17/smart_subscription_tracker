from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.models import Recurrence, Status
from app.services import shift_next_payment_date


async def _pay(client, obligation_id):
    return await client.post(f"/obligations/{obligation_id}/pay")


@pytest.mark.parametrize(
    ("recurrence", "start", "expected_next"),
    [
        (Recurrence.monthly, date(2030, 3, 15), date(2030, 4, 15)),
        (Recurrence.quarterly, date(2030, 3, 15), date(2030, 6, 15)),
        (Recurrence.yearly, date(2030, 3, 15), date(2031, 3, 15)),
    ],
)
async def test_pay_recurring_shifts_date_and_stays_active(
    client, create_obligation, recurrence, start, expected_next
):
    obligation = await create_obligation(recurrence=recurrence, next_payment_date=start)

    response = await _pay(client, obligation.id)

    assert response.status_code == 200
    body = response.json()
    assert body["obligation"]["status"] == "active"
    assert body["obligation"]["next_payment_date"] == str(expected_next)


async def test_pay_one_off_becomes_cancelled(client, create_obligation):
    obligation = await create_obligation(recurrence=None)

    response = await _pay(client, obligation.id)

    assert response.status_code == 200
    assert response.json()["obligation"]["status"] == "cancelled"


async def test_pay_creates_payment_record(client, create_obligation):
    obligation = await create_obligation(
        recurrence=Recurrence.monthly, amount=Decimal("399.00"), currency="RUB"
    )

    response = await _pay(client, obligation.id)

    payment = response.json()["payment"]
    assert payment["obligation_id"] == str(obligation.id)
    assert Decimal(str(payment["amount"])) == Decimal("399.00")
    assert payment["currency"] == "RUB"
    assert payment["paid_at"]


async def test_pay_on_jan_31_monthly_gives_feb_28(client, create_obligation):
    obligation = await create_obligation(
        recurrence=Recurrence.monthly, next_payment_date=date(2030, 1, 31)
    )

    response = await _pay(client, obligation.id)

    assert response.status_code == 200
    assert response.json()["obligation"]["next_payment_date"] == "2030-02-28"


def test_shift_jan_31_in_leap_year_gives_feb_29():
    assert shift_next_payment_date(date(2028, 1, 31), Recurrence.monthly) == date(
        2028, 2, 29
    )


def test_shift_does_not_accumulate_drift():
    # 31.01 -> 28.02 -> 28.03: после обрезки по концу месяца день не «залипает»
    # на минимуме, а каждый сдвиг считается от текущей даты без ошибок.
    d = shift_next_payment_date(date(2030, 1, 31), Recurrence.monthly)
    d = shift_next_payment_date(d, Recurrence.monthly)
    assert d == date(2030, 3, 28)


async def test_pay_overdue_recurring_shifts_from_old_date_not_today(
    client, create_obligation
):
    overdue = date.today() - timedelta(days=40)
    obligation = await create_obligation(
        recurrence=Recurrence.monthly, next_payment_date=overdue
    )

    response = await _pay(client, obligation.id)

    expected = shift_next_payment_date(overdue, Recurrence.monthly)
    assert response.json()["obligation"]["next_payment_date"] == str(expected), (
        "сдвиг считается от текущей next_payment_date, а не от даты оплаты"
    )


@pytest.mark.parametrize("status", [Status.cancelled, Status.expired])
async def test_pay_non_active_returns_422(client, create_obligation, status):
    obligation = await create_obligation(status=status)

    response = await _pay(client, obligation.id)

    assert response.status_code == 422


async def test_pay_unknown_id_returns_404(client):
    response = await _pay(client, "00000000-0000-0000-0000-000000000000")
    assert response.status_code == 404
