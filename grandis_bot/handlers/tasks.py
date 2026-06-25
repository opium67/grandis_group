from datetime import datetime, timedelta, date
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from database.models import User
from database.tasks_db import add_task, get_user_tasks, complete_task, delete_task, search_tasks

router = Router()

MONTHS_RU = {
    "января": 1, "февраля": 2, "марта": 3, "апреля": 4,
    "мая": 5, "июня": 6, "июля": 7, "августа": 8,
    "сентября": 9, "октября": 10, "ноября": 11, "декабря": 12,
}


class TaskState(StatesGroup):
    waiting_text = State()
    waiting_date = State()


def parse_due_date(text: str) -> datetime | None:
    t = text.lower().strip()
    today = date.today()

    if t in ("сегодня", "today"):
        return datetime(today.year, today.month, today.day, 23, 59)
    if t in ("завтра", "tomorrow"):
        d = today + timedelta(days=1)
        return datetime(d.year, d.month, d.day, 23, 59)
    if t in ("послезавтра",):
        d = today + timedelta(days=2)
        return datetime(d.year, d.month, d.day, 23, 59)

    for fmt in ("%d.%m", "%d/%m", "%d.%m.%Y", "%d/%m/%Y"):
        try:
            parsed = datetime.strptime(t, fmt)
            year = today.year if "%Y" not in fmt else parsed.year
            return parsed.replace(year=year, hour=23, minute=59)
        except ValueError:
            pass

    parts = t.split()
    if len(parts) == 2 and parts[0].isdigit() and parts[1] in MONTHS_RU:
        try:
            return datetime(today.year, MONTHS_RU[parts[1]], int(parts[0]), 23, 59)
        except ValueError:
            pass

    return None


PAGE_SIZE = 8


def build_tasks_keyboard(tasks: list, page: int = 0, total: int = 0) -> InlineKeyboardMarkup | None:
    if not tasks:
        return None
    buttons = []
    for task in tasks:
        date_str = f" 📅{task.due_date.strftime('%d.%m')}" if task.due_date else ""
        label = f"⬜ {task.text[:38]}{date_str}"
        buttons.append([InlineKeyboardButton(text=label, callback_data=f"task_info_{task.id}")])

    total_pages = (total + PAGE_SIZE - 1) // PAGE_SIZE
    if total_pages > 1:
        nav = []
        if page > 0:
            nav.append(InlineKeyboardButton(text="◀️", callback_data=f"tasks_page_{page-1}"))
        nav.append(InlineKeyboardButton(text=f"{page+1}/{total_pages}", callback_data="noop"))
        if page < total_pages - 1:
            nav.append(InlineKeyboardButton(text="▶️", callback_data=f"tasks_page_{page+1}"))
        buttons.append(nav)

    return InlineKeyboardMarkup(inline_keyboard=buttons)


def build_task_actions(task_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Выполнено", callback_data=f"task_done_{task_id}"),
            InlineKeyboardButton(text="🗑 Удалить", callback_data=f"task_del_{task_id}"),
        ],
        [InlineKeyboardButton(text="◀️ К задачам", callback_data="tasks_list")],
    ])


async def show_tasks(target, user: User, edit: bool = False, page: int = 0):
    all_tasks = await get_user_tasks(user.telegram_id, only_active=True)

    if not all_tasks:
        text = "📋 <b>Задачи</b>\n\nАктивных задач нет. Нажми <b>➕ Новая задача</b>!"
        kb = None
    else:
        today = date.today()
        start = page * PAGE_SIZE
        page_tasks = all_tasks[start:start + PAGE_SIZE]
        total = len(all_tasks)
        lines = [f"📋 <b>Активные задачи ({total}):</b>\n"]
        for t in page_tasks:
            status = "🔴" if t.due_date and t.due_date.date() < today else "🟡"
            date_str = f" <i>(до {t.due_date.strftime('%d.%m')})</i>" if t.due_date else ""
            lines.append(f"{status} {t.text}{date_str}")
        text = "\n".join(lines)
        kb = build_tasks_keyboard(page_tasks, page=page, total=total)

    if edit and hasattr(target, "message"):
        await target.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
    elif edit:
        await target.edit_text(text, reply_markup=kb, parse_mode="HTML")
    else:
        await target.answer(text, reply_markup=kb, parse_mode="HTML")


