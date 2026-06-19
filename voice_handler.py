import speech_recognition as sr
from gtts import gTTS
import io
import os
import sys
import shutil
import tempfile
import base64
import warnings
from pydub import AudioSegment
from pydub.utils import which
from typing import Optional, Tuple

# Fix ffmpeg path automatically
def _setup_ffmpeg():
    # Check if ffmpeg is already on PATH
    if which("ffmpeg"):
        return True

    # Common Windows install locations
    windows_paths = [
        r"C:\ffmpeg\bin\ffmpeg.exe",
        r"C:\Program Files\ffmpeg\bin\ffmpeg.exe",
        r"C:\Users\Hp\ffmpeg\bin\ffmpeg.exe",
        os.path.join(os.environ.get("USERPROFILE", ""), "ffmpeg", "bin", "ffmpeg.exe"),
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "WinGet",
                     "Packages", "Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe",
                     "ffmpeg-7.1-full_build", "bin", "ffmpeg.exe"),
    ]

    for path in windows_paths:
        if os.path.exists(path):
            AudioSegment.converter = path
            AudioSegment.ffmpeg = path
            AudioSegment.ffprobe = path.replace("ffmpeg.exe", "ffprobe.exe")
            return True

    return False

_ffmpeg_available = _setup_ffmpeg()
if not _ffmpeg_available:
    warnings.filterwarnings("ignore", message="Couldn't find ffmpeg or avconv")


TTS_LANG_CODES = {
    "Hindi":    "hi",
    "Tamil":    "ta",
    "Bengali":  "bn",
    "Telugu":   "te",
    "Marathi":  "mr",
    "Gujarati": "gu",
    "Kannada":  "kn",
    "Odia":     "or",
    "Punjabi":  "pa",
    "Urdu":     "ur",
    "English":  "en",
}

# SpeechRecognition language codes
STT_LANG_CODES = {
    "Hindi":    "hi-IN",
    "Tamil":    "ta-IN",
    "Bengali":  "bn-IN",
    "Telugu":   "te-IN",
    "Marathi":  "mr-IN",
    "Gujarati": "gu-IN",
    "Kannada":  "kn-IN",
    "Odia":     "or-IN",
    "Punjabi":  "pa-IN",
    "Urdu":     "ur-PK",
    "English":  "en-IN",
}


def text_to_speech(text: str, language: str) -> Optional[bytes]:
    try:
        lang_code = TTS_LANG_CODES.get(language, "en")

        clean_text = ""
        for char in text:
            if ord(char) < 65536:
                clean_text += char

        clean_text = clean_text.strip()
        if not clean_text:
            return None

        tts = gTTS(text=clean_text, lang=lang_code, slow=False)
        audio_buffer = io.BytesIO()
        tts.write_to_fp(audio_buffer)
        audio_buffer.seek(0)
        return audio_buffer.read()

    except Exception as e:
        print(f"TTS Error: {e}")
        return None


def speech_to_text_from_mic(audio_segment: AudioSegment, language: str) -> Tuple[bool, str]:
    if not _ffmpeg_available:
        return False, (
            "⚠️ ffmpeg not found. Install it to use voice input:\n"
            "Run in terminal: winget install ffmpeg\n"
            "Then restart the app."
        )

    try:
        recognizer = sr.Recognizer()
        lang_code = STT_LANG_CODES.get(language, "hi-IN")

        audio_segment = audio_segment.set_channels(1).set_frame_rate(16000)

        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp_file:
            tmp_path = tmp_file.name
            audio_segment.export(tmp_path, format="wav")

        try:
            with sr.AudioFile(tmp_path) as source:
                recognizer.adjust_for_ambient_noise(source, duration=0.3)
                audio_data = recognizer.record(source)

            text = recognizer.recognize_google(audio_data, language=lang_code)
            return True, text

        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

    except sr.UnknownValueError:
        return False, "Could not understand. Please speak clearly and try again."
    except sr.RequestError as e:
        return False, f"Speech service error: {str(e)}. Check internet connection."
    except Exception as e:
        return False, f"Audio processing error: {str(e)}"


def get_audio_html(audio_bytes: bytes) -> str:
    audio_b64 = base64.b64encode(audio_bytes).decode()
    return f"""
    <audio controls autoplay style="width: 100%; margin-top: 8px;">
        <source src="data:audio/mp3;base64,{audio_b64}" type="audio/mp3">
        Your browser does not support the audio element.
    </audio>
    """
