import asyncio

from sqlalchemy import select

from app.models import Payment, Recurrence, Status
from app.sse import broadcaster


async def test_delete_returns_204_and_removes_record(
    client, create_obligation, get_obligation
):
    obligation = await create_obligation()

    response = await client.delete(f"/obligations/{obligation.id}")

    assert response.status_code == 204
    assert await get_obligation(obligation.id) is None


async def test_delete_works_for_any_status(client, create_obligation):
    cancelled = await create_obligation(status=Status.cancelled)
    expired = await create_obligation(status=Status.expired)

    assert (await client.delete(f"/obligations/{cancelled.id}")).status_code == 204
    assert (await client.delete(f"/obligations/{expired.id}")).status_code == 204


async def test_delete_removes_related_payments(
    client, create_obligation, session_maker
):
    obligation = await create_obligation(recurrence=Recurrence.monthly)
    await client.post(f"/obligations/{obligation.id}/pay")

    response = await client.delete(f"/obligations/{obligation.id}")

    assert response.status_code == 204
    async with session_maker() as session:
        payments = (await session.execute(select(Payment))).scalars().all()
    assert payments == []


async def test_delete_publishes_sse_event(client, create_obligation):
    obligation = await create_obligation()
    queue = broadcaster.subscribe()
    try:
        await client.delete(f"/obligations/{obligation.id}")
        event = await asyncio.wait_for(queue.get(), timeout=1)
    finally:
        broadcaster.unsubscribe(queue)

    assert event == {"type": "obligation_deleted", "id": str(obligation.id)}


async def test_delete_unknown_id_returns_404(client):
    response = await client.delete(
        "/obligations/00000000-0000-0000-0000-000000000000"
    )
    assert response.status_code == 404
