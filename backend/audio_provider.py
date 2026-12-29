"""Server-side ElevenLabs text-to-speech adapter."""
from __future__ import annotations

import os

import httpx


class AudioProviderNotConfigured(RuntimeError):
    pass


class AudioProviderRequestError(RuntimeError):
    pass


def audio_provider_configured() -> bool:
    return bool(
        os.getenv("ELEVENLABS_API_KEY")
        and os.getenv("ELEVENLABS_VOICE_ID")
    )


async def generate_speech(
    text: str,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
) -> bytes:
    api_key = os.getenv("ELEVENLABS_API_KEY", "")
    voice_id = os.getenv("ELEVENLABS_VOICE_ID", "")
    model_id = os.getenv("ELEVENLABS_MODEL_ID", "eleven_multilingual_v2")
    output_format = os.getenv("ELEVENLABS_OUTPUT_FORMAT", "mp3_44100_128")

    if not api_key or not voice_id:
        raise AudioProviderNotConfigured("ElevenLabs is not configured on the server")
    if not text.strip() or len(text) > 5000:
        raise ValueError("Speech text must contain 1 to 5000 characters")

    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    try:
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(120.0, connect=10.0),
            transport=transport,
        ) as client:
            response = await client.post(
                url,
                params={"output_format": output_format},
                headers={"xi-api-key": api_key, "Content-Type": "application/json"},
                json={"text": text, "model_id": model_id},
            )
            response.raise_for_status()
            audio = response.content
            if not audio or len(audio) > 25_000_000:
                raise ValueError("ElevenLabs returned empty or oversized audio")
            return audio
    except AudioProviderNotConfigured:
        raise
    except ValueError:
        raise
    except Exception as exc:
        # Never expose provider response bodies or credentials to API clients.
        raise AudioProviderRequestError(
            "ElevenLabs speech generation failed"
        ) from exc
