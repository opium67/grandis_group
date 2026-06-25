from aiogram.types import (
    InlineKeyboardMarkup, InlineKeyboardButton,
    ReplyKeyboardMarkup, KeyboardButton,
)
from database.models import Role

# ── Главное меню ────────────────────────────────────────────────
BTN_SEARCH     = "🔍 Поиск IKEA"
BTN_DIGEST     = "📊 Дайджест"
BTN_TASKS      = "📋 Задачи"
BTN_REMINDERS  = "⏰ Напоминания"
BTN_NOTES      = "📝 Заметки"
BTN_CALCULATOR = "💰 Калькулятор"
BTN_TRANSLATOR = "🌐 Переводчик"
BTN_USERS      = "👥 Пользователи"
BTN_BROADCAST  = "📢 Рассылка"

# ── Секционные кнопки ───────────────────────────────────────────
BTN_BACK          = "◀️ Меню"
BTN_ADD_TASK      = "➕ Новая задача"
BTN_ADD_REMINDER  = "➕ Новое напоминание"
BTN_ADD_NOTE      = "➕ Новая заметка"
BTN_NEW_CALC      = "🔄 Новый расчёт"

# Направления конвертации калькулятора
CALC_PAIRS = [
    ("PLN", "BYN", "🇵🇱 PLN → BYN", "🇧🇾 BYN → PLN"),
    ("USD", "BYN", "🇺🇸 USD → BYN", "🇧🇾 BYN → USD"),
    ("EUR", "BYN", "🇪🇺 EUR → BYN", "🇧🇾 BYN → EUR"),
    ("RUB", "BYN", "🇷🇺 RUB → BYN", "🇧🇾 BYN → RUB"),
]
# btn_text → (from_currency, to_currency)
CALC_DIRECTION_MAP: dict[str, tuple[str, str]] = {}
for _fc, _tc, _fwd, _rev in CALC_PAIRS:
    CALC_DIRECTION_MAP[_fwd] = (_fc, _tc)
    CALC_DIRECTION_MAP[_rev] = (_tc, _fc)
CALC_DIRECTION_BUTTONS = set(CALC_DIRECTION_MAP.keys())

# Переводчик
BTN_TL_PL_RU   = "🇵🇱 PL → RU"
BTN_TL_RU_PL   = "🇷🇺 RU → PL"
BTN_TL_EN_RU   = "🇬🇧 EN → RU"
BTN_TL_RU_EN   = "🇷🇺 RU → EN"
BTN_TL_AUTO_RU = "🔍 Авто → RU"

TRANSLATOR_LANG_MAP = {
    BTN_TL_PL_RU:   ("pl", "ru"),
    BTN_TL_RU_PL:   ("ru", "pl"),
    BTN_TL_EN_RU:   ("en", "ru"),
    BTN_TL_RU_EN:   ("ru", "en"),
    BTN_TL_AUTO_RU: ("auto", "ru"),
}

# Все reply-кнопки для перехвата в nav.py
MAIN_BUTTONS = {
    BTN_SEARCH, BTN_DIGEST, BTN_TASKS, BTN_REMINDERS,
    BTN_NOTES, BTN_CALCULATOR, BTN_TRANSLATOR, BTN_USERS, BTN_BROADCAST,
}
SECTION_BUTTONS = {
    BTN_BACK, BTN_ADD_TASK, BTN_ADD_REMINDER, BTN_ADD_NOTE, BTN_NEW_CALC,
    BTN_TL_PL_RU, BTN_TL_RU_PL, BTN_TL_EN_RU, BTN_TL_RU_EN, BTN_TL_AUTO_RU,
}
ALL_REPLY_BUTTONS = MAIN_BUTTONS | SECTION_BUTTONS


# ── Reply-клавиатуры ─────────────────────────────────────────────

def _kb(*rows: list[str], placeholder: str = "Напиши вопрос...") -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=t) for t in row] for row in rows],
        resize_keyboard=True,
        input_field_placeholder=placeholder,
    )


def get_reply_keyboard(role: Role) -> ReplyKeyboardMarkup:
    rows = [
        [BTN_SEARCH, BTN_DIGEST],
        [BTN_TASKS, BTN_REMINDERS],
        [BTN_NOTES, BTN_CALCULATOR],
        [BTN_TRANSLATOR],
    ]
    if role == Role.OWNER:
        rows[-1].append(BTN_USERS)
        rows.append([BTN_BROADCAST])
    return _kb(*rows)


def get_tasks_keyboard() -> ReplyKeyboardMarkup:
    return _kb([BTN_ADD_TASK, BTN_BACK], placeholder="Или напиши задачу...")


def get_reminders_keyboard() -> ReplyKeyboardMarkup:
    return _kb([BTN_ADD_REMINDER, BTN_BACK], placeholder="Или напиши напоминание...")


def get_notes_keyboard() -> ReplyKeyboardMarkup:
    return _kb([BTN_ADD_NOTE, BTN_BACK], placeholder="Или напиши заметку...")


def get_calculator_keyboard() -> ReplyKeyboardMarkup:
    rows = [[fwd, rev] for _, _, fwd, rev in CALC_PAIRS]
    rows.append([BTN_BACK])
    return _kb(*rows, placeholder="Выбери направление...")


def get_calculator_input_keyboard(from_cur: str) -> ReplyKeyboardMarkup:
    return _kb([BTN_BACK], placeholder=f"Введи сумму в {from_cur}...")


def get_translator_keyboard() -> ReplyKeyboardMarkup:
    return _kb(
        [BTN_TL_PL_RU, BTN_TL_RU_PL],
        [BTN_TL_EN_RU, BTN_TL_RU_EN],
        [BTN_TL_AUTO_RU, BTN_BACK],
        placeholder="Введи текст для перевода...",
    )


def get_search_keyboard() -> ReplyKeyboardMarkup:
    return _kb([BTN_BACK], placeholder="Введи название или артикул...")


# ── Inline-клавиатуры (для действий с конкретными элементами) ───

def get_back_button(callback_data: str = "main_menu") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="◀️ Назад", callback_data=callback_data)]
    ])


def get_admin_users_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📋 Список пользователей", callback_data="admin_list_users")],
        [InlineKeyboardButton(text="◀️ Назад", callback_data="main_menu")],
    ])
