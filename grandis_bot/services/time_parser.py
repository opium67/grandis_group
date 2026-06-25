import re
from datetime import datetime, timedelta

# ── Словари ────────────────────────────────────────────────────

WEEKDAYS = {
    "понедельник": 0, "в понедельник": 0,
    "вторник": 1, "во вторник": 1,
    "среда": 2, "среду": 2, "в среду": 2,
    "четверг": 3, "в четверг": 3,
    "пятница": 4, "пятницу": 4, "в пятницу": 4,
    "суббота": 5, "субботу": 5, "в субботу": 5,
    "воскресенье": 6, "воскресение": 6, "в воскресенье": 6,
}

MONTHS = {
    "января": 1, "февраля": 2, "марта": 3, "апреля": 4,
    "мая": 5, "июня": 6, "июля": 7, "августа": 8,
    "сентября": 9, "октября": 10, "ноября": 11, "декабря": 12,
}

# слова-числа
WORD_NUMBERS = {
    "одну": 1, "одной": 1, "одного": 1, "один": 1, "одна": 1, "раз": 1,
    "пару": 2, "пара": 2, "две": 2, "двух": 2, "два": 2,
    "три": 3, "трёх": 3, "трех": 3, "несколько": 3,
    "четыре": 4, "четырёх": 4,
    "пять": 5, "шесть": 6, "семь": 7, "восемь": 8, "девять": 9, "десять": 10,
    "пятнадцать": 15, "двадцать": 20, "тридцать": 30, "сорок": 40,
    "полчаса": None,  # специальный кейс
    "четверть": None,
}

TIME_OF_DAY = {
    "утром": 9, "утра": 9,
    "днём": 13, "дня": 13,
    "вечером": 19, "вечера": 19,
    "ночью": 23, "ночи": 23,
}


def _get_number(text: str) -> int | None:
    """Извлекает число из текста — цифрами или словом."""
    m = re.search(r"\b(\d+)\b", text)
    if m:
        return int(m.group(1))
    for word, val in WORD_NUMBERS.items():
        if word in text and val is not None:
            return val
    return None


def _parse_hhmm(text: str) -> tuple[int, int] | None:
    """Парсит время вида HH:MM или HH.MM или просто HH."""
    m = re.search(r"\b(\d{1,2})[:\.](\d{2})\b", text)
    if m:
        h, mn = int(m.group(1)), int(m.group(2))
        if 0 <= h <= 23 and 0 <= mn <= 59:
            return h, mn
    # просто час: "в 9", "в 18"
    m = re.search(r"\bв\s+(\d{1,2})\b", text)
    if m:
        h = int(m.group(1))
        if 0 <= h <= 23:
            return h, 0
    return None


def _apply_time_of_day(text: str, base: datetime) -> datetime:
    """Применяет 'утром', 'вечером' и т.д."""
    for word, hour in TIME_OF_DAY.items():
        if word in text:
            return base.replace(hour=hour, minute=0, second=0, microsecond=0)
    return base


