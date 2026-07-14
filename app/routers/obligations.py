import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.models import Category, Obligation, Payment, Status
from app.schemas import (
    ObligationCreate,
    ObligationCreateResponse,
    ObligationOut,
    PayResponse,
    UpcomingResponse,
)
from app.services import (
    DUPLICATE_WARNING,
    apply_lazy_expiry,
    has_active_duplicate,
    shift_next_payment_date,
)
from app.sse import broadcaster

router = APIRouter(prefix="/obligations", tags=["obligations"])


async def _get_obligation_or_404(
    session: AsyncSession, obligation_id: uuid.UUID
) -> Obligation:
    obligation = await session.get(Obligation, obligation_id)
    if obligation is None:
        raise HTTPException(status_code=404, detail="Обязательство не найдено")
    return obligation


@router.post(
    "",
    status_code=201,
    response_model=ObligationCreateResponse,
    summary="Создать обязательство",
)
async def create_obligation(
    payload: ObligationCreate, session: AsyncSession = Depends(get_session)
) -> ObligationCreateResponse:
    """Дата в прошлом — не ошибка: запись создаётся сразу со статусом expired
    (AI-модуль может добавить обязательство постфактум по старому чеку).

    Дубль по title (без учёта регистра) среди active — тоже не ошибка:
    запись создаётся, но в ответ добавляется warning.
    """
    warning = None
    if await has_active_duplicate(session, payload.title):
        warning = DUPLICATE_WARNING

    status = (
        Status.expired if payload.next_payment_date < date.today() else Status.active
    )
    obligation = Obligation(**payload.model_dump(), status=status)
    session.add(obligation)
    await session.commit()
    await session.refresh(obligation)
    return ObligationCreateResponse(
        obligation=ObligationOut.model_validate(obligation), warning=warning
    )


@router.get(
    "",
    response_model=list[ObligationOut],
    summary="Список обязательств (с lazy expiry)",
)
async def list_obligations(
    category: Category | None = None,
    status: Status | None = None,
    session: AsyncSession = Depends(get_session),
) -> list[ObligationOut]:
    await apply_lazy_expiry(session)

    stmt = select(Obligation).order_by(Obligation.next_payment_date.asc())
    if category is not None:
        stmt = stmt.where(Obligation.category == category)
    if status is not None:
        stmt = stmt.where(Obligation.status == status)

    obligations = (await session.execute(stmt)).scalars().all()
    return [ObligationOut.model_validate(o) for o in obligations]


@router.get(
    "/upcoming",
    response_model=UpcomingResponse,
    summary="Платежи в окне [today, today + days]",
)
async def upcoming(
    days: int = Query(default=7, ge=0, le=3650),
    session: AsyncSession = Depends(get_session),
) -> UpcomingResponse:
    await apply_lazy_expiry(session)

    today = date.today()
    window_end = today + timedelta(days=days)
    stmt = (
        select(Obligation)
        .where(
            Obligation.status == Status.active,
            Obligation.next_payment_date >= today,
            Obligation.next_payment_date <= window_end,
        )
        .order_by(Obligation.next_payment_date.asc())
    )
    obligations = (await session.execute(stmt)).scalars().all()

    totals: dict[str, Decimal] = {}
    for o in obligations:
        totals[o.currency] = totals.get(o.currency, Decimal("0")) + o.amount

    renewal_alerts = [
        o
        for o in obligations
        if o.category == Category.subscription and o.recurrence is not None
    ]

    return UpcomingResponse(
        obligations=[ObligationOut.model_validate(o) for o in obligations],
        totals=totals,
        renewal_alerts=renewal_alerts,
    )


@router.post(
    "/{obligation_id}/pay",
    response_model=PayResponse,
    summary="Зафиксировать оплату",
)
async def pay_obligation(
    obligation_id: uuid.UUID, session: AsyncSession = Depends(get_session)
) -> PayResponse:
    obligation = await _get_obligation_or_404(session, obligation_id)
    if obligation.status != Status.active:
        raise HTTPException(
            status_code=422,
            detail=(
                "Оплатить можно только активное обязательство "
                f"(текущий статус: {obligation.status.value})"
            ),
        )

    payment = Payment(
        obligation_id=obligation.id,
        amount=obligation.amount,
        currency=obligation.currency,
        paid_at=datetime.now(timezone.utc),
    )
    session.add(payment)

    if obligation.recurrence is None:
        obligation.status = Status.cancelled
    else:
        obligation.next_payment_date = shift_next_payment_date(
            obligation.next_payment_date, obligation.recurrence
        )

    await session.commit()
    await session.refresh(obligation)
    await session.refresh(payment)
    return PayResponse(obligation=obligation, payment=payment)


@router.patch(
    "/{obligation_id}/cancel",
    response_model=ObligationOut,
    summary="Отменить обязательство",
)
async def cancel_obligation(
    obligation_id: uuid.UUID, session: AsyncSession = Depends(get_session)
) -> ObligationOut:
    obligation = await _get_obligation_or_404(session, obligation_id)
    if obligation.status != Status.active:
        raise HTTPException(
            status_code=422,
            detail=(
                "Отменить можно только активное обязательство "
                f"(текущий статус: {obligation.status.value})"
            ),
        )

    obligation.status = Status.cancelled
    await session.commit()
    await session.refresh(obligation)
    return ObligationOut.model_validate(obligation)


@router.delete(
    "/{obligation_id}",
    status_code=204,
    summary="Удалить обязательство вместе с историей оплат",
)
async def delete_obligation(
    obligation_id: uuid.UUID, session: AsyncSession = Depends(get_session)
) -> None:
    obligation = await _get_obligation_or_404(session, obligation_id)

    await session.execute(
        delete(Payment).where(Payment.obligation_id == obligation.id)
    )
    await session.execute(delete(Obligation).where(Obligation.id == obligation.id))
    await session.commit()

    await broadcaster.publish({"type": "obligation_deleted", "id": str(obligation_id)})
