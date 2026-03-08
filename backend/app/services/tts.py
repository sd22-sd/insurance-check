import edge_tts
import base64

VOICE_MAP = {
    "en": "en-US-JennyNeural",
    "hi": "hi-IN-SwaraNeural"
}

async def speak(text, language):
    try:
        communicate = edge_tts.Communicate(text, VOICE_MAP[language])
        audio_bytes = b""

        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_bytes += chunk["data"]

        return base64.b64encode(audio_bytes).decode()
    except Exception as e:
        print("TTS error:", e)
        return ""