def parse_reminder_time(text: str) -> datetime | None:
    t = text.lower().strip()
    now = datetime.now()

    # ── через N секунд / минут / часов / дней / недель ──────────
    pattern_through = re.compile(
        r"через\s+"
        r"(полчаса|четверть\s+часа|\d+|одну?|одного|пару|пара|две?|двух|три|трёх|трех|несколько|"
        r"четыре|пять|шесть|семь|восемь|девять|десять|пятнадцать|двадцать|тридцать|сорок)\s*"
        r"(сек\w*|мин\w*|час\w*|ден\w*|дн\w*|сут\w*|неде\w*|нед\b)?"
    )
    m = pattern_through.search(t)
    if m:
        amount_str = m.group(1).strip()
        unit = (m.group(2) or "").strip()

        if amount_str == "полчаса":
            return now + timedelta(minutes=30)
        if "четверть" in amount_str:
            return now + timedelta(minutes=15)

        n = _get_number(amount_str) or 1

        if not unit or unit.startswith("мин"):
            return now + timedelta(minutes=n)
        if unit.startswith("сек"):
            return now + timedelta(seconds=n)
        if unit.startswith("час"):
            return now + timedelta(hours=n)
        if unit.startswith(("ден", "дн", "сут")):
            return now + timedelta(days=n)
        if unit.startswith("неде") or unit.startswith("нед"):
            return now + timedelta(weeks=n)
        # если единица не указана — минуты по умолчанию
        return now + timedelta(minutes=n)

    # ── послезавтра ──────────────────────────────────────────────
    if "послезавтра" in t:
        base = now + timedelta(days=2)
        hm = _parse_hhmm(t)
        if hm:
            return base.replace(hour=hm[0], minute=hm[1], second=0, microsecond=0)
        return _apply_time_of_day(t, base.replace(hour=9, minute=0, second=0, microsecond=0))

    # ── завтра ──────────────────────────────────────────────────
    if "завтра" in t:
        base = now + timedelta(days=1)
        hm = _parse_hhmm(t)
        if hm:
            return base.replace(hour=hm[0], minute=hm[1], second=0, microsecond=0)
        return _apply_time_of_day(t, base.replace(hour=9, minute=0, second=0, microsecond=0))

    # ── сегодня ─────────────────────────────────────────────────
    if "сегодня" in t:
        hm = _parse_hhmm(t)
        if hm:
            candidate = now.replace(hour=hm[0], minute=hm[1], second=0, microsecond=0)
            if candidate <= now:
                candidate += timedelta(days=1)
            return candidate
        base = _apply_time_of_day(t, now.replace(second=0, microsecond=0))
        if base <= now:
            base += timedelta(days=1)
        return base

    # ── день недели ─────────────────────────────────────────────
    for day_name in sorted(WEEKDAYS.keys(), key=len, reverse=True):
        if day_name in t:
            day_num = WEEKDAYS[day_name]
            hm = _parse_hhmm(t)
            h, mn = hm if hm else (9, 0)
            days_ahead = (day_num - now.weekday()) % 7 or 7
            target = now + timedelta(days=days_ahead)
            return target.replace(hour=h, minute=mn, second=0, microsecond=0)

    # ── DD.MM или DD/MM в HH:MM ──────────────────────────────────
    m = re.search(r"(\d{1,2})[./](\d{1,2})(?:[./](\d{4}))?", t)
    if m:
        day, month = int(m.group(1)), int(m.group(2))
        year = int(m.group(3)) if m.group(3) else now.year
        hm = _parse_hhmm(t)
        h, mn = hm if hm else (9, 0)
        try:
            return datetime(year, month, day, h, mn, 0)
        except ValueError:
            pass

    # ── DD месяца в HH:MM ───────────────────────────────────────
    for month_name, month_num in MONTHS.items():
        m = re.search(rf"(\d{{1,2}})\s+{month_name}", t)
        if m:
            day = int(m.group(1))
            hm = _parse_hhmm(t)
            h, mn = hm if hm else (9, 0)
            try:
                dt = datetime(now.year, month_num, day, h, mn, 0)
                if dt < now:
                    dt = dt.replace(year=now.year + 1)
                return dt
            except ValueError:
                pass

    # ── просто HH:MM (сегодня или завтра если уже прошло) ───────
    hm = _parse_hhmm(t)
    if hm:
        candidate = now.replace(hour=hm[0], minute=hm[1], second=0, microsecond=0)
        if candidate <= now:
            candidate += timedelta(days=1)
        return candidate

    # ── время суток без часа ("вечером", "утром") ───────────────
    for word, hour in TIME_OF_DAY.items():
        if word in t:
            candidate = now.replace(hour=hour, minute=0, second=0, microsecond=0)
            if candidate <= now:
                candidate += timedelta(days=1)
            return candidate

    return None


def extract_reminder_text(full_text: str) -> tuple[str, str]:
    """
    Разбивает текст на (что напомнить, когда).
    Например: "напомни позвонить клиенту через 2 часа"
    → ("позвонить клиенту", "через 2 часа")
    """
    t = full_text

    # убираем слова-триггеры
    triggers = [
        "напомни мне пожалуйста", "напомни пожалуйста", "напомни мне",
        "поставь напоминание", "создай напоминание", "добавь напоминание",
        "напомни",
    ]
    for trigger in triggers:
        t = re.sub(re.escape(trigger), "", t, flags=re.IGNORECASE).strip()

    # паттерны времени для вырезания (от длинных к коротким)
    time_patterns = [
        r"через\s+(?:полчаса|четверть\s+часа|\d+|пару|пара|две?|двух|три|несколько|одну?)\s*(?:сек\w*|мин\w*|час\w*|ден\w*|дн\w*|сут\w*|неде\w*|нед\b)?",
        r"послезавтра(?:\s+(?:в\s+\d{1,2}[:.]\d{2}|\w+ом|\w+ём|\w+ем))?",
        r"завтра(?:\s+(?:в\s+\d{1,2}[:.]\d{2}|\w+ом|\w+ём|\w+ем))?",
        r"сегодня(?:\s+(?:в\s+\d{1,2}[:.]\d{2}|\w+ом|\w+ём|\w+ем))?",
        r"в\s+(?:понедельник|вторник|среду|четверг|пятницу|субботу|воскресенье|воскресение)\w*(?:\s+в\s+\d{1,2}[:.]\d{2})?",
        r"\d{1,2}[./]\d{1,2}(?:[./]\d{4})?(?:\s+в\s+\d{1,2}[:.]\d{2})?",
        r"\d{1,2}\s+(?:января|февраля|марта|апреля|мая|июня|июля|августа|сентября|октября|ноября|декабря)(?:\s+в\s+\d{1,2}[:.]\d{2})?",
        r"в\s+\d{1,2}[:.]\d{2}",
        r"(?:утром|утра|днём|дня|вечером|вечера|ночью|ночи)",
    ]

    time_part = ""
    reminder_text = t
    for pattern in time_patterns:
        m = re.search(pattern, reminder_text, flags=re.IGNORECASE)
        if m:
            time_part = m.group(0).strip()
            reminder_text = (reminder_text[:m.start()] + " " + reminder_text[m.end():]).strip()
            break

    return reminder_text.strip() or full_text.strip(), time_part.strip()
