import aiohttp
from datetime import datetime

NBB_API = "https://api.nbrb.by/exrates/rates?periodicity=0"
ER_API = "https://open.er-api.com/v6/latest/USD"

DISPLAY = {
    "USD": "🇺🇸 USD",
    "EUR": "🇪🇺 EUR",
    "PLN": "🇵🇱 PLN",
    "RUB": "🇷🇺 RUB",
}

_rates_cache: dict[str, float] = {}
_cache_date: str = ""


async def _nbb_rates(session: aiohttp.ClientSession) -> dict[str, float]:
    try:
        async with session.get(NBB_API, timeout=aiohttp.ClientTimeout(total=8)) as r:
            if r.status != 200:
                return {}
            data = await r.json(content_type=None)
        return {
            item["Cur_Abbreviation"]: item["Cur_OfficialRate"] / (item["Cur_Scale"] or 1)
            for item in data
            if item.get("Cur_Abbreviation") and item.get("Cur_OfficialRate")
        }
    except Exception:
        return {}


async def _er_rates(session: aiohttp.ClientSession) -> dict[str, float]:
    """open.er-api: возвращает BYN за 1 единицу для USD/EUR/PLN/RUB."""
    try:
        async with session.get(ER_API, timeout=aiohttp.ClientTimeout(total=8)) as r:
            if r.status != 200:
                return {}
            data = await r.json(content_type=None)
        raw = data.get("rates", {})
        byn = raw.get("BYN")
        if not byn:
            return {}
        result = {"USD": byn}
        for code in ("EUR", "PLN", "RUB"):
            if raw.get(code):
                result[code] = byn / raw[code]
        return result
    except Exception:
        return {}


async def _fetch_rates() -> dict[str, float]:
    global _rates_cache, _cache_date
    today = datetime.now().strftime("%Y-%m-%d")
    if _cache_date == today and _rates_cache:
        return _rates_cache

    async with aiohttp.ClientSession() as session:
        nbb = await _nbb_rates(session)
        er = await _er_rates(session)

        if nbb:
            rates = {k: nbb[k] for k in ("USD", "EUR", "RUB") if k in nbb}
            # PLN нет в ежедневном списке НБ РБ — считаем через EUR кросс-курс
            if er.get("EUR") and er.get("PLN") and rates.get("EUR"):
                eur_pln_ratio = er["EUR"] / er["PLN"]   # сколько PLN в 1 EUR (рыночный)
                rates["PLN"] = rates["EUR"] / eur_pln_ratio
            elif er.get("PLN"):
                rates["PLN"] = er["PLN"]
        else:
            rates = er  # НБ РБ недоступен — используем open.er-api

    if rates:
        _rates_cache = rates
        _cache_date = today
    return _rates_cache


async def get_currency_rates() -> str:
    rates = await _fetch_rates()
    if not rates:
        return "❌ Не удалось получить курсы"
    lines = []
    for code, label in DISPLAY.items():
        rate = rates.get(code)
        if not rate:
            continue
        if code == "RUB":
            lines.append(f"{label} (100): <b>{rate * 100:.4f} BYN</b>")
        else:
            lines.append(f"{label}: <b>{rate:.4f} BYN</b>")
    return "\n".join(lines)


async def get_rate_value(currency: str) -> float | None:
    rates = await _fetch_rates()
    if currency.upper() == "BYN":
        return 1.0
    return rates.get(currency.upper())
