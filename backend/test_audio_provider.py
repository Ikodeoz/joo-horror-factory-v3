import anyio
import httpx
import pytest

import audio_provider


def test_elevenlabs_sends_api_key_and_returns_mp3_bytes(monkeypatch):
    monkeypatch.setenv("ELEVENLABS_API_KEY", "test-eleven-key")
    monkeypatch.setenv("ELEVENLABS_VOICE_ID", "test-voice")
    monkeypatch.setenv("ELEVENLABS_MODEL_ID", "eleven_multilingual_v2")
    captured = {}

    async def handler(request):
        captured["url"] = str(request.url)
        captured["key"] = request.headers.get("xi-api-key")
        captured["body"] = __import__("json").loads(request.content)
        return httpx.Response(200, content=b"fake-mp3-audio")

    async def run():
        return await audio_provider.generate_speech(
            "Jangan buka pintu itu.", transport=httpx.MockTransport(handler)
        )

    result = anyio.run(run)
    assert result == b"fake-mp3-audio"
    assert captured["url"] == (
        "https://api.elevenlabs.io/v1/text-to-speech/test-voice"
        "?output_format=mp3_44100_128"
    )
    assert captured["key"] == "test-eleven-key"
    assert captured["body"] == {
        "text": "Jangan buka pintu itu.",
        "model_id": "eleven_multilingual_v2",
    }


def test_elevenlabs_requires_credentials(monkeypatch):
    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
    monkeypatch.delenv("ELEVENLABS_VOICE_ID", raising=False)

    async def run():
        await audio_provider.generate_speech("Halo")

    with pytest.raises(audio_provider.AudioProviderNotConfigured):
        anyio.run(run)


def test_elevenlabs_rejects_empty_text(monkeypatch):
    monkeypatch.setenv("ELEVENLABS_API_KEY", "test-key")
    monkeypatch.setenv("ELEVENLABS_VOICE_ID", "test-voice")

    async def run():
        await audio_provider.generate_speech("   ")

    with pytest.raises(ValueError):
        anyio.run(run)


def test_elevenlabs_sanitizes_provider_errors(monkeypatch):
    monkeypatch.setenv("ELEVENLABS_API_KEY", "test-key")
    monkeypatch.setenv("ELEVENLABS_VOICE_ID", "test-voice")

    async def handler(_request):
        return httpx.Response(401, text="sensitive provider response")

    async def run():
        await audio_provider.generate_speech(
            "Halo", transport=httpx.MockTransport(handler)
        )

    with pytest.raises(audio_provider.AudioProviderRequestError) as error:
        anyio.run(run)
    assert "sensitive provider response" not in str(error.value)
