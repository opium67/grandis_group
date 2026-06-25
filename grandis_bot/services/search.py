import asyncio
from ddgs import DDGS


async def web_search(query: str, max_results: int = 5) -> list[dict]:
    loop = asyncio.get_event_loop()

    def _search():
        # пробуем без региона, потом с регионом
        try:
            with DDGS() as ddgs:
                results = list(ddgs.text(query, max_results=max_results))
                if results:
                    return results
        except Exception:
            pass
        try:
            with DDGS() as ddgs:
                return list(ddgs.text(query, max_results=max_results, region="ru-ru"))
        except Exception:
            return []

    try:
        return await asyncio.wait_for(
            loop.run_in_executor(None, _search),
            timeout=15.0
        )
    except Exception:
        return []


def format_search_results(query: str, results: list[dict]) -> str:
    if not results:
        return (
            f"🔍 По запросу «<b>{query}</b>» ничего не нашлось в интернете.\n\n"
            f"Попробуй уточнить запрос или добавь ключевые слова."
        )

    lines = [f"🔍 <b>{query}</b>\n"]
    for i, r in enumerate(results[:4], 1):
        title = r.get("title", "").strip()
        body = r.get("body", "").strip()
        url = r.get("href", "")
        snippet = body[:220] + "..." if len(body) > 220 else body
        lines.append(f"<b>{i}. {title}</b>\n{snippet}\n<a href='{url}'>Подробнее →</a>\n")

    return "\n".join(lines)
