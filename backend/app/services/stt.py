import io
import wave
from groq import Groq
from app.core.config import GROQ_API_KEY

client = Groq(api_key=GROQ_API_KEY)

def pcm_to_wav_bytes(audio_bytes, sample_rate=48000):
    buffer = io.BytesIO()

    with wave.open(buffer, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)  # 16-bit
        wf.setframerate(sample_rate)
        wf.writeframes(audio_bytes)

    buffer.seek(0)
    return buffer.read()

def transcribe(audio_bytes, language):
    wav_bytes = pcm_to_wav_bytes(audio_bytes)

    result = client.audio.transcriptions.create(
        file=("audio.wav", wav_bytes, "audio/wav"),
        model="whisper-large-v3",
        language=language
    )

    return result.text