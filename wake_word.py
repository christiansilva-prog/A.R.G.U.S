"""Offline Portuguese wake-word and short command recognition with Vosk."""
import json
import os
import threading
import time
from pathlib import Path


class WakeWordListener:
    def __init__(self, on_wake, on_command, on_status=None, wake_word="bala", model_path=None):
        self.on_wake = on_wake
        self.on_command = on_command
        self.on_status = on_status or (lambda _message: None)
        self.wake_word = wake_word.casefold()
        self.model_path = Path(model_path or os.getenv(
            "ARGUS_VOSK_MODEL",
            "models/vosk-model-small-pt-0.3"
        ))
        self._stop = threading.Event()
        self._thread = None

    @property
    def is_running(self):
        return self._thread is not None and self._thread.is_alive() and not self._stop.is_set()

    def start(self):
        if self.is_running:
            return True
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="argus-wake-word", daemon=True)
        self._thread.start()
        return True

    def stop(self):
        self._stop.set()

    def _run(self):
        try:
            import sounddevice as sd
            from vosk import KaldiRecognizer, Model, SetLogLevel
            if not self.model_path.is_dir():
                raise FileNotFoundError(
                    f"Modelo de voz não encontrado: {self.model_path}. "
                    "Veja as instruções no README."
                )
            SetLogLevel(-1)
            sample_rate = 16000
            block_size = 4000
            model = Model(str(self.model_path))
            self.on_status("Microfone ativo · diga “Bala”")
            with sd.RawInputStream(
                samplerate=sample_rate,
                blocksize=block_size,
                dtype="int16",
                channels=1
            ) as stream:
                recognizer = KaldiRecognizer(model, sample_rate)
                while not self._stop.is_set():
                    audio, _overflowed = stream.read(block_size)
                    audio = bytes(audio)
                    accepted = recognizer.AcceptWaveform(audio)
                    final = json.loads(recognizer.Result()).get("text", "") if accepted else ""
                    partial = json.loads(recognizer.PartialResult()).get("partial", "") if not accepted else ""
                    transcript = f"{partial} {final}".casefold()
                    if self.wake_word in transcript.split():
                        self.on_wake()
                        self.on_status("A.R.G.U.S. acordou · fale agora")
                        command = self._capture_command(stream, KaldiRecognizer, model, sample_rate, block_size)
                        if command:
                            self.on_command(command)
                        recognizer = KaldiRecognizer(model, sample_rate)
                        self.on_status("Microfone ativo · diga “Bala”")
        except Exception as exc:
            self.on_status(f"Microfone indisponível: {exc}")

    def _capture_command(self, stream, recognizer_type, model, sample_rate, block_size):
        recognizer = recognizer_type(model, sample_rate)
        deadline = time.monotonic() + 12
        while not self._stop.is_set() and time.monotonic() < deadline:
            audio, _overflowed = stream.read(block_size)
            audio = bytes(audio)
            if recognizer.AcceptWaveform(audio):
                text = json.loads(recognizer.Result()).get("text", "").strip()
                if text:
                    return text
        return json.loads(recognizer.FinalResult()).get("text", "").strip()
