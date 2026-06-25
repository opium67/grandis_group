import aiohttp

WTTR_URL = "https://wttr.in/Minsk?format=j1"

CONDITIONS_RU = {
    "Sunny": "Ясно ☀️", "Clear": "Ясно ☀️", "Partly cloudy": "Переменная облачность ⛅",
    "Cloudy": "Облачно ☁️", "Overcast": "Пасмурно 🌥", "Mist": "Туман 🌫",
    "Fog": "Туман 🌫", "Light rain": "Лёгкий дождь 🌧", "Moderate rain": "Дождь 🌧",
    "Heavy rain": "Сильный дождь 🌧", "Light snow": "Лёгкий снег 🌨",
    "Moderate snow": "Снег 🌨", "Heavy snow": "Сильный снег ❄️",
    "Thundery outbreaks possible": "Гроза ⛈", "Blizzard": "Метель 🌨",
    "Patchy rain possible": "Возможен дождь 🌦", "Patchy snow possible": "Возможен снег 🌨",
    "Light drizzle": "Морось 🌧", "Light sleet": "Мокрый снег 🌨",
}

WIND_DIR = {
    "N": "С", "NE": "СВ", "E": "В", "SE": "ЮВ",
    "S": "Ю", "SW": "ЮЗ", "W": "З", "NW": "СЗ",
}


async def get_weather_minsk() -> str:
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(WTTR_URL, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                if resp.status != 200:
                    return "❌ Не удалось получить погоду"
                data = await resp.json(content_type=None)

        current = data["current_condition"][0]
        desc_en = current["weatherDesc"][0]["value"]
        desc = CONDITIONS_RU.get(desc_en, desc_en)
        temp = int(current["temp_C"])
        feels = int(current["FeelsLikeC"])
        humidity = current["humidity"]
        wind_kmh = current["windspeedKmph"]
        wind_dir = WIND_DIR.get(current["winddir16Point"], current["winddir16Point"])

        return (
            f"{desc}, <b>{temp:+d}°C</b> (ощущается {feels:+d}°C)\n"
            f"💧 Влажность: {humidity}% | 💨 {wind_dir} {wind_kmh} км/ч"
        )
    except Exception as e:
        return f"❌ Ошибка погоды: {e}"
