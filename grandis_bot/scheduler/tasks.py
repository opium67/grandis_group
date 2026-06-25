from apscheduler.schedulers.asyncio import AsyncIOScheduler
from aiogram import Bot
from database.db import get_all_users
from database.reminders_db import get_due_reminders, mark_reminder_sent, reschedule_reminder
from database.tasks_db import get_deadline_tasks, get_user_tasks
from database.watchlist_db import get_all_watchlist, update_watchlist_price
from database.models import RepeatType
from services.weather import get_weather_minsk
from services.currency import get_currency_rates
from services.ikea import search_ikea

scheduler = AsyncIOScheduler(timezone="Europe/Minsk")


async def send_morning_digest(bot: Bot):
    weather = await get_weather_minsk()
    rates = await get_currency_rates()
    users = await get_all_users()

    for user in users:
        try:
            due_today, due_tomorrow = await get_deadline_tasks(user.telegram_id)

            tasks_block = ""
            if due_today or due_tomorrow:
                lines = ["\n📋 <b>Задачи на сегодня:</b>"]
                if due_today:
                    for t in due_today:
                        lines.append(f"  🔴 {t.text}")
                else:
                    lines.append("  ✅ Нет срочных задач")
                if due_tomorrow:
                    lines.append("\n🟡 <b>Завтра истекает:</b>")
                    for t in due_tomorrow:
                        lines.append(f"  • {t.text}")
                tasks_block = "\n".join(lines)

            text = (
                "🌅 <b>Доброе утро! Дайджест Grandis Group</b>\n"
                "━━━━━━━━━━━━━━━━━━━━\n\n"
                f"🌤 <b>Погода в Минске:</b>\n{weather}\n\n"
                f"💱 <b>Курсы валют (BYN):</b>\n{rates}"
                f"{tasks_block}\n\n"
                "━━━━━━━━━━━━━━━━━━━━\n"
                "Хорошего рабочего дня! 💼"
            )
            await bot.send_message(user.telegram_id, text, parse_mode="HTML")
        except Exception:
            pass


async def send_deadline_notifications(bot: Bot):
    users = await get_all_users()
    for user in users:
        try:
            due_today, due_tomorrow = await get_deadline_tasks(user.telegram_id)
            if not due_today and not due_tomorrow:
                continue
            lines = ["📋 <b>Напоминание о задачах:</b>\n"]
            if due_today:
                lines.append("🔴 <b>Срок сегодня:</b>")
                for t in due_today:
                    lines.append(f"  • {t.text}")
            if due_tomorrow:
                lines.append("\n🟡 <b>Срок завтра:</b>")
                for t in due_tomorrow:
                    lines.append(f"  • {t.text}")
            await bot.send_message(user.telegram_id, "\n".join(lines), parse_mode="HTML")
        except Exception:
            pass


async def check_and_send_reminders(bot: Bot):
    reminders = await get_due_reminders()
    for reminder in reminders:
        try:
            repeat_label = {
                RepeatType.DAILY: " 🔁 ежедневно",
                RepeatType.WEEKDAYS: " 🔁 по будням",
                RepeatType.WEEKLY: " 🔁 еженедельно",
                RepeatType.MONTHLY: " 🔁 ежемесячно",
            }.get(reminder.repeat, "")

            await bot.send_message(
                reminder.user_id,
                f"🔔 <b>Напоминание{repeat_label}!</b>\n\n{reminder.text}",
                parse_mode="HTML",
            )
            if reminder.repeat == RepeatType.NONE:
                await mark_reminder_sent(reminder.id)
            else:
                await reschedule_reminder(reminder)
        except Exception:
            pass


async def check_ikea_prices(bot: Bot):
    """Проверяет цены в watchlist раз в день."""
    items = await get_all_watchlist()
    for item in items:
        try:
            results = await search_ikea(item.query, max_results=1)
            if not results:
                continue
            new_price = results[0].get("price")
            if new_price is None:
                continue

            old_price = item.last_price
            await update_watchlist_price(item.id, new_price)

            if old_price and abs(new_price - old_price) >= 1:
                direction = "📉 упала" if new_price < old_price else "📈 выросла"
                diff = abs(new_price - old_price)
                name = item.name or item.query
                await bot.send_message(
                    item.user_id,
                    f"👁 <b>Изменение цены IKEA</b>\n\n"
                    f"<b>{name}</b>\n"
                    f"Цена {direction}: <b>{old_price:.0f} → {new_price:.0f} PLN</b> ({diff:+.0f})",
                    parse_mode="HTML",
                )
        except Exception:
            pass


def setup_scheduler(bot: Bot):
    scheduler.add_job(
        send_morning_digest,
        trigger="cron", hour=8, minute=0,
        args=[bot], id="morning_digest", replace_existing=True,
    )
    scheduler.add_job(
        send_deadline_notifications,
        trigger="cron", hour=9, minute=15,
        args=[bot], id="deadline_notify", replace_existing=True,
    )
    scheduler.add_job(
        check_and_send_reminders,
        trigger="interval", seconds=15,
        args=[bot], id="reminder_checker", replace_existing=True,
    )
    scheduler.add_job(
        check_ikea_prices,
        trigger="cron", hour=10, minute=0,
        args=[bot], id="ikea_price_check", replace_existing=True,
    )
    scheduler.start()
