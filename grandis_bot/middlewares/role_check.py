from typing import Callable, Dict, Any, Awaitable
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, Message, CallbackQuery
from database.db import get_or_create_user
from database.models import Role


class RoleMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        user_tg = None

        if isinstance(event, Message):
            user_tg = event.from_user
        elif isinstance(event, CallbackQuery):
            user_tg = event.from_user

        if user_tg:
            user = await get_or_create_user(
                telegram_id=user_tg.id,
                username=user_tg.username,
                full_name=user_tg.full_name,
            )
            data["user"] = user
            data["role"] = user.role
            data["is_owner"] = user.role == Role.OWNER
            data["is_management"] = user.role == Role.MANAGEMENT

        return await handler(event, data)
