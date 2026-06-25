import asyncio


async def quick_translate(text: str, src: str = "auto", tgt: str = "ru") -> str:
    loop = asyncio.get_event_loop()

    def _translate():
        from deep_translator import GoogleTranslator
        return GoogleTranslator(source=src, target=tgt).translate(text)

    try:
        return await loop.run_in_executor(None, _translate)
    except Exception as e:
        return f"❌ Ошибка перевода: {e}"
