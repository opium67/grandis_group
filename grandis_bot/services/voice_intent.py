import json
from groq import AsyncGroq
from config import settings

_client = AsyncGroq(api_key=settings.GROQ_API_KEY)

SYSTEM_PROMPT = """Ты — парсер голосовых команд для бизнес-ассистента Grandis Group (Беларусь, IKEA).

Проанализируй текст и верни JSON-массив действий. Одно сообщение может содержать несколько действий.

Типы действий:
- {"type":"task","text":"текст задачи","due_date":"сегодня|завтра|послезавтра|25.06|null"}
- {"type":"reminder","text":"текст напоминания","when":"через 2 часа|завтра в 10:00|в пятницу вечером"}
- {"type":"note","title":"заголовок или null","text":"текст заметки"}
- {"type":"search_ikea","query":"название товара или артикул"}
- {"type":"translate","text":"текст","src":"pl|en|ru|auto","tgt":"ru|pl|en"}
- {"type":"convert","amount":100,"from_cur":"PLN|USD|EUR|RUB|BYN","to_cur":"BYN|PLN|USD|EUR|RUB"}
- {"type":"chat","text":"вопрос или запрос"}

Правила:
- Несколько команд → несколько объектов в массиве
- "добавь задачу X и напомни Y через час" → [{task},{reminder}]
- Просто вопрос/разговор → [{type:chat}]
- due_date: если дата не указана — null
- when: указывай дословно как сказал пользователь
- Верни ТОЛЬКО валидный JSON-массив без пояснений и markdown"""


async def parse_intents(text: str) -> list[dict]:
    """Парсит голосовой текст в список действий."""
    try:
        resp = await _client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": text},
            ],
            temperature=0.1,
            max_tokens=1024,
        )
        raw = resp.choices[0].message.content.strip()
        # убираем возможные markdown-блоки
        raw = raw.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        return json.loads(raw)
    except Exception:
        return [{"type": "chat", "text": text}]
