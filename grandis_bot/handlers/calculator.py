import re
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from services.currency import get_rate_value
from keyboards.main_menu import (
    CALC_DIRECTION_MAP, CALC_DIRECTION_BUTTONS,
    get_calculator_keyboard, get_calculator_input_keyboard,
)

router = Router()

FLAGS = {"PLN": "🇵🇱", "USD": "🇺🇸", "EUR": "🇪🇺", "RUB": "🇷🇺", "BYN": "🇧🇾"}
NAMES = {
    "PLN": "Польский злотый", "USD": "Доллар США",
    "EUR": "Евро", "RUB": "Российский рубль", "BYN": "Белорусский рубль",
}


class CalcState(StatesGroup):
    waiting_direction = State()
    waiting_price = State()


async def _get_byn_rate(currency: str) -> float | None:
    """Курс currency/BYN. Если BYN — возвращает 1."""
    if currency == "BYN":
        return 1.0
    return await get_rate_value(currency)


def format_result(amount: float, from_cur: str, to_cur: str, rate_from: float, rate_to: float) -> str:
    # amount in from_cur → BYN → to_cur
    byn = amount * rate_from
    result = byn / rate_to

    f_flag = FLAGS.get(from_cur, "")
    t_flag = FLAGS.get(to_cur, "")

    unit_from = "100 RUB" if from_cur == "RUB" else f"1 {from_cur}"
    unit_to   = "100 RUB" if to_cur   == "RUB" else f"1 {to_cur}"
    rate_from_d = rate_from * 100 if from_cur == "RUB" else rate_from
    rate_to_d   = rate_to   * 100 if to_cur   == "RUB" else rate_to

    lines = [
        f"💱 <b>Конвертация</b>",
        f"━━━━━━━━━━━━━━━━━━━━",
        f"{f_flag} <b>{amount:.2f} {from_cur}</b>",
    ]
    if from_cur != "BYN" and to_cur != "BYN":
        lines.append(f"📊 {unit_from} = {rate_from_d:.4f} BYN")
        lines.append(f"📊 {unit_to} = {rate_to_d:.4f} BYN")
    elif from_cur == "BYN":
        lines.append(f"📊 {unit_to} = {rate_to_d:.4f} BYN")
    else:
        lines.append(f"📊 {unit_from} = {rate_from_d:.4f} BYN")
    lines += [
        f"━━━━━━━━━━━━━━━━━━━━",
        f"{t_flag} <b>{result:.2f} {to_cur}</b>",
    ]
    return "\n".join(lines)


async def _open_calculator(message: Message, state: FSMContext):
    await message.answer(
        "💱 <b>Конвертер валют</b>\n\nВыбери направление:",
        reply_markup=get_calculator_keyboard(),
        parse_mode="HTML",
    )
    await state.set_state(CalcState.waiting_direction)


@router.message(Command("calculator"))
async def cmd_calculator(message: Message, state: FSMContext):
    await _open_calculator(message, state)


@router.message(CalcState.waiting_direction, F.text.in_(CALC_DIRECTION_BUTTONS))
async def handle_direction_select(message: Message, state: FSMContext):
    from_cur, to_cur = CALC_DIRECTION_MAP[message.text]
    await state.update_data(from_cur=from_cur, to_cur=to_cur)
    f_flag = FLAGS.get(from_cur, "")
    t_flag = FLAGS.get(to_cur, "")
    await message.answer(
        f"💱 {f_flag} <b>{from_cur} → {t_flag} {to_cur}</b>\n\nВведи сумму в <b>{from_cur}</b>:",
        reply_markup=get_calculator_input_keyboard(from_cur),
        parse_mode="HTML",
    )
    await state.set_state(CalcState.waiting_price)


@router.message(CalcState.waiting_price, F.text)
async def process_calc_price(message: Message, state: FSMContext):
    raw = message.text.strip().replace(",", ".")
    m = re.search(r"(\d+(?:\.\d+)?)", raw)
    if not m:
        await message.answer("❌ Введи число, например: <code>599</code>", parse_mode="HTML")
        return

    amount = float(m.group(1))
    data = await state.get_data()
    from_cur = data.get("from_cur", "PLN")
    to_cur = data.get("to_cur", "BYN")
    await state.clear()

    rate_from = await _get_byn_rate(from_cur)
    rate_to   = await _get_byn_rate(to_cur)

    if rate_from is None or rate_to is None:
        await message.answer("❌ Не удалось получить курс валют")
        return

    await message.answer(format_result(amount, from_cur, to_cur, rate_from, rate_to), parse_mode="HTML")


async def quick_calc(amount: float, currency: str = "PLN") -> str:
    rate = await _get_byn_rate(currency)
    if rate is None:
        return f"❌ Не удалось получить курс {currency}"
    return format_result(amount, currency, "BYN", rate, 1.0)
