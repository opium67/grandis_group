import io
from groq import AsyncGroq
from config import settings

_client = AsyncGroq(api_key=settings.GROQ_API_KEY)


async def transcribe(audio_bytes: bytes, filename: str = "voice.ogg") -> str:
    """Транскрибирует аудио через Groq Whisper. Возвращает текст или пустую строку."""
    audio_file = io.BytesIO(audio_bytes)
    audio_file.name = filename
    try:
        result = await _client.audio.transcriptions.create(
            model="whisper-large-v3-turbo",
            file=audio_file,
            language="ru",
            response_format="text",
        )
        return result.strip() if isinstance(result, str) else result.text.strip()
    except Exception as e:
        raise RuntimeError(f"Whisper error: {e}") from e
