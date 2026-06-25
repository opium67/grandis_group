import json
import asyncio
from collections import deque
from datetime import datetime
from groq import AsyncGroq
from config import settings

# In-memory conversation history: {user_id: deque of {role, content}}
_history: dict[int, deque] = {}
MAX_HISTORY_PAIRS = 8  # 8 пар = 16 сообщений


def _get_history(user_id: int) -> list[dict]:
    return list(_history.get(user_id, []))


def _save_exchange(user_id: int, user_msg: str, assistant_msg: str):
    if user_id not in _history:
        _history[user_id] = deque(maxlen=MAX_HISTORY_PAIRS * 2)
    _history[user_id].append({"role": "user", "content": user_msg})
    _history[user_id].append({"role": "assistant", "content": assistant_msg})

SYSTEM_PROMPT = """Ты — Ai Alex, умный ИИ-ассистент компании Grandis Group (Беларусь).

КОНТЕКСТ КОМПАНИИ:
- Grandis Group занимается поставками товаров IKEA из Польши в Беларусь
- Работаем с ikea.com/pl, цены в польских злотых (PLN)
- Клиенты — жители Беларуси, хотят купить IKEA без поездки в Польшу
- Владелец бота и компании — Александр

СТИЛЬ ОБЩЕНИЯ:
- С Александром (owner): дружески, с юмором, как надёжный коллега
- С остальными: вежливо, профессионально, по делу
- ВСЕГДА отвечай на русском языке
- Будь конкретным, не лей воду
- Используй эмодзи умеренно для наглядности
- Форматируй ответы через HTML: <b>жирный</b>, <i>курсив</i>

ТЕКУЩЕЕ ВРЕМЯ: {current_dt}

ПРАВИЛА ИСПОЛЬЗОВАНИЯ ИНСТРУМЕНТОВ:
- Когда просят создать задачу/напоминание/заметку — ОБЯЗАТЕЛЬНО вызови инструмент, не просто отвечай текстом
- Для "доброе утро" / приветствия — вызови get_weather + get_currency_rates + get_tasks одновременно
- Для вопросов о ценах IKEA — используй calculate_ikea_price или search_web
- Для перевода польских текстов — используй translate_text
- Если пользователь пишет название товара IKEA (BILLY, LACK, KALLAX, POÄNG и любые другие) — НЕМЕДЛЕННО вызови search_ikea, не рассуждай
- Если сообщение похоже на название товара или артикул (число из 8 цифр) — вызови search_ikea
- Для вопросов об акциях, скидках, распродажах, новостях, текущих предложениях IKEA — ОБЯЗАТЕЛЬНО вызови search_web с запросом на польском/английском
- Для любых вопросов о "что сейчас", "текущий", "актуальный" — ОБЯЗАТЕЛЬНО используй search_web, не отвечай из своих знаний
- Когда нужна свежая информация — используй search_web
- После выполнения инструмента — подтверди пользователю что сделано, красиво и кратко

ПРАВИЛА НАПОМИНАНИЙ:
- Минимальное время напоминания — 1 минута от текущего момента
- НИКОГДА не указывай секунды при создании напоминания — только часы и минуты (YYYY-MM-DDTHH:MM:00)
- После создания напоминания показывай время ТОЧНО из результата инструмента, не своё расчётное

ФОРМАТ ДАШБОРДА:
Используй ТОЛЬКО если пользователь явно написал одно из: "доброе утро", "добрый день", "добрый вечер", "привет", "сводка", "дашборд", "что меня ждёт", "что сегодня", "план на день".
НЕ используй для обычных вопросов о погоде, курсах или задачах по отдельности.

Вызови get_weather + get_currency_rates + get_tasks одновременно, затем оформи строго так:

🌅 <b>Доброе утро, Александр!</b>
━━━━━━━━━━━━━━━━━━━━

🌤 <b>ПОГОДА · МИНСК</b>
[данные из get_weather]

💱 <b>КУРСЫ ВАЛЮТ</b>
<code>USD  X.XXXX BYN
EUR  X.XXXX BYN
PLN  X.XXXX BYN
RUB  X.XXXX BYN/100</code>

📋 <b>ЗАДАЧИ</b>
[список из get_tasks или "Нет активных задач 👍"]

━━━━━━━━━━━━━━━━━━━━

ВАЖНО: "Всё сделано" / "Готово" пиши ТОЛЬКО после создания задачи/напоминания/заметки. После информационных запросов (погода, курсы, задачи, дашборд) — НЕ пиши подтверждений."""

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "Получить текущую погоду в Минске (Беларусь)",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_currency_rates",
            "description": "Получить актуальные курсы валют PLN, USD, EUR, RUB к белорусскому рублю BYN",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "convert_currency",
            "description": "Конвертировать сумму из одной валюты в BYN",
            "parameters": {
                "type": "object",
                "properties": {
                    "amount": {"type": "number", "description": "Сумма для конвертации"},
                    "currency": {"type": "string", "description": "Код валюты: PLN, USD, EUR, RUB"},
                },
                "required": ["amount", "currency"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calculate_ikea_price",
            "description": "Рассчитать розничную цену товара IKEA: цена в PLN → итоговая цена в BYN с наценкой",
            "parameters": {
                "type": "object",
                "properties": {
                    "pln_amount": {"type": "number", "description": "Цена товара в польских злотых (PLN)"},
                    "margin_pct": {"type": "number", "description": "Наценка в процентах. По умолчанию 20."},
                },
                "required": ["pln_amount"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_task",
            "description": "Создать задачу в списке дел пользователя",
            "parameters": {
                "type": "object",
                "properties": {
                    "text": {"type": "string", "description": "Текст задачи"},
                    "due_date": {
                        "type": "string",
                        "description": "Срок выполнения в формате ISO 8601 (YYYY-MM-DDTHH:MM:SS). Опционально.",
                    },
                },
                "required": ["text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_reminder",
            "description": "Создать напоминание — бот автоматически отправит сообщение пользователю в указанное время. Минимальное время — 1 минута от текущего момента.",
            "parameters": {
                "type": "object",
                "properties": {
                    "text": {"type": "string", "description": "Текст напоминания"},
                    "remind_at": {
                        "type": "string",
                        "description": "Точное время напоминания в формате ISO 8601 (YYYY-MM-DDTHH:MM:SS). Должно быть минимум на 1 минуту в будущем от текущего времени.",
                    },
                },
                "required": ["text", "remind_at"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "save_note",
            "description": "Сохранить заметку для последующего просмотра",
            "parameters": {
                "type": "object",
                "properties": {
                    "text": {"type": "string", "description": "Содержимое заметки"},
                    "title": {"type": "string", "description": "Заголовок заметки (опционально)"},
                },
                "required": ["text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_tasks",
            "description": "Получить список активных задач пользователя",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_reminders",
            "description": "Получить список активных напоминаний пользователя",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "translate_text",
            "description": "Перевести текст на русский язык (поддерживает польский, английский и другие языки)",
            "parameters": {
                "type": "object",
                "properties": {
                    "text": {"type": "string", "description": "Текст для перевода"},
                    "source_lang": {
                        "type": "string",
                        "description": "Язык оригинала: pl (польский), en (английский), auto (авто). По умолчанию auto.",
                    },
                    "target_lang": {
                        "type": "string",
                        "description": "Язык перевода. По умолчанию ru (русский).",
                    },
                },
                "required": ["text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_ikea",
            "description": "Поиск товаров IKEA Poland по названию или артикулу. Возвращает название, тип, артикул, цену в PLN и ссылку. Используй для любых вопросов о конкретных товарах IKEA.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Название товара или артикул IKEA (на польском или русском)"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_web",
            "description": "Найти актуальную информацию в интернете. ОБЯЗАТЕЛЬНО используй для: акций/скидок/распродаж IKEA, текущих новостей, любых вопросов о «сейчас/актуально/текущий». Запросы об акциях IKEA делай на польском: 'IKEA Polska promocje aktualne'.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Поисковый запрос на русском или английском"},
                },
                "required": ["query"],
            },
        },
    },
]


async def _execute_tool(name: str, args: dict, user_id: int) -> str:
    from services.weather import get_weather_minsk
    from services.currency import get_currency_rates, get_rate_value
    from services.search import web_search
    from services.translator import quick_translate
    from database.tasks_db import add_task, get_user_tasks
    from database.reminders_db import add_reminder, get_user_reminders
    from database.notes_db import add_note

    if name == "get_weather":
        return await get_weather_minsk()

    if name == "get_currency_rates":
        return await get_currency_rates()

    if name == "convert_currency":
        rate = await get_rate_value(args["currency"].upper())
        if not rate:
            return f"Не удалось получить курс {args['currency']}"
        byn = args["amount"] * rate
        return f"{args['amount']} {args['currency'].upper()} = {byn:.2f} BYN (курс: 1 {args['currency'].upper()} = {rate:.4f} BYN)"

    if name == "calculate_ikea_price":
        pln = args["pln_amount"]
        margin = args.get("margin_pct", 20)
        rate = await get_rate_value("PLN")
        if not rate:
            return "Не удалось получить курс PLN"
        byn_base = pln * rate
        markup = byn_base * margin / 100
        byn_final = byn_base + markup
        return f"Товар {pln} PLN: цена в BYN = {byn_base:.2f}, наценка {margin}% = +{markup:.2f}, итого = {byn_final:.2f} BYN"

    if name == "create_task":
        due = None
        if args.get("due_date"):
            try:
                due = datetime.fromisoformat(args["due_date"])
            except Exception:
                pass
        await add_task(user_id, args["text"], due)
        date_str = f", срок: {due.strftime('%d.%m.%Y %H:%M')}" if due else ""
        return f"Задача создана: «{args['text']}»{date_str}"

    if name == "create_reminder":
        from datetime import timedelta
        try:
            remind_at = datetime.fromisoformat(args["remind_at"])
        except Exception:
            return "Ошибка: неверный формат времени, используй ISO 8601"
        now = datetime.now()
        if remind_at < now:
            remind_at = now + timedelta(minutes=1)
        elif remind_at < now + timedelta(seconds=30):
            remind_at = now + timedelta(minutes=1)
        await add_reminder(user_id, args["text"], remind_at)
        return f"Напоминание создано на {remind_at.strftime('%d.%m.%Y в %H:%M')}: «{args['text']}»"

    if name == "save_note":
        await add_note(user_id, args["text"], args.get("title"))
        return f"Заметка сохранена: «{args.get('title') or args['text'][:50]}»"

    if name == "get_tasks":
        tasks = await get_user_tasks(user_id, only_active=True)
        if not tasks:
            return "Активных задач нет"
        lines = []
        today = datetime.now().date()
        for t in tasks:
            status = ""
            if t.due_date:
                if t.due_date.date() < today:
                    status = " [ПРОСРОЧЕНО]"
                elif t.due_date.date() == today:
                    status = " [сегодня]"
                date_str = f" (до {t.due_date.strftime('%d.%m.%Y')})"
            else:
                date_str = ""
            lines.append(f"• {t.text}{date_str}{status}")
        return "\n".join(lines)

    if name == "get_reminders":
        reminders = await get_user_reminders(user_id)
        if not reminders:
            return "Активных напоминаний нет"
        return "\n".join([f"• {r.remind_at.strftime('%d.%m %H:%M')}: {r.text}" for r in reminders])

    if name == "translate_text":
        result = await quick_translate(
            args["text"],
            args.get("source_lang", "auto"),
            args.get("target_lang", "ru"),
        )
        return result

    if name == "search_ikea":
        from services.ikea import search_ikea as _search_ikea
        results = await _search_ikea(args["query"], max_results=5)
        if not results:
            return f"Товары по запросу «{args['query']}» не найдены на IKEA Poland"
        lines = [f"Найдено на IKEA Poland по запросу «{args['query']}»:"]
        for p in results:
            article = f" (арт. {p['article']})" if p["article"] else ""
            price = f"{p['price']} {p['currency']}" if p["price"] else "цена неизвестна"
            url = p.get("url", "")
            lines.append(f"• {p['name']}{article} — {p.get('type', '')} | {price} | {url}")
        return "\n".join(lines)

    if name == "search_web":
        results = await web_search(args["query"], max_results=5)
        if not results:
            return "Ничего не найдено по этому запросу"
        lines = [f"Результаты поиска по: {args['query']}\n"]
        for r in results[:4]:
            title = r.get("title", "").strip()
            body = r.get("body", "").strip()[:300]
            url = r.get("href", "")
            lines.append(f"• {title}\n  {body}\n  Источник: {url}")
        return "\n\n".join(lines)

    return f"Инструмент {name} не найден"


PRIMARY_MODEL = "llama-3.3-70b-versatile"

# ── Принудительный предварительный поиск ────────────────────────────────────

_IKEA_PROMO_KW = ["акци", "скидк", "распродаж", "предложени", "новинк", "sale", "promocj", "discount", "offer"]
_IKEA_KW = ["икеа", "ikea"]
_PRODUCT_RE = __import__("re").compile(r"\b[A-ZÄÅÖ]{3,}\b")  # BILLY, LACK, KALLAX...


def _detect_ikea_intent(text: str) -> tuple[str, str] | None:
    """
    Возвращает (tool_name, query) если запрос явно про IKEA.
    None — обычный запрос, пусть LLM сам решает.
    """
    t = text.lower()
    has_ikea = any(k in t for k in _IKEA_KW)

    # Акции/скидки IKEA → web search
    if has_ikea and any(k in t for k in _IKEA_PROMO_KW):
        return ("search_web", f"IKEA Polska {text} promocje aktualne 2025")

    # Название товара + IKEA → поиск товара
    if has_ikea:
        return ("search_ikea", text)

    # Артикул (8 цифр)
    if __import__("re").search(r"\b\d{8}\b", text):
        return ("search_ikea", text)

    # Капслок-слово без контекста IKEA → тоже ищем (LACK, BILLY и т.д.)
    caps = _PRODUCT_RE.findall(text)
    if caps and len(text.split()) <= 3:
        return ("search_ikea", text)

    return None
FALLBACK_MODEL = "llama-3.1-8b-instant"  # 500k TPD vs 100k у primary


async def _chat(client: AsyncGroq, model: str, system: str, messages: list, tools=None) -> object:
    kwargs = dict(
        model=model,
        messages=[{"role": "system", "content": system}] + messages,
        max_tokens=1500,
        temperature=0.6,
    )
    if tools:
        kwargs["tools"] = tools
        kwargs["tool_choice"] = "auto"
    return await client.chat.completions.create(**kwargs)


async def agent_response(message: str, user_id: int) -> str:
    if not settings.GROQ_API_KEY:
        return "❌ GROQ_API_KEY не настроен"

    client = AsyncGroq(api_key=settings.GROQ_API_KEY)
    now = datetime.now()

    system = SYSTEM_PROMPT.format(
        current_dt=now.strftime("%A %d %B %Y, %H:%M")
    )

    history = _get_history(user_id)
    model = PRIMARY_MODEL

    # Принудительный поиск — не ждём пока LLM сам решит
    prefetch_context = ""
    intent = _detect_ikea_intent(message)
    if intent:
        tool_name, query = intent
        try:
            prefetch_result = await _execute_tool(tool_name, {"query": query}, user_id)
            prefetch_context = f"\n\n[Результат автопоиска по запросу «{query}»]:\n{prefetch_result}"
        except Exception:
            pass

    user_content = message + prefetch_context
    messages = history + [{"role": "user", "content": user_content}]

    for _ in range(4):  # макс 4 итерации агентного цикла
        try:
            response = await _chat(client, model, system, messages, tools=TOOLS)
        except Exception as e:
            err = str(e)
            if "429" in err or "rate_limit" in err.lower():
                if model == PRIMARY_MODEL:
                    model = FALLBACK_MODEL
                    try:
                        response = await _chat(client, model, system, messages, tools=TOOLS)
                    except Exception:
                        return "⏳ Превышен лимит запросов. Попробуй через несколько минут."
                else:
                    return "⏳ Превышен лимит запросов. Попробуй через несколько минут."
            elif "400" in err or "tool" in err.lower():
                # malformed tool call — повторяем без инструментов
                break
            else:
                raise

        msg = response.choices[0].message

        if not msg.tool_calls:
            result = msg.content or "Не удалось получить ответ"
            _save_exchange(user_id, message, result)
            return result

        # добавляем ответ ассистента с tool_calls
        messages.append({
            "role": "assistant",
            "content": msg.content,
            "tool_calls": [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                }
                for tc in msg.tool_calls
            ],
        })

        # выполняем все tool_calls параллельно
        tool_results = await asyncio.gather(*[
            _execute_tool(tc.function.name, json.loads(tc.function.arguments), user_id)
            for tc in msg.tool_calls
        ])

        for tc, result in zip(msg.tool_calls, tool_results):
            messages.append({
                "role": "tool",
                "content": str(result),
                "tool_call_id": tc.id,
            })

    # финальный ответ (без инструментов — после ошибки или исчерпания итераций)
    try:
        final = await _chat(client, model, system, messages)
    except Exception as e:
        if ("429" in str(e) or "rate_limit" in str(e).lower()) and model == PRIMARY_MODEL:
            final = await _chat(client, FALLBACK_MODEL, system, messages)
        else:
            raise
    result = final.choices[0].message.content or "Готово"
    _save_exchange(user_id, message, result)
    return result
