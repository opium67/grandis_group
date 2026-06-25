from aiogram import Router, Bot, F
from aiogram.filters import Filter
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from database.models import User, Role
from database.db import get_all_users, set_user_role
from keyboards.main_menu import get_admin_users_menu, get_back_button

router = Router()


class IsOwner(Filter):
    async def __call__(self, event: Message | CallbackQuery, role: Role) -> bool:
        return role == Role.OWNER


class BroadcastState(StatesGroup):
    waiting_message = State()


@router.callback_query(IsOwner(), lambda c: c.data == "admin_users")
async def cb_admin_users(callback: CallbackQuery):
    await callback.message.edit_text(
        "👥 <b>Управление пользователями</b>",
        reply_markup=get_admin_users_menu(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(IsOwner(), lambda c: c.data == "admin_list_users")
async def cb_list_users(callback: CallbackQuery):
    users = await get_all_users()
    if not users:
        text = "👥 Пользователей пока нет."
    else:
        lines = ["👥 <b>Список пользователей:</b>\n"]
        for u in users:
            role_icon = "👑" if u.role == Role.OWNER else "💼"
            name = u.full_name or "Без имени"
            username = f"@{u.username}" if u.username else "без username"
            lines.append(f"{role_icon} {name} ({username})\n   ID: <code>{u.telegram_id}</code>")
        text = "\n".join(lines)
    await callback.message.edit_text(text, reply_markup=get_back_button("admin_users"), parse_mode="HTML")
    await callback.answer()


@router.callback_query(IsOwner(), lambda c: c.data == "admin_broadcast")
async def cb_broadcast(callback: CallbackQuery, state: FSMContext):
    await callback.message.edit_text(
        "📢 <b>Рассылка всем пользователям</b>\n\n"
        "Напиши сообщение — я отправлю всем кто использует бота.\n"
        "Поддерживается HTML-форматирование.\n\n"
        "Отправь /cancel для отмены.",
        parse_mode="HTML",
    )
    await state.set_state(BroadcastState.waiting_message)
    await callback.answer()


@router.message(IsOwner(), BroadcastState.waiting_message, F.text)
async def process_broadcast(message: Message, state: FSMContext, bot: Bot):
    if message.text == "/cancel":
        await state.clear()
        await message.answer("❌ Рассылка отменена.")
        return

    await state.clear()
    users = await get_all_users()
    sent = 0
    failed = 0

    status_msg = await message.answer(f"📢 Отправляю {len(users)} пользователям...")

    for user in users:
        try:
            await bot.send_message(
                user.telegram_id,
                f"📢 <b>Сообщение от Grandis Group:</b>\n\n{message.text}",
                parse_mode="HTML",
            )
            sent += 1
        except Exception:
            failed += 1

    await status_msg.edit_text(
        f"✅ <b>Рассылка завершена</b>\n\n"
        f"✉️ Отправлено: {sent}\n"
        f"❌ Ошибок: {failed}",
        parse_mode="HTML",
    )


@router.callback_query(IsOwner(), lambda c: c.data == "admin_settings")
async def cb_admin_settings(callback: CallbackQuery):
    await callback.message.edit_text(
        "⚙️ <b>Настройки бота</b>\n\n🚧 В разработке.",
        reply_markup=get_back_button(),
        parse_mode="HTML",
    )
    await callback.answer()
