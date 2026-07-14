from datetime import date

from dateutil.relativedelta import relativedelta
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Obligation, Recurrence, Status

RECURRENCE_DELTAS = {
    Recurrence.monthly: relativedelta(months=1),
    Recurrence.quarterly: relativedelta(months=3),
    Recurrence.yearly: relativedelta(years=1),
}

DUPLICATE_WARNING = "Активное обязательство с таким названием уже существует"


def shift_next_payment_date(current: date, recurrence: Recurrence) -> date:
    """Сдвигает дату от ТЕКУЩЕЙ next_payment_date (не от даты оплаты),
    чтобы при просрочке не накапливалось смещение.

    relativedelta корректно обрезает день по концу месяца:
    31.01 + 1 месяц = 28.02 (29.02 в високосный год).
    """
    return current + RECURRENCE_DELTAS[recurrence]


async def apply_lazy_expiry(session: AsyncSession, today: date | None = None) -> None:
    """Переводит просроченные РАЗОВЫЕ обязательства в expired.

    Рекуррентные (recurrence != null) не трогаем: устаревшая дата значит
    лишь то, что пользователь не отметил оплату, — подписка продолжает
    действовать, пока её явно не отменили.
    """
    today = today or date.today()
    await session.execute(
        update(Obligation)
        .where(
            Obligation.status == Status.active,
            Obligation.next_payment_date < today,
            Obligation.recurrence.is_(None),
        )
        .values(status=Status.expired)
        .execution_options(synchronize_session=False)
    )
    await session.commit()


async def has_active_duplicate(session: AsyncSession, title: str) -> bool:
    result = await session.execute(
        select(Obligation.id)
        .where(Obligation.status == Status.active, Obligation.title.ilike(title))
        .limit(1)
    )
    return result.first() is not None
