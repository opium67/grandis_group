from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy import select
from database.models import Base, User, Role
from config import settings

engine = create_async_engine(settings.DATABASE_URL, echo=False)
async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def _migrate(conn):
    """Добавляет новые столбцы в существующие таблицы если их нет."""
    migrations = [
        ("reminders",  "repeat",   "VARCHAR DEFAULT 'none'"),
        ("tasks",      "category", "VARCHAR(50) DEFAULT 'general'"),
        ("tasks",      "done_at",  "DATETIME"),
        ("notes",      "category", "VARCHAR(50) DEFAULT 'general'"),
    ]
    for table, column, definition in migrations:
        try:
            await conn.execute(
                __import__("sqlalchemy").text(
                    f"ALTER TABLE {table} ADD COLUMN {column} {definition}"
                )
            )
        except Exception:
            pass  # столбец уже существует


async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await _migrate(conn)


async def get_or_create_user(telegram_id: int, username: str | None, full_name: str) -> User:
    async with async_session() as session:
        result = await session.execute(select(User).where(User.telegram_id == telegram_id))
        user = result.scalar_one_or_none()
        expected_role = Role.OWNER if telegram_id == settings.OWNER_ID else Role.MANAGEMENT

        if user is None:
            user = User(telegram_id=telegram_id, username=username, full_name=full_name, role=expected_role)
            session.add(user)
            await session.commit()
            await session.refresh(user)
        elif user.role != expected_role and telegram_id == settings.OWNER_ID:
            user.role = expected_role
            await session.commit()
            await session.refresh(user)

        return user


async def get_user(telegram_id: int) -> User | None:
    async with async_session() as session:
        result = await session.execute(select(User).where(User.telegram_id == telegram_id))
        return result.scalar_one_or_none()


async def set_user_role(telegram_id: int, role: Role) -> bool:
    async with async_session() as session:
        result = await session.execute(select(User).where(User.telegram_id == telegram_id))
        user = result.scalar_one_or_none()
        if user:
            user.role = role
            await session.commit()
            return True
        return False


async def get_all_users() -> list[User]:
    async with async_session() as session:
        result = await session.execute(select(User))
        return list(result.scalars().all())
