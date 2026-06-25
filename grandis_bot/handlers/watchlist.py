from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from database.models import User
from database.watchlist_db import add_to_watchlist, get_watchlist, remove_from_watchlist
from services.ikea import search_ikea

router = Router()


class WatchState(StatesGroup):
    waiting_query = State()


@router.message(Command("watchlist"))
async def cmd_watchlist(message: Message, user: User):
    await show_watchlist(message, user)


async def show_watchlist(target, user: User):
    items = await get_watchlist(user.telegram_id)
    if not items:
        await target.answer(
            "👁 <b>Отслеживание цен IKEA</b>\n\n"
            "Список пуст. Добавь товар командой /watch\n"
            "<i>Например: /watch BILLY</i>",
            parse_mode="HTML",
        )
        return

    lines = ["👁 <b>Отслеживаемые товары:</b>\n"]
    buttons = []
    for item in items:
        price_str = f"{item.last_price:.0f} PLN" if item.last_price else "цена неизвестна"
        name = item.name or item.query
        lines.append(f"• <b>{name}</b> — {price_str}")
        buttons.append([InlineKeyboardButton(
            text=f"🗑 {name[:30]}",
            callback_data=f"watch_del_{item.id}"
        )])

    kb = InlineKeyboardMarkup(inline_keyboard=buttons)
    await target.answer("\n".join(lines), reply_markup=kb, parse_mode="HTML")


@router.message(Command("watch"))
async def cmd_watch(message: Message, user: User, state: FSMContext):
    args = message.text.strip().split(maxsplit=1)
    if len(args) > 1:
        await _add_watch_item(message, user, args[1])
    else:
        await message.answer("👁 Напиши название товара для отслеживания:")
        await state.set_state(WatchState.waiting_query)


@router.message(WatchState.waiting_query, F.text)
async def process_watch_query(message: Message, state: FSMContext, user: User):
    await state.clear()
    await _add_watch_item(message, user, message.text.strip())


async def _add_watch_item(message: Message, user: User, query: str):
    wait = await message.answer(f"🔍 Ищу <b>{query}</b>...", parse_mode="HTML")
    results = await search_ikea(query, max_results=1)
    await wait.delete()

    if not results:
        await message.answer(f"❌ Товар <b>{query}</b> не найден на IKEA Poland", parse_mode="HTML")
        return

    top = results[0]
    name = top.get("name") or query
    article = top.get("article")
    price = top.get("price")
    url = top.get("url")

    await add_to_watchlist(user.telegram_id, query, name, article, price, url)

    price_str = f"{price:.0f} PLN" if price else "цена не определена"
    await message.answer(
        f"✅ <b>{name}</b> добавлен в список отслеживания\n"
        f"💰 Текущая цена: <b>{price_str}</b>\n\n"
        f"<i>Буду уведомлять при изменении цены</i>",
        parse_mode="HTML",
    )


@router.callback_query(lambda c: c.data.startswith("watch_del_"))
async def cb_watch_delete(callback: CallbackQuery, user: User):
    item_id = int(callback.data.split("_")[-1])
    await remove_from_watchlist(item_id, user.telegram_id)
    await callback.answer("🗑 Удалено из отслеживания", show_alert=True)
    await show_watchlist(callback.message, user)
