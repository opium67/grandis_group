from aiogram import Router
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, CallbackQuery
from database.models import User, Role
from keyboards.main_menu import get_reply_keyboard
from core.identity import HELP_OWNER, HELP_MANAGEMENT

router = Router()

WELCOME_OWNER = (
    "👋 Привет, Александр!\n\n"
    "Я — <b>Ai Alex</b>, твой персональный помощник Grandis Group 🚀\n\n"
    "Просто напиши любой вопрос, или выбери действие:"
)

WELCOME_MANAGEMENT = (
    "👋 Добрый день!\n\n"
    "Я — <b>Ai Alex</b>, помощник Grandis Group.\n"
    "Помогу найти товары IKEA, узнать цены, наличие и ответить на вопросы.\n\n"
    "Чем могу помочь?"
)


@router.message(CommandStart())
async def cmd_start(message: Message, user: User, role: Role):
    text = WELCOME_OWNER if role == Role.OWNER else WELCOME_MANAGEMENT
    await message.answer(text, reply_markup=get_reply_keyboard(role), parse_mode="HTML")


@router.message(Command("help"))
async def cmd_help(message: Message, user: User, role: Role):
    bot_info = await message.bot.get_me()
    text = HELP_OWNER.format(username=bot_info.username) if role == Role.OWNER else HELP_MANAGEMENT
    await message.answer(text, reply_markup=get_main_menu(role), parse_mode="HTML")


@router.callback_query(lambda c: c.data == "main_menu")
async def cb_main_menu(callback: CallbackQuery, user: User, role: Role):
    await callback.message.delete()
    await callback.answer()
