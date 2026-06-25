from aiogram import Router, F, Bot
from aiogram.types import Message
from aiogram.filters import StateFilter
from aiogram.fsm.state import default_state
from database.models import User, Role
from services.llm import agent_response

router = Router()


async def _send_answer(target, answer: str, reply: bool = False):
    send = target.reply if reply else target.answer
    try:
        await send(answer, parse_mode="HTML", disable_web_page_preview=True)
    except Exception:
        import re
        plain = re.sub(r"<[^>]+>", "", answer)
        try:
            await send(plain, disable_web_page_preview=True)
        except Exception as e:
            await send(f"❌ Не удалось отправить ответ: {e}")


@router.message(F.chat.type == "private", F.text, StateFilter(default_state))
async def handle_private(message: Message, user: User, role: Role):
    wait = await message.answer("💭")
    try:
        answer = await agent_response(message.text.strip(), user.telegram_id)
    except Exception as e:
        answer = f"❌ Ошибка: {e}"
    await wait.delete()
    await _send_answer(message, answer)


@router.message(F.chat.type.in_({"group", "supergroup"}), F.text)
async def handle_group(message: Message, bot: Bot, user: User, role: Role):
    text = message.text or ""
    bot_info = await bot.get_me()
    mention = f"@{bot_info.username}".lower()

    if mention not in text.lower():
        return

    query = text
    for part in text.split():
        if part.lower() == mention:
            query = query.replace(part, "").strip()

    if not query:
        await message.reply("👋 Чем могу помочь?")
        return

    wait = await message.reply("💭")
    try:
        answer = await agent_response(query, user.telegram_id)
    except Exception as e:
        answer = f"❌ Ошибка: {e}"
    await wait.delete()
    await _send_answer(message, answer, reply=True)
