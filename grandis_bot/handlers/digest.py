from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery
from keyboards.main_menu import get_back_button
from services.weather import get_weather_minsk
from services.currency import get_currency_rates

router = Router()


async def _digest_text(user_id: int | None = None) -> str:
    weather = await get_weather_minsk()
    rates = await get_currency_rates()

    tasks_block = ""
    if user_id:
        from database.tasks_db import get_deadline_tasks
        due_today, due_tomorrow = await get_deadline_tasks(user_id)
        if due_today or due_tomorrow:
            lines = ["\n📋 <b>Задачи на сегодня:</b>"]
            if due_today:
                for t in due_today:
                    lines.append(f"  🔴 {t.text}")
            else:
                lines.append("  ✅ Нет срочных задач")
            if due_tomorrow:
                lines.append("\n🟡 <b>Завтра истекает:</b>")
                for t in due_tomorrow:
                    lines.append(f"  • {t.text}")
            tasks_block = "\n".join(lines)

    return (
        "📋 <b>Дайджест Grandis Group</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"🌤 <b>Погода в Минске:</b>\n{weather}\n\n"
        f"💱 <b>Курсы валют (BYN):</b>\n{rates}"
        f"{tasks_block}\n\n"
        "━━━━━━━━━━━━━━━━━━━━"
    )


@router.message(Command("digest"))
async def cmd_digest(message: Message):
    wait = await message.answer("⏳")
    text = await _digest_text(user_id=message.from_user.id)
    await wait.delete()
    await message.answer(text, parse_mode="HTML")


@router.callback_query(lambda c: c.data == "digest")
async def cb_digest(callback: CallbackQuery):
    await callback.answer("⏳ Собираю дайджест...")
    text = await _digest_text(user_id=callback.from_user.id)
    await callback.message.edit_text(text, parse_mode="HTML")
