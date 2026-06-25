from datetime import datetime
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from database.models import User, RepeatType
from database.reminders_db import add_reminder, get_user_reminders, delete_reminder
from services.time_parser import parse_reminder_time, extract_reminder_text

router = Router()


class ReminderState(StatesGroup):
    waiting_text = State()
    waiting_time = State()
    waiting_repeat = State()


def repeat_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="1️⃣ Разово", callback_data="rep_none"),
            InlineKeyboardButton(text="📅 Ежедневно", callback_data="rep_daily"),
        ],
        [
            InlineKeyboardButton(text="💼 По будням", callback_data="rep_weekdays"),
            InlineKeyboardButton(text="📆 Еженедельно", callback_data="rep_weekly"),
        ],
        [InlineKeyboardButton(text="🗓 Ежемесячно", callback_data="rep_monthly")],
    ])


def build_reminders_keyboard(reminders: list) -> InlineKeyboardMarkup | None:
    if not reminders:
        return None
    buttons = []
    for r in reminders:
        time_str = r.remind_at.strftime("%d.%m %H:%M")
        label = f"🗑 {time_str} — {r.text[:35]}"
        buttons.append([InlineKeyboardButton(text=label, callback_data=f"rem_del_{r.id}")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


async def show_reminders(target, user: User, edit: bool = False):
    reminders = await get_user_reminders(user.telegram_id)

    if not reminders:
        text = (
            "⏰ <b>Напоминания</b>\n\n"
            "Активных напоминаний нет. Нажми <b>➕ Новое напоминание</b>!"
        )
    else:
        lines = ["⏰ <b>Активные напоминания:</b>\n"]
        for r in reminders:
            time_str = r.remind_at.strftime("%d.%m.%Y в %H:%M")
            lines.append(f"🔔 <b>{time_str}</b>\n    {r.text}")
        lines.append("\n<i>Нажми на напоминание ниже чтобы удалить</i>")
        text = "\n".join(lines)

    kb = build_reminders_keyboard(reminders)
    if edit and hasattr(target, "message"):
        await target.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
    elif edit:
        await target.edit_text(text, reply_markup=kb, parse_mode="HTML")
    else:
        await target.answer(text, reply_markup=kb, parse_mode="HTML")


@router.message(Command("reminders"))
async def cmd_reminders(message: Message, user: User):
    await show_reminders(message, user)


@router.callback_query(lambda c: c.data == "reminders")
async def cb_reminders(callback: CallbackQuery, user: User):
    await show_reminders(callback, user, edit=True)
    await callback.answer()


@router.callback_query(lambda c: c.data == "rem_add")
async def cb_rem_add(callback: CallbackQuery, state: FSMContext):
    await callback.message.edit_text(
        "➕ <b>Новое напоминание</b>\n\n"
        "Напиши текст напоминания:",
        parse_mode="HTML",
    )
    await state.set_state(ReminderState.waiting_text)
    await callback.answer()


@router.message(ReminderState.waiting_text, F.text)
async def process_reminder_text(message: Message, state: FSMContext):
    await state.update_data(text=message.text.strip())
    await message.answer(
        "⏰ <b>Когда напомнить?</b>\n\n"
        "Примеры:\n"
        "• <code>через 30 минут</code>\n"
        "• <code>через 2 часа</code>\n"
        "• <code>сегодня в 18:00</code>\n"
        "• <code>завтра в 9:00</code>\n"
        "• <code>в пятницу в 15:00</code>\n"
        "• <code>25.07 в 10:00</code>",
        parse_mode="HTML",
    )
    await state.set_state(ReminderState.waiting_time)


@router.message(ReminderState.waiting_time, F.text)
async def process_reminder_time(message: Message, state: FSMContext, user: User):
    data = await state.get_data()
    remind_at = parse_reminder_time(message.text.strip())

    if remind_at is None:
        await message.answer(
            "❌ Не понял время. Попробуй:\n"
            "<code>через 30 минут</code>, <code>завтра в 10:00</code>, <code>в пятницу в 15:00</code>",
            parse_mode="HTML",
        )
        return

    if remind_at <= datetime.now():
        await message.answer("❌ Время уже прошло. Укажи будущее время.")
        return

    await state.update_data(remind_at=remind_at.isoformat())
    time_str = remind_at.strftime("%d.%m.%Y в %H:%M")
    await message.answer(
        f"🔁 <b>Повторять напоминание?</b>\n\n"
        f"🔔 <b>{time_str}</b> — {data['text']}",
        reply_markup=repeat_keyboard(),
        parse_mode="HTML",
    )
    await state.set_state(ReminderState.waiting_repeat)


REPEAT_MAP = {
    "rep_none":     RepeatType.NONE,
    "rep_daily":    RepeatType.DAILY,
    "rep_weekdays": RepeatType.WEEKDAYS,
    "rep_weekly":   RepeatType.WEEKLY,
    "rep_monthly":  RepeatType.MONTHLY,
}
REPEAT_LABELS = {
    RepeatType.NONE:     "разово",
    RepeatType.DAILY:    "ежедневно 📅",
    RepeatType.WEEKDAYS: "по будням 💼",
    RepeatType.WEEKLY:   "еженедельно 📆",
    RepeatType.MONTHLY:  "ежемесячно 🗓",
}


@router.callback_query(lambda c: c.data in REPEAT_MAP)
async def cb_repeat_select(callback: CallbackQuery, state: FSMContext, user: User):
    data = await state.get_data()
    await state.clear()
    repeat = REPEAT_MAP[callback.data]
    remind_at = datetime.fromisoformat(data["remind_at"])
    await add_reminder(user.telegram_id, data["text"], remind_at, repeat)
    time_str = remind_at.strftime("%d.%m.%Y в %H:%M")
    label = REPEAT_LABELS[repeat]
    await callback.message.edit_text(
        f"✅ <b>Напоминание создано!</b>\n\n"
        f"🔔 <b>{time_str}</b> ({label})\n"
        f"📝 {data['text']}",
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(lambda c: c.data.startswith("rem_del_"))
async def cb_rem_delete(callback: CallbackQuery, user: User):
    rem_id = int(callback.data.split("_")[-1])
    await delete_reminder(rem_id, user.telegram_id)
    await callback.answer("🗑 Напоминание удалено", show_alert=True)
    await show_reminders(callback, user, edit=True)


async def create_reminder_from_text(user_id: int, full_text: str) -> str | None:
    """Создать напоминание из произвольного текста. Возвращает строку-подтверждение или None."""
    reminder_text, time_part = extract_reminder_text(full_text)

    if not time_part:
        return None

    remind_at = parse_reminder_time(time_part)
    if remind_at is None or remind_at <= datetime.now():
        return None

    await add_reminder(user_id, reminder_text, remind_at)
    time_str = remind_at.strftime("%d.%m.%Y в %H:%M")
    return f"✅ <b>Напоминание создано!</b>\n🔔 <b>{time_str}</b>\n📝 {reminder_text}"
