from datetime import datetime, date, timedelta
from sqlalchemy import select, and_, or_, func
from database.db import async_session
from database.models import Task


async def add_task(user_id: int, text: str, due_date: datetime | None = None, category: str = "general") -> Task:
    async with async_session() as session:
        task = Task(user_id=user_id, text=text, due_date=due_date, category=category)
        session.add(task)
        await session.commit()
        await session.refresh(task)
        return task


async def get_user_tasks(user_id: int, only_active: bool = True, category: str | None = None) -> list[Task]:
    async with async_session() as session:
        q = select(Task).where(Task.user_id == user_id)
        if only_active:
            q = q.where(Task.is_done == False)
        if category:
            q = q.where(Task.category == category)
        q = q.order_by(Task.due_date.asc().nulls_last(), Task.created_at.asc())
        result = await session.execute(q)
        return list(result.scalars().all())


async def search_tasks(user_id: int, query: str) -> list[Task]:
    async with async_session() as session:
        q = select(Task).where(
            and_(Task.user_id == user_id, Task.is_done == False,
                 Task.text.ilike(f"%{query}%"))
        ).order_by(Task.created_at.desc())
        result = await session.execute(q)
        return list(result.scalars().all())


async def get_today_tasks(user_id: int) -> tuple[list[Task], list[Task]]:
    tasks = await get_user_tasks(user_id, only_active=True)
    today = date.today()
    today_tasks, overdue_tasks = [], []
    for t in tasks:
        if t.due_date:
            if t.due_date.date() == today:
                today_tasks.append(t)
            elif t.due_date.date() < today:
                overdue_tasks.append(t)
    return today_tasks, overdue_tasks


async def get_deadline_tasks(user_id: int) -> tuple[list[Task], list[Task]]:
    """Задачи на сегодня и завтра для уведомлений."""
    tasks = await get_user_tasks(user_id, only_active=True)
    today = date.today()
    tomorrow = today + timedelta(days=1)
    due_today, due_tomorrow = [], []
    for t in tasks:
        if t.due_date:
            if t.due_date.date() == today:
                due_today.append(t)
            elif t.due_date.date() == tomorrow:
                due_tomorrow.append(t)
    return due_today, due_tomorrow


async def get_task_stats(user_id: int) -> dict:
    async with async_session() as session:
        week_ago = datetime.now() - timedelta(days=7)
        total_active = (await session.execute(
            select(func.count()).where(and_(Task.user_id == user_id, Task.is_done == False))
        )).scalar()
        done_week = (await session.execute(
            select(func.count()).where(and_(
                Task.user_id == user_id, Task.is_done == True,
                Task.done_at >= week_ago
            ))
        )).scalar()
        overdue = (await session.execute(
            select(func.count()).where(and_(
                Task.user_id == user_id, Task.is_done == False,
                Task.due_date < datetime.now(), Task.due_date.is_not(None)
            ))
        )).scalar()
        total_done = (await session.execute(
            select(func.count()).where(and_(Task.user_id == user_id, Task.is_done == True))
        )).scalar()
        return {
            "active": total_active or 0,
            "done_week": done_week or 0,
            "overdue": overdue or 0,
            "total_done": total_done or 0,
        }


async def complete_task(task_id: int, user_id: int) -> bool:
    async with async_session() as session:
        result = await session.execute(
            select(Task).where(and_(Task.id == task_id, Task.user_id == user_id))
        )
        task = result.scalar_one_or_none()
        if task:
            task.is_done = True
            task.done_at = datetime.now()
            await session.commit()
            return True
        return False


async def delete_task(task_id: int, user_id: int) -> bool:
    async with async_session() as session:
        result = await session.execute(
            select(Task).where(and_(Task.id == task_id, Task.user_id == user_id))
        )
        task = result.scalar_one_or_none()
        if task:
            await session.delete(task)
            await session.commit()
            return True
        return False
