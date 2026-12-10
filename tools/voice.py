
import os
from groq import Groq
from dotenv import load_dotenv

import asyncio
import edge_tts
from pathlib import Path

load_dotenv()

client = Groq(api_key=os.getenv("GROQ_API_KEY"))


def transcribe_audio(audio_file):
    """Convert uploaded audio into text using Groq Whisper."""

    transcription = client.audio.transcriptions.create(
        file=(
            audio_file.name,
            audio_file.getvalue()
        ),
        model="whisper-large-v3-turbo",
        response_format="text"
    )

    return transcription




async def generate_speech(text, output_file="response.mp3"):
    """Convert AI response text into speech."""

    voice = "en-US-AriaNeural"

    communication = edge_tts.Communicate(text, voice)
    await communication.save(output_file)

    return output_file


def text_to_speech(text, output_file="response.mp3"):
    return asyncio.run(generate_speech(text, output_file))

if __name__ == "__main__":
    import sounddevice as sd
    import soundfile as sf

    print("Speak for 5 seconds...")

    recording = sd.rec(
        int(5 * 16000),
        samplerate=16000,
        channels=1
    )

    sd.wait()

    sf.write("test_voice.wav", recording, 16000)

    with open("test_voice.wav", "rb") as audio:
        transcription = client.audio.transcriptions.create(
            file=("test_voice.wav", audio.read()),
            model="whisper-large-v3-turbo",
            response_format="text"
        )

    print("You said:", transcription)