@router.callback_query(lambda c: c.data.startswith("tasks_page_"))
async def cb_tasks_page(callback: CallbackQuery, user: User):
    page = int(callback.data.split("_")[-1])
    await show_tasks(callback, user, edit=True, page=page)
    await callback.answer()


@router.callback_query(lambda c: c.data == "noop")
async def cb_noop(callback: CallbackQuery):
    await callback.answer()


@router.message(Command("tasks"))
async def cmd_tasks(message: Message, user: User):
    await show_tasks(message, user)


@router.callback_query(lambda c: c.data == "tasks_list")
async def cb_tasks_list(callback: CallbackQuery, user: User):
    await show_tasks(callback, user, edit=True)
    await callback.answer()


@router.callback_query(lambda c: c.data == "task_add")
async def cb_task_add(callback: CallbackQuery, state: FSMContext):
    await callback.message.answer(
        "➕ <b>Новая задача</b>\n\nНапиши текст задачи:",
        parse_mode="HTML",
    )
    await state.set_state(TaskState.waiting_text)
    await callback.answer()


@router.message(TaskState.waiting_text, F.text)
async def process_task_text(message: Message, state: FSMContext):
    await state.update_data(text=message.text.strip())
    await message.answer(
        "📅 <b>Срок выполнения?</b>\n\n"
        "Напиши дату или отправь /skip:\n"
        "• <code>сегодня</code> / <code>завтра</code>\n"
        "• <code>25.06</code> / <code>25 июня</code>",
        parse_mode="HTML",
    )
    await state.set_state(TaskState.waiting_date)


@router.message(TaskState.waiting_date, F.text)
async def process_task_date(message: Message, state: FSMContext, user: User):
    data = await state.get_data()
    text_val = data["text"]
    due = None

    if message.text.strip() != "/skip":
        due = parse_due_date(message.text.strip())
        if due is None:
            await message.answer("❌ Не понял дату. Попробуй: <code>завтра</code>, <code>25.06</code> или /skip", parse_mode="HTML")
            return

    await state.clear()
    task = await add_task(user.telegram_id, text_val, due)
    date_str = f" до <b>{task.due_date.strftime('%d.%m.%Y')}</b>" if task.due_date else ""
    await message.answer(f"✅ Задача добавлена{date_str}:\n<i>{text_val}</i>", parse_mode="HTML")
    await show_tasks(message, user)


@router.message(TaskState.waiting_date, F.text == "/skip")
async def skip_task_date(message: Message, state: FSMContext, user: User):
    data = await state.get_data()
    await state.clear()
    await add_task(user.telegram_id, data["text"])
    await message.answer(f"✅ Задача добавлена:\n<i>{data['text']}</i>", parse_mode="HTML")
    await show_tasks(message, user)


@router.callback_query(lambda c: c.data.startswith("task_info_"))
async def cb_task_info(callback: CallbackQuery, user: User):
    task_id = int(callback.data.split("_")[-1])
    tasks = await get_user_tasks(user.telegram_id, only_active=True)
    task = next((t for t in tasks if t.id == task_id), None)

    if not task:
        await callback.answer("Задача не найдена", show_alert=True)
        return

    today = date.today()
    status = "⏳ В процессе"
    if task.due_date:
        if task.due_date.date() < today:
            status = "🔴 Просрочена"
        elif task.due_date.date() == today:
            status = "🟡 Срок сегодня"

    date_str = f"\n📅 Срок: <b>{task.due_date.strftime('%d.%m.%Y')}</b>" if task.due_date else ""
    text = f"📌 <b>{task.text}</b>\n{status}{date_str}"

    await callback.message.edit_text(text, reply_markup=build_task_actions(task_id), parse_mode="HTML")
    await callback.answer()


@router.callback_query(lambda c: c.data.startswith("task_done_"))
async def cb_task_done(callback: CallbackQuery, user: User):
    task_id = int(callback.data.split("_")[-1])
    await complete_task(task_id, user.telegram_id)
    await callback.answer("✅ Задача выполнена!", show_alert=True)
    await show_tasks(callback, user, edit=True)


@router.callback_query(lambda c: c.data.startswith("task_del_"))
async def cb_task_delete(callback: CallbackQuery, user: User):
    task_id = int(callback.data.split("_")[-1])
    await delete_task(task_id, user.telegram_id)
    await callback.answer("🗑 Удалено", show_alert=True)
    await show_tasks(callback, user, edit=True)
