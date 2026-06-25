from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from keyboards.main_menu import get_back_button
from services.ikea import search_ikea, format_search_results

router = Router()


class SearchState(StatesGroup):
    waiting_for_query = State()


@router.message(Command("search"))
async def cmd_search(message: Message, state: FSMContext):
    await message.answer(
        "🔍 <b>Поиск товара IKEA Poland</b>\n\n"
        "Введи название товара или артикул:\n"
        "<i>Например: BILLY, KALLAX, диван, 90263</i>",
        reply_markup=get_back_button(),
        parse_mode="HTML",
    )
    await state.set_state(SearchState.waiting_for_query)


@router.callback_query(lambda c: c.data == "search")
async def cb_search(callback: CallbackQuery, state: FSMContext):
    await callback.message.edit_text(
        "🔍 <b>Поиск товара IKEA Poland</b>\n\n"
        "Введи название товара или артикул:\n"
        "<i>Например: BILLY, KALLAX, диван, 90263</i>",
        reply_markup=get_back_button(),
        parse_mode="HTML",
    )
    await state.set_state(SearchState.waiting_for_query)
    await callback.answer()


@router.message(SearchState.waiting_for_query, F.text)
async def process_search_query(message: Message, state: FSMContext):
    query = message.text.strip()

    wait = await message.answer(f"⏳ Ищу <b>{query}</b> на IKEA Poland...", parse_mode="HTML")
    results = await search_ikea(query, max_results=5)
    text = format_search_results(query, results)
    await wait.delete()
    await message.answer(text, parse_mode="HTML", disable_web_page_preview=True)
    # стейт не сбрасываем — пользователь может сразу искать следующий товар
