import io
from datetime import datetime
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, BufferedInputFile
from database.models import User
from database.tasks_db import get_task_stats, get_user_tasks, search_tasks
from database.notes_db import get_user_notes, search_notes
from database.reminders_db import get_user_reminders

router = Router()


@router.message(Command("stats"))
async def cmd_stats(message: Message, user: User):
    stats = await get_task_stats(user.telegram_id)
    reminders = await get_user_reminders(user.telegram_id)
    notes = await get_user_notes(user.telegram_id)

    overdue_icon = "🔴" if stats["overdue"] > 0 else "✅"

    text = (
        "📊 <b>Статистика</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"📋 <b>Задачи:</b>\n"
        f"  • Активных: <b>{stats['active']}</b>\n"
        f"  {overdue_icon} Просроченных: <b>{stats['overdue']}</b>\n"
        f"  ✅ Выполнено за неделю: <b>{stats['done_week']}</b>\n"
        f"  🏆 Всего выполнено: <b>{stats['total_done']}</b>\n\n"
        f"⏰ <b>Напоминания:</b> {len(reminders)} активных\n"
        f"📝 <b>Заметки:</b> {len(notes)} шт.\n"
        "━━━━━━━━━━━━━━━━━━━━"
    )
    await message.answer(text, parse_mode="HTML")


@router.message(Command("find"))
async def cmd_find(message: Message, user: User):
    args = message.text.strip().split(maxsplit=1)
    if len(args) < 2 or not args[1].strip():
        await message.answer("🔎 Использование: /find <i>запрос</i>\n\nПример: /find склад", parse_mode="HTML")
        return

    query = args[1].strip()
    tasks_found = await search_tasks(user.telegram_id, query)
    notes_found = await search_notes(user.telegram_id, query)

    if not tasks_found and not notes_found:
        await message.answer(f"🔎 По запросу <b>«{query}»</b> ничего не найдено.", parse_mode="HTML")
        return

    lines = [f"🔎 <b>Результаты поиска «{query}»:</b>\n"]
    if tasks_found:
        lines.append(f"📋 <b>Задачи ({len(tasks_found)}):</b>")
        for t in tasks_found[:5]:
            date_str = f" (до {t.due_date.strftime('%d.%m')})" if t.due_date else ""
            lines.append(f"  • {t.text}{date_str}")
    if notes_found:
        lines.append(f"\n📝 <b>Заметки ({len(notes_found)}):</b>")
        for n in notes_found[:5]:
            title = f"<b>{n.title}</b> — " if n.title else ""
            lines.append(f"  • {title}{n.text[:60]}")

    await message.answer("\n".join(lines), parse_mode="HTML")


@router.message(Command("export"))
async def cmd_export(message: Message, user: User):
    try:
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment
    except ImportError:
        await message.answer("❌ Установи openpyxl: <code>pip install openpyxl</code>", parse_mode="HTML")
        return

    wait = await message.answer("📊 Формирую Excel...")

    wb = openpyxl.Workbook()

    # ── Задачи ──
    ws_tasks = wb.active
    ws_tasks.title = "Задачи"
    headers = ["Текст", "Категория", "Дедлайн", "Статус", "Создана"]
    for col, h in enumerate(headers, 1):
        cell = ws_tasks.cell(row=1, column=col, value=h)
        cell.font = Font(bold=True)
        cell.fill = PatternFill("solid", fgColor="366092")
        cell.font = Font(bold=True, color="FFFFFF")

    tasks = await get_user_tasks(user.telegram_id, only_active=False)
    for row, t in enumerate(tasks, 2):
        ws_tasks.cell(row=row, column=1, value=t.text)
        ws_tasks.cell(row=row, column=2, value=t.category)
        ws_tasks.cell(row=row, column=3, value=t.due_date.strftime("%d.%m.%Y") if t.due_date else "")
        ws_tasks.cell(row=row, column=4, value="✅ Выполнена" if t.is_done else "⏳ Активна")
        ws_tasks.cell(row=row, column=5, value=t.created_at.strftime("%d.%m.%Y %H:%M"))

    for col in ws_tasks.columns:
        ws_tasks.column_dimensions[col[0].column_letter].width = 30

    # ── Заметки ──
    ws_notes = wb.create_sheet("Заметки")
    note_headers = ["Заголовок", "Текст", "Категория", "Создана"]
    for col, h in enumerate(note_headers, 1):
        cell = ws_notes.cell(row=1, column=col, value=h)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="366092")

    notes = await get_user_notes(user.telegram_id)
    for row, n in enumerate(notes, 2):
        ws_notes.cell(row=row, column=1, value=n.title or "")
        ws_notes.cell(row=row, column=2, value=n.text)
        ws_notes.cell(row=row, column=3, value=n.category)
        ws_notes.cell(row=row, column=4, value=n.created_at.strftime("%d.%m.%Y %H:%M"))

    for col in ws_notes.columns:
        ws_notes.column_dimensions[col[0].column_letter].width = 35

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    filename = f"grandis_export_{datetime.now().strftime('%d%m%Y')}.xlsx"
    await wait.delete()
    await message.answer_document(
        BufferedInputFile(buf.read(), filename=filename),
        caption=f"📊 Экспорт данных Grandis Bot\n{datetime.now().strftime('%d.%m.%Y %H:%M')}",
    )
