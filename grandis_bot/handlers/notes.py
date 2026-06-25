from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from database.models import User
from database.notes_db import add_note, get_user_notes, delete_note

router = Router()


class NoteState(StatesGroup):
    waiting_text = State()


def notes_keyboard(notes: list) -> InlineKeyboardMarkup | None:
    if not notes:
        return None
    buttons = [
        [InlineKeyboardButton(text=f"📝 {note.title or note.text[:40]}", callback_data=f"note_view_{note.id}")]
        for note in notes[:10]
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


async def show_notes(target, user: User, edit: bool = False):
    notes = await get_user_notes(user.telegram_id)
    if not notes:
        text = "📝 <b>Заметки</b>\n\nЗаметок пока нет. Нажми <b>➕ Новая заметка</b>!"
    else:
        text = f"📝 <b>Заметки ({len(notes)})</b>\n\nВыбери заметку:"

    kb = notes_keyboard(notes)
    if edit and hasattr(target, "message"):
        await target.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
    elif edit:
        await target.edit_text(text, reply_markup=kb, parse_mode="HTML")
    else:
        await target.answer(text, reply_markup=kb, parse_mode="HTML")


@router.message(Command("notes"))
async def cmd_notes(message: Message, user: User):
    await show_notes(message, user)


@router.callback_query(lambda c: c.data == "notes")
async def cb_notes(callback: CallbackQuery, user: User):
    await show_notes(callback, user, edit=True)
    await callback.answer()


@router.callback_query(lambda c: c.data == "note_add")
async def cb_note_add(callback: CallbackQuery, state: FSMContext):
    await callback.message.edit_text(
        "➕ <b>Новая заметка</b>\n\n"
        "Напиши текст заметки.\n"
        "Можно добавить заголовок через двоеточие:\n"
        "<i>Склад Польша: +48 123 456 789</i>",
        parse_mode="HTML",
    )
    await state.set_state(NoteState.waiting_text)
    await callback.answer()


@router.message(NoteState.waiting_text, F.text)
async def process_note_text(message: Message, state: FSMContext, user: User):
    text = message.text.strip()
    title = None

    if ":" in text and text.index(":") < 40:
        parts = text.split(":", 1)
        title = parts[0].strip()
        body = parts[1].strip()
    else:
        body = text

    await state.clear()
    await add_note(user.telegram_id, body, title)
    await message.answer(
        f"✅ <b>Заметка сохранена!</b>\n\n"
        f"{'<b>' + title + '</b>\n' if title else ''}{body}",
        parse_mode="HTML",
    )


@router.callback_query(lambda c: c.data.startswith("note_view_"))
async def cb_note_view(callback: CallbackQuery, user: User):
    note_id = int(callback.data.split("_")[-1])
    notes = await get_user_notes(user.telegram_id)
    note = next((n for n in notes if n.id == note_id), None)

    if not note:
        await callback.answer("Заметка не найдена", show_alert=True)
        return

    date_str = note.created_at.strftime("%d.%m.%Y %H:%M") if note.created_at else ""
    text = f"{'<b>' + note.title + '</b>\n\n' if note.title else ''}{note.text}\n\n<i>{date_str}</i>"

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🗑 Удалить заметку", callback_data=f"note_del_{note_id}")],
    ])
    await callback.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
    await callback.answer()


@router.callback_query(lambda c: c.data.startswith("note_del_"))
async def cb_note_delete(callback: CallbackQuery, user: User):
    note_id = int(callback.data.split("_")[-1])
    await delete_note(note_id, user.telegram_id)
    await callback.answer("🗑 Удалено", show_alert=True)
    await show_notes(callback, user, edit=True)
