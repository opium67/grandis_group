import asyncio
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

router = Router()

LANGS = {
    "🇵🇱 PL→RU": ("pl", "ru"),
    "🇷🇺 RU→PL": ("ru", "pl"),
    "🇬🇧 EN→RU": ("en", "ru"),
    "🇷🇺 RU→EN": ("ru", "en"),
    "🔍 Авто→RU": ("auto", "ru"),
}


class TranslateState(StatesGroup):
    choosing_lang = State()
    waiting_text = State()


def lang_keyboard() -> InlineKeyboardMarkup:
    buttons = []
    for label, (src, tgt) in LANGS.items():
        buttons.append([InlineKeyboardButton(
            text=label,
            callback_data=f"tl_{src}_{tgt}"
        )])
    buttons.append([InlineKeyboardButton(text="◀️ Меню", callback_data="main_menu")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


async def do_translate(text: str, src: str, tgt: str) -> str:
    loop = asyncio.get_event_loop()
    def _translate():
        from deep_translator import GoogleTranslator
        return GoogleTranslator(source=src, target=tgt).translate(text)
    try:
        return await loop.run_in_executor(None, _translate)
    except Exception as e:
        return f"❌ Ошибка перевода: {e}"


@router.message(Command("translator"))
async def cmd_translator(message: Message, state: FSMContext):
    await message.answer(
        "🌐 <b>Переводчик</b>\n\nВыбери направление перевода:",
        reply_markup=lang_keyboard(),
        parse_mode="HTML",
    )
    await state.set_state(TranslateState.choosing_lang)


@router.callback_query(lambda c: c.data == "translator")
async def cb_translator(callback: CallbackQuery, state: FSMContext):
    await callback.message.edit_text(
        "🌐 <b>Переводчик</b>\n\nВыбери направление перевода:",
        reply_markup=lang_keyboard(),
        parse_mode="HTML",
    )
    await state.set_state(TranslateState.choosing_lang)
    await callback.answer()


@router.callback_query(lambda c: c.data.startswith("tl_"), TranslateState.choosing_lang)
async def cb_choose_lang(callback: CallbackQuery, state: FSMContext):
    _, src, tgt = callback.data.split("_")
    await state.update_data(src=src, tgt=tgt)

    lang_label = next(
        (label for label, (s, t) in LANGS.items() if s == src and t == tgt),
        f"{src}→{tgt}"
    )
    await callback.message.edit_text(
        f"🌐 <b>Перевод: {lang_label}</b>\n\nВведи текст для перевода:",
        parse_mode="HTML",
    )
    await state.set_state(TranslateState.waiting_text)
    await callback.answer()


@router.message(TranslateState.waiting_text, F.text)
async def process_translate(message: Message, state: FSMContext):
    data = await state.get_data()
    src = data.get("src", "auto")
    tgt = data.get("tgt", "ru")

    wait = await message.answer("🌐 Перевожу...")
    result = await do_translate(message.text.strip(), src, tgt)
    await wait.delete()

    await message.answer(f"🌐 <b>Перевод:</b>\n\n{result}", parse_mode="HTML")
    # стейт не сбрасываем — можно сразу вводить следующий текст


async def quick_translate(text: str, src: str = "auto", tgt: str = "ru") -> str:
    return await do_translate(text, src, tgt)
