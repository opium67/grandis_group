from datetime import datetime, timedelta
from aiogram import Router, Bot, F
from aiogram.types import Message
from aiogram.fsm.context import FSMContext
from database.models import User, Role
from services.stt import transcribe
from services.voice_intent import parse_intents
from services.time_parser import parse_reminder_time
from handlers.tasks import parse_due_date

router = Router()

ACTION_LABELS = {
    "task":       "📋 Задача",
    "reminder":   "⏰ Напоминание",
    "note":       "📝 Заметка",
    "search_ikea":"🔍 Поиск IKEA",
    "translate":  "🌐 Перевод",
    "convert":    "💱 Конвертация",
    "chat":       "💬 Ответ",
}


async def _download_voice(bot: Bot, message: Message) -> bytes:
    voice = message.voice or message.audio
    file = await bot.get_file(voice.file_id)
    buf = await bot.download_file(file.file_path)
    return buf.read()


async def _execute_action(action: dict, message: Message, user: User) -> str:
    """Выполняет одно действие. Возвращает строку-результат."""
    t = action.get("type")

    # ── Задача ──────────────────────────────────────────────────
    if t == "task":
        from database.tasks_db import add_task
        text = action.get("text", "").strip()
        if not text:
            return "❌ Не распознан текст задачи"
        due_date_str = action.get("due_date")
        due = parse_due_date(due_date_str) if due_date_str and due_date_str != "null" else None
        await add_task(user.telegram_id, text, due)
        date_str = f" до <b>{due.strftime('%d.%m')}</b>" if due else ""
        return f"📋 Задача добавлена{date_str}:\n<i>{text}</i>"

    # ── Напоминание ─────────────────────────────────────────────
    if t == "reminder":
        from database.reminders_db import add_reminder
        text = action.get("text", "").strip()
        when = action.get("when", "").strip()
        if not text:
            return "❌ Не распознан текст напоминания"
        remind_at = parse_reminder_time(when) if when else None
        if remind_at is None:
            remind_at = datetime.now() + timedelta(minutes=5)
        # не позволяем ставить в прошлое
        if remind_at <= datetime.now():
            remind_at = datetime.now() + timedelta(minutes=1)
        await add_reminder(user.telegram_id, text, remind_at)
        return f"⏰ Напоминание установлено на <b>{remind_at.strftime('%d.%m в %H:%M')}</b>:\n<i>{text}</i>"

    # ── Заметка ─────────────────────────────────────────────────
    if t == "note":
        from database.notes_db import add_note
        text = action.get("text", "").strip()
        title = action.get("title") or None
        if not text:
            return "❌ Не распознан текст заметки"
        await add_note(user.telegram_id, text, title)
        header = f"<b>{title}</b>\n" if title else ""
        return f"📝 Заметка сохранена:\n{header}<i>{text[:80]}</i>"

    # ── Поиск IKEA ──────────────────────────────────────────────
    if t == "search_ikea":
        from services.ikea import search_ikea, format_search_results
        query = action.get("query", "").strip()
        if not query:
            return "❌ Не распознан запрос поиска"
        results = await search_ikea(query, max_results=3)
        return format_search_results(query, results)

    # ── Перевод ─────────────────────────────────────────────────
    if t == "translate":
        from deep_translator import GoogleTranslator
        text = action.get("text", "").strip()
        src = action.get("src", "auto")
        tgt = action.get("tgt", "ru")
        if not text:
            return "❌ Не распознан текст для перевода"
        try:
            translated = GoogleTranslator(source=src, target=tgt).translate(text)
            return f"🌐 <b>{src.upper()} → {tgt.upper()}</b>\n<i>{text}</i>\n\n{translated}"
        except Exception as e:
            return f"❌ Ошибка перевода: {e}"

    # ── Конвертация валют ────────────────────────────────────────
    if t == "convert":
        from services.currency import get_rate_value
        from handlers.calculator import format_result, _get_byn_rate
        try:
            amount = float(action.get("amount", 0))
            from_cur = action.get("from_cur", "PLN").upper()
            to_cur = action.get("to_cur", "BYN").upper()
            rate_from = await _get_byn_rate(from_cur)
            rate_to   = await _get_byn_rate(to_cur)
            if rate_from is None or rate_to is None:
                return "❌ Не удалось получить курс валют"
            return format_result(amount, from_cur, to_cur, rate_from, rate_to)
        except Exception as e:
            return f"❌ Ошибка конвертации: {e}"

    # ── Свободный чат ────────────────────────────────────────────
    if t == "chat":
        from services.llm import agent_response
        text = action.get("text", "").strip()
        return await agent_response(text, user_id=message.from_user.id)

    return f"❓ Неизвестное действие: {t}"


@router.message(F.voice | F.audio)
async def handle_voice(message: Message, state: FSMContext, user: User, role: Role, bot: Bot):
    # Если в FSM-состоянии — просто подставляем текст в текущий хендлер
    current_state = await state.get_state()

    wait = await message.answer("🎙 Распознаю...")
    try:
        audio_bytes = await _download_voice(bot, message)
        text = await transcribe(audio_bytes)
    except Exception as e:
        await wait.delete()
        await message.answer(f"❌ Не удалось распознать аудио: {e}")
        return

    if not text:
        await wait.delete()
        await message.answer("❌ Не удалось распознать речь. Попробуй ещё раз.")
        return

    await wait.delete()
    await message.answer(f"🎙 <i>«{text}»</i>", parse_mode="HTML")

    # ── В FSM-состоянии: текст идёт напрямую в хендлер ─────────
    if current_state:
        message.text = text

        if current_state == "TaskState:waiting_text":
            from handlers.tasks import process_task_text
            await process_task_text(message, state)
            return
        if current_state == "TaskState:waiting_date":
            from handlers.tasks import process_task_date
            await process_task_date(message, state, user)
            return
        if current_state == "ReminderState:waiting_text":
            from handlers.reminders import process_reminder_text
            await process_reminder_text(message, state)
            return
        if current_state == "ReminderState:waiting_time":
            from handlers.reminders import process_reminder_time
            await process_reminder_time(message, state, user)
            return
        if current_state == "NoteState:waiting_text":
            from handlers.notes import process_note_text
            await process_note_text(message, state, user)
            return
        if current_state == "TranslateState:waiting_text":
            from handlers.translator import process_translate
            await process_translate(message, state)
            return
        if current_state == "SearchState:waiting_for_query":
            from handlers.search import process_search_query
            await process_search_query(message, state)
            return
        if current_state in ("CalcState:waiting_currency", "CalcState:waiting_price", "CalcState:waiting_direction"):
            message.text = text
            # просто передаём как чат, чтобы не ломать логику
            pass

    # ── Свободный режим: парсим интенты ─────────────────────────
    thinking = await message.answer("🧠 Анализирую команды...")
    intents = await parse_intents(text)
    await thinking.delete()

    if not intents:
        from handlers.chat import _send_answer
        from services.llm import agent_response
        answer = await agent_response(text, user_id=message.from_user.id)
        await _send_answer(message, answer)
        return

    # Несколько действий — выполняем по очереди
    for action in intents:
        label = ACTION_LABELS.get(action.get("type", ""), "")
        if len(intents) > 1 and label:
            await message.answer(f"<b>{label}</b>", parse_mode="HTML")

        result = await _execute_action(action, message, user)
        if result:
            from handlers.chat import _send_answer
            await _send_answer(message, result)
