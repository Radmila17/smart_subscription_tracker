import pytest

from app.models import Status


async def test_cancel_active(client, create_obligation):
    obligation = await create_obligation()

    response = await client.patch(f"/obligations/{obligation.id}/cancel")

    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"


@pytest.mark.parametrize("status", [Status.cancelled, Status.expired])
async def test_cancel_non_active_returns_422(client, create_obligation, status):
    obligation = await create_obligation(status=status)

    response = await client.patch(f"/obligations/{obligation.id}/cancel")

    assert response.status_code == 422
    assert response.json()["detail"]


async def test_cancel_unknown_id_returns_404(client):
    response = await client.patch(
        "/obligations/00000000-0000-0000-0000-000000000000/cancel"
    )
    assert response.status_code == 404
