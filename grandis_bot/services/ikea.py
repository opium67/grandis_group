import re
import asyncio
from ddgs import DDGS

IKEA_PL_BASE = "ikea.com/pl"
_PRICE_RE = re.compile(r"([\d\s]+[.,]\d{2})\s*(?:zł|PLN)", re.IGNORECASE)
_ARTICLE_RE = re.compile(r"-(\d{8})/?(?:[?#]|$)")


def _is_ikea_url(url: str) -> bool:
    return IKEA_PL_BASE in url


def _is_product_url(url: str) -> bool:
    return IKEA_PL_BASE in url and ("/p/" in url or "/products/" in url)


def _parse_result(r: dict, product_only: bool = True) -> dict | None:
    url = r.get("href", "")
    title = r.get("title", "").strip()
    body = r.get("body", "").strip()

    if product_only and not _is_product_url(url):
        return None
    if not product_only and not _is_ikea_url(url):
        return None

    price_m = _PRICE_RE.search(body) or _PRICE_RE.search(title)
    price = None
    if price_m and price_m.group(1):
        try:
            price = float(price_m.group(1).replace(" ", "").replace(",", "."))
        except ValueError:
            pass

    article = None
    art_m = _ARTICLE_RE.search(url)
    if art_m:
        article = art_m.group(1).lstrip("0")

    name = re.sub(r"\s*[-–|]\s*IKEA.*$", "", title, flags=re.IGNORECASE).strip() or title

    return {
        "name": name,
        "price": price,
        "currency": "PLN",
        "article": article,
        "url": url,
        "snippet": body[:200],
    }


def _run_search(query: str, max_results: int) -> list[dict]:
    queries = [
        f"{query} IKEA Polska",
        f"{query} ikea.com/pl",
        f"IKEA {query} cena PLN",
    ]
    for q in queries:
        try:
            with DDGS() as ddgs:
                raw = list(ddgs.text(q, max_results=20, region="pl-pl"))

            # Сначала ищем страницы товаров /p/
            results, seen = [], set()
            for r in raw:
                item = _parse_result(r, product_only=True)
                if item and item["url"] not in seen:
                    seen.add(item["url"])
                    results.append(item)
                    if len(results) >= max_results:
                        break

            # Если товаров нет — берём любые ikea.com/pl страницы
            if not results:
                for r in raw:
                    item = _parse_result(r, product_only=False)
                    if item and item["url"] not in seen:
                        seen.add(item["url"])
                        results.append(item)
                        if len(results) >= max_results:
                            break

            if results:
                return results
        except Exception:
            continue
    return []


async def search_ikea(query: str, max_results: int = 5) -> list[dict]:
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, _run_search, query, max_results)


def format_product(p: dict) -> str:
    article = f" · <code>{p['article']}</code>" if p.get("article") else ""
    price_str = f"\n💰 <b>{p['price']:.2f} PLN</b>" if p.get("price") else ""
    url = p.get("url", "")
    link = f'\n🔗 <a href="{url}">Открыть на IKEA Poland</a>' if url else ""
    return f"📦 <b>{p['name']}</b>{article}{price_str}{link}"


def format_search_results(query: str, results: list[dict]) -> str:
    if not results:
        return (
            f"🔍 Товар <b>«{query}»</b> не найден на IKEA Poland.\n\n"
            f"<i>Попробуй: английское написание (LACK, BILLY), или артикул из 8 цифр.</i>"
        )
    header = f"🔍 <b>IKEA Poland · «{query}»</b>\n\n"
    return header + "\n\n".join(format_product(p) for p in results)
