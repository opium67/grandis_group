from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from database.models import User, Role
from keyboards.main_menu import (
    ALL_REPLY_BUTTONS, TRANSLATOR_LANG_MAP,
    BTN_BACK, BTN_SEARCH, BTN_DIGEST, BTN_TASKS, BTN_REMINDERS,
    BTN_NOTES, BTN_CALCULATOR, BTN_TRANSLATOR, BTN_USERS, BTN_BROADCAST,
    BTN_ADD_TASK, BTN_ADD_REMINDER, BTN_ADD_NOTE, BTN_NEW_CALC,
    get_reply_keyboard, get_tasks_keyboard, get_reminders_keyboard,
    get_notes_keyboard, get_calculator_keyboard, get_translator_keyboard,
    get_search_keyboard,
)

router = Router()


@router.message(F.text.in_(ALL_REPLY_BUTTONS))
async def handle_nav(message: Message, user: User, role: Role, state: FSMContext):
    await state.clear()  # сбрасываем любой FSM-стейт перед навигацией
    text = message.text

    # ── Возврат в главное меню ──────────────────────────────────
    if text == BTN_BACK:
        await message.answer(
            "Главное меню:",
            reply_markup=get_reply_keyboard(role),
        )
        return

    # ── Главная навигация ───────────────────────────────────────
    if text == BTN_DIGEST:
        from handlers.digest import _digest_text
        wait = await message.answer("⏳")
        digest = await _digest_text(user_id=message.from_user.id)
        await wait.delete()
        await message.answer(digest, parse_mode="HTML")
        return

    if text == BTN_TASKS:
        from handlers.tasks import show_tasks
        await message.answer("📋 Задачи:", reply_markup=get_tasks_keyboard())
        await show_tasks(message, user)
        return

    if text == BTN_REMINDERS:
        from handlers.reminders import show_reminders
        await message.answer("⏰ Напоминания:", reply_markup=get_reminders_keyboard())
        await show_reminders(message, user)
        return

    if text == BTN_NOTES:
        from handlers.notes import show_notes
        await message.answer("📝 Заметки:", reply_markup=get_notes_keyboard())
        await show_notes(message, user)
        return

    if text == BTN_CALCULATOR:
        await message.answer(
            "💰 <b>Калькулятор цен</b>\n\nВыбери валюту:",
            reply_markup=get_calculator_keyboard(),
            parse_mode="HTML",
        )
        from handlers.calculator import CalcState
        await state.set_state(CalcState.waiting_direction)
        return

    if text == BTN_TRANSLATOR:
        await message.answer(
            "🌐 <b>Переводчик</b>\n\nВыбери направление:",
            reply_markup=get_translator_keyboard(),
            parse_mode="HTML",
        )
        from handlers.translator import TranslateState
        await state.set_state(TranslateState.choosing_lang)
        return

    if text in TRANSLATOR_LANG_MAP:
        src, tgt = TRANSLATOR_LANG_MAP[text]
        await state.update_data(src=src, tgt=tgt)
        await message.answer(
            f"🌐 <b>{text}</b>\n\nВведи текст для перевода:",
            parse_mode="HTML",
        )
        from handlers.translator import TranslateState
        await state.set_state(TranslateState.waiting_text)
        return

    if text == BTN_SEARCH:
        await message.answer(
            "🔍 <b>Поиск IKEA Poland</b>\n\nВведи название или артикул:",
            reply_markup=get_search_keyboard(),
            parse_mode="HTML",
        )
        from handlers.search import SearchState
        await state.set_state(SearchState.waiting_for_query)
        return

    # ── Только OWNER ────────────────────────────────────────────
    if role != Role.OWNER:
        return

    if text == BTN_USERS:
        from database.db import get_all_users
        users = await get_all_users()
        if not users:
            await message.answer("👥 Пользователей пока нет.")
            return
        lines = ["👥 <b>Список пользователей:</b>\n"]
        for u in users:
            icon = "👑" if u.role == Role.OWNER else "💼"
            name = u.full_name or "Без имени"
            uname = f"@{u.username}" if u.username else "без username"
            lines.append(f"{icon} {name} ({uname})\n   ID: <code>{u.telegram_id}</code>")
        await message.answer("\n".join(lines), parse_mode="HTML")
        return

    if text == BTN_BROADCAST:
        from handlers.admin import BroadcastState
        await message.answer(
            "📢 <b>Рассылка</b>\n\nНапиши сообщение — отправлю всем.\n/cancel для отмены.",
            parse_mode="HTML",
        )
        await state.set_state(BroadcastState.waiting_message)
        return


# ── Секционные кнопки (➕, 🔄) — активны в любом дефолтном состоянии ──

@router.message(F.text == BTN_ADD_TASK)
async def nav_add_task(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("➕ <b>Новая задача</b>\n\nНапиши текст задачи:", parse_mode="HTML")
    from handlers.tasks import TaskState
    await state.set_state(TaskState.waiting_text)


@router.message(F.text == BTN_ADD_REMINDER)
async def nav_add_reminder(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("➕ <b>Новое напоминание</b>\n\nНапиши текст:", parse_mode="HTML")
    from handlers.reminders import ReminderState
    await state.set_state(ReminderState.waiting_text)


@router.message(F.text == BTN_ADD_NOTE)
async def nav_add_note(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "➕ <b>Новая заметка</b>\n\nМожно добавить заголовок:\n<i>Заголовок: текст</i>",
        parse_mode="HTML",
    )
    from handlers.notes import NoteState
    await state.set_state(NoteState.waiting_text)


@router.message(F.text == BTN_NEW_CALC)
async def nav_new_calc(message: Message, state: FSMContext):
    await state.clear()
    from keyboards.main_menu import get_calculator_keyboard
    await message.answer(
        "💱 <b>Конвертер валют</b>\n\nВыбери направление:",
        reply_markup=get_calculator_keyboard(),
        parse_mode="HTML",
    )
    from handlers.calculator import CalcState
    await state.set_state(CalcState.waiting_direction)


