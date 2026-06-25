import base64
from aiogram import Router, Bot, F
from aiogram.types import Message
from aiogram.fsm.context import FSMContext
from groq import AsyncGroq
from config import settings
from database.models import User
from services.ikea import search_ikea, format_search_results

router = Router()
_client = AsyncGroq(api_key=settings.GROQ_API_KEY)


async def _analyze_photo(image_b64: str) -> str:
    """Groq Vision: извлекает артикул/название товара IKEA из фото."""
    resp = await _client.chat.completions.create(
        model="meta-llama/llama-4-scout-17b-16e-instruct",
        messages=[{
            "role": "user",
            "content": [
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:image/jpeg;base64,{image_b64}"},
                },
                {
                    "type": "text",
                    "text": (
                        "Это фото товара или ценника IKEA. "
                        "Извлеки артикул (8 цифр) и/или название товара. "
                        "Ответь ТОЛЬКО в формате: АРТИКУЛ: 12345678 | НАЗВАНИЕ: BILLY\n"
                        "Если артикула нет — напиши только НАЗВАНИЕ. "
                        "Если это не товар IKEA — ответь: НЕТ ДАННЫХ"
                    ),
                },
            ],
        }],
        max_tokens=100,
    )
    return resp.choices[0].message.content.strip()


@router.message(F.photo)
async def handle_photo(message: Message, state: FSMContext, user: User, bot: Bot):
    wait = await message.answer("📷 Анализирую фото...")

    # Берём фото наилучшего качества
    photo = message.photo[-1]
    file = await bot.get_file(photo.file_id)
    buf = await bot.download_file(file.file_path)
    image_b64 = base64.b64encode(buf.read()).decode()

    try:
        vision_result = await _analyze_photo(image_b64)
    except Exception as e:
        await wait.delete()
        await message.answer(f"❌ Не удалось проанализировать фото: {e}")
        return

    await wait.delete()

    if "НЕТ ДАННЫХ" in vision_result.upper():
        await message.answer(
            "🤷 Не удалось распознать товар IKEA на фото.\n"
            "Попробуй сфотографировать ценник или штрихкод крупнее."
        )
        return

    # Извлекаем артикул или название
    query = ""
    if "АРТИКУЛ:" in vision_result:
        import re
        m = re.search(r"АРТИКУЛ:\s*(\d+)", vision_result)
        if m:
            query = m.group(1)
    if not query and "НАЗВАНИЕ:" in vision_result:
        import re
        m = re.search(r"НАЗВАНИЕ:\s*(.+)", vision_result)
        if m:
            query = m.group(1).strip()
    if not query:
        query = vision_result.split("|")[0].strip()

    await message.answer(f"🔍 Распознано: <b>{vision_result}</b>\n\nИщу на IKEA Poland...", parse_mode="HTML")

    results = await search_ikea(query, max_results=5)
    text = format_search_results(query, results)
    await message.answer(text, parse_mode="HTML", disable_web_page_preview=True)
