from sqlalchemy import select, and_
from database.db import async_session
from database.models import IkeaWatchlist


async def add_to_watchlist(user_id: int, query: str, name: str | None, article: str | None,
                           price: float | None, url: str | None) -> IkeaWatchlist:
    async with async_session() as session:
        item = IkeaWatchlist(
            user_id=user_id, query=query, name=name,
            article=article, last_price=price, url=url,
        )
        session.add(item)
        await session.commit()
        await session.refresh(item)
        return item


async def get_watchlist(user_id: int) -> list[IkeaWatchlist]:
    async with async_session() as session:
        result = await session.execute(
            select(IkeaWatchlist).where(IkeaWatchlist.user_id == user_id)
            .order_by(IkeaWatchlist.created_at.desc())
        )
        return list(result.scalars().all())


async def get_all_watchlist() -> list[IkeaWatchlist]:
    async with async_session() as session:
        result = await session.execute(select(IkeaWatchlist))
        return list(result.scalars().all())


async def update_watchlist_price(item_id: int, price: float):
    async with async_session() as session:
        result = await session.execute(
            select(IkeaWatchlist).where(IkeaWatchlist.id == item_id)
        )
        item = result.scalar_one_or_none()
        if item:
            item.last_price = price
            await session.commit()


async def remove_from_watchlist(item_id: int, user_id: int) -> bool:
    async with async_session() as session:
        result = await session.execute(
            select(IkeaWatchlist).where(
                and_(IkeaWatchlist.id == item_id, IkeaWatchlist.user_id == user_id)
            )
        )
        item = result.scalar_one_or_none()
        if item:
            await session.delete(item)
            await session.commit()
            return True
        return False
