from __future__ import annotations

import asyncio
import hashlib
import platform
import subprocess
import threading
from pathlib import Path

from PyQt6.QtCore import QObject, QUrl, pyqtSignal
from PyQt6.QtMultimedia import QAudioOutput, QMediaPlayer

VOICE_MAP: dict[str, str] = {
    "en-US": "en-US-AriaNeural",
    "en-GB": "en-GB-SoniaNeural",
    "zh-CN": "zh-CN-XiaoxiaoNeural",
    "zh-TW": "zh-TW-HsiaoChenNeural",
    "ja-JP": "ja-JP-NanamiNeural",
    "ko-KR": "ko-KR-SunHiNeural",
    "vi-VN": "vi-VN-HoaiMyNeural",
    "fr-FR": "fr-FR-DeniseNeural",
    "de-DE": "de-DE-KatjaNeural",
    "es-ES": "es-ES-ElviraNeural",
}


class TTSEngine(QObject):
    """Non-blocking Edge-TTS engine with local audio cache and native OS fallback."""

    audio_ready = pyqtSignal(str)
    playback_started = pyqtSignal()
    playback_finished = pyqtSignal()
    error_occurred = pyqtSignal(str)

    def __init__(self, cache_dir: Path | None = None, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.cache_dir = cache_dir or (Path(__file__).resolve().parent / "data" / "tts_cache")
        self.cache_dir.mkdir(parents=True, exist_ok=True)

        self._audio_output = QAudioOutput(self)
        self._audio_output.setVolume(0.95)
        self._player = QMediaPlayer(self)
        self._player.setAudioOutput(self._audio_output)

        self._player.playbackStateChanged.connect(self._on_state_changed)
        self.audio_ready.connect(self._play_file)
        self._request_id = 0

    def _on_state_changed(self, state: QMediaPlayer.PlaybackState) -> None:
        if state == QMediaPlayer.PlaybackState.PlayingState:
            self.playback_started.emit()
        elif state == QMediaPlayer.PlaybackState.StoppedState:
            self.playback_finished.emit()

    def _resolve_voice(self, lang: str) -> str:
        if lang in VOICE_MAP:
            return VOICE_MAP[lang]
        prefix = lang.split("-")[0].lower()
        for key, voice in VOICE_MAP.items():
            if key.lower().startswith(prefix):
                return voice
        return VOICE_MAP["en-US"]

    def speak(self, text: str, lang: str = "en-US", speed: float = 1.0) -> None:
        clean_text = text.strip()
        if not clean_text:
            return

        self._request_id += 1
        req_id = self._request_id
        voice = self._resolve_voice(lang)
        rate_str = "-20%" if speed <= 0.85 else "+0%"

        key = hashlib.sha256(f"{clean_text}|{voice}|{rate_str}".encode("utf-8")).hexdigest()[:24]
        out_path = self.cache_dir / f"{key}.mp3"

        if out_path.exists() and out_path.stat().st_size > 0:
            self.audio_ready.emit(str(out_path))
            return

        thread = threading.Thread(
            target=self._synthesize_worker,
            args=(req_id, clean_text, voice, rate_str, out_path, speed),
            daemon=True,
        )
        thread.start()

    def _synthesize_worker(
        self,
        req_id: int,
        text: str,
        voice: str,
        rate_str: str,
        out_path: Path,
        speed: float,
    ) -> None:
        try:
            import edge_tts

            async def _run() -> None:
                communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate_str)
                await communicate.save(str(out_path))

            asyncio.run(_run())
            if req_id == self._request_id and out_path.exists() and out_path.stat().st_size > 0:
                self.audio_ready.emit(str(out_path))
                return
        except Exception:
            if out_path.exists():
                try:
                    out_path.unlink()
                except OSError:
                    pass

        # Offline native OS fallback
        if req_id == self._request_id:
            self._native_fallback(text, speed)

    def _play_file(self, file_path: str) -> None:
        self._player.stop()
        self._player.setSource(QUrl.fromLocalFile(file_path))
        self._player.play()

    def _native_fallback(self, text: str, speed: float) -> None:
        system = platform.system()
        try:
            self.playback_started.emit()
            if system == "Windows":
                rate_val = -2 if speed <= 0.85 else 0
                safe_text = text.replace("'", "''")
                ps_script = (
                    "Add-Type -AssemblyName System.Speech; "
                    "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                    f"$s.Rate = {rate_val}; "
                    f"$s.Speak('{safe_text}')"
                )
                subprocess.run(
                    ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_script],
                    check=False,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            elif system == "Darwin":
                wpm = "145" if speed <= 0.85 else "180"
                subprocess.run(["say", "-r", wpm, text], check=False)
        except Exception as exc:
            self.error_occurred.emit(str(exc))
        finally:
            self.playback_finished.emit()
