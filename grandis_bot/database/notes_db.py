from sqlalchemy import select, and_
from database.db import async_session
from database.models import Note


async def add_note(user_id: int, text: str, title: str | None = None) -> Note:
    async with async_session() as session:
        note = Note(user_id=user_id, text=text, title=title)
        session.add(note)
        await session.commit()
        await session.refresh(note)
        return note


async def get_user_notes(user_id: int) -> list[Note]:
    async with async_session() as session:
        result = await session.execute(
            select(Note).where(Note.user_id == user_id).order_by(Note.created_at.desc())
        )
        return list(result.scalars().all())


async def delete_note(note_id: int, user_id: int) -> bool:
    async with async_session() as session:
        result = await session.execute(
            select(Note).where(and_(Note.id == note_id, Note.user_id == user_id))
        )
        note = result.scalar_one_or_none()
        if note:
            await session.delete(note)
            await session.commit()
            return True
        return False


async def search_notes(user_id: int, query: str) -> list[Note]:
    notes = await get_user_notes(user_id)
    q = query.lower()
    return [n for n in notes if q in n.text.lower() or (n.title and q in n.title.lower())]
