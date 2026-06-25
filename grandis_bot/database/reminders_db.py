from datetime import datetime, timedelta
from sqlalchemy import select, and_
from database.db import async_session
from database.models import Reminder, RepeatType


async def add_reminder(user_id: int, text: str, remind_at: datetime,
                       repeat: RepeatType = RepeatType.NONE) -> Reminder:
    async with async_session() as session:
        reminder = Reminder(user_id=user_id, text=text, remind_at=remind_at, repeat=repeat)
        session.add(reminder)
        await session.commit()
        await session.refresh(reminder)
        return reminder


async def get_user_reminders(user_id: int) -> list[Reminder]:
    async with async_session() as session:
        result = await session.execute(
            select(Reminder)
            .where(and_(Reminder.user_id == user_id, Reminder.is_sent == False))
            .order_by(Reminder.remind_at.asc())
        )
        return list(result.scalars().all())


async def get_due_reminders() -> list[Reminder]:
    async with async_session() as session:
        now = datetime.now()
        result = await session.execute(
            select(Reminder).where(
                and_(Reminder.remind_at <= now, Reminder.is_sent == False)
            )
        )
        return list(result.scalars().all())


async def reschedule_reminder(reminder: Reminder):
    """Переносит повторяющееся напоминание на следующий раз."""
    async with async_session() as session:
        r = await session.get(Reminder, reminder.id)
        if not r:
            return
        now = datetime.now()
        base = r.remind_at
        if r.repeat == RepeatType.DAILY:
            while base <= now:
                base += timedelta(days=1)
        elif r.repeat == RepeatType.WEEKDAYS:
            base += timedelta(days=1)
            while base.weekday() >= 5:  # пропускаем сб/вс
                base += timedelta(days=1)
        elif r.repeat == RepeatType.WEEKLY:
            while base <= now:
                base += timedelta(weeks=1)
        elif r.repeat == RepeatType.MONTHLY:
            month = base.month + 1
            year = base.year + (month - 1) // 12
            month = ((month - 1) % 12) + 1
            try:
                base = base.replace(year=year, month=month)
            except ValueError:
                base = base.replace(year=year, month=month, day=28)
        r.remind_at = base
        r.is_sent = False
        await session.commit()


async def mark_reminder_sent(reminder_id: int):
    async with async_session() as session:
        result = await session.execute(select(Reminder).where(Reminder.id == reminder_id))
        reminder = result.scalar_one_or_none()
        if reminder:
            reminder.is_sent = True
            await session.commit()


async def delete_reminder(reminder_id: int, user_id: int) -> bool:
    async with async_session() as session:
        result = await session.execute(
            select(Reminder).where(and_(Reminder.id == reminder_id, Reminder.user_id == user_id))
        )
        reminder = result.scalar_one_or_none()
        if reminder:
            await session.delete(reminder)
            await session.commit()
            return True
        return False
