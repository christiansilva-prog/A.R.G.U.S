"""Offline Portuguese wake-word and short command recognition with Vosk."""
import json
import os
import threading
import time
from pathlib import Path


MICROPHONE_SETTINGS = Path(__file__).resolve().parent / "database" / "microphone.json"


def list_input_devices():
    import sounddevice as sd

    host_apis = sd.query_hostapis()
    devices = []
    for index, device in enumerate(sd.query_devices()):
        if int(device.get("max_input_channels", 0)) < 1:
            continue
        host_api = host_apis[int(device["hostapi"])]["name"]
        name = str(device["name"])
        label = f"{name} — {host_api}"
        if any(item["label"] == label for item in devices):
            label = f"{label} [{index}]"
        devices.append({
            "id": index,
            "name": name,
            "host_api": host_api,
            "label": label,
        })
    return devices


def load_selected_input_device():
    try:
        saved = json.loads(MICROPHONE_SETTINGS.read_text(encoding="utf-8"))
        if not saved.get("name"):
            return None
        for device in list_input_devices():
            if device["name"] == saved.get("name") and device["host_api"] == saved.get("host_api"):
                return device["id"]
    except Exception:
        pass
    return None


def save_selected_input_device(device_id):
    if device_id is None:
        selection = {"name": None, "host_api": None}
    else:
        device = next((item for item in list_input_devices() if item["id"] == int(device_id)), None)
        if device is None:
            raise ValueError("O dispositivo de microfone selecionado não está mais disponível.")
        selection = {"name": device["name"], "host_api": device["host_api"]}
    MICROPHONE_SETTINGS.parent.mkdir(parents=True, exist_ok=True)
    MICROPHONE_SETTINGS.write_text(json.dumps(selection, ensure_ascii=False, indent=2), encoding="utf-8")


class WakeWordListener:
    def __init__(self, on_wake, on_command, on_status=None, wake_word="bala", model_path=None):
        self.on_wake = on_wake
        self.on_command = on_command
        self.on_status = on_status or (lambda _message: None)
        self.wake_word = wake_word.casefold()
        self.device_id = load_selected_input_device()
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

    def set_device(self, device_id):
        if device_id is not None:
            device_id = int(device_id)
        if device_id == self.device_id:
            return True

        was_running = self.is_running
        if was_running:
            self.stop()
            previous_thread = self._thread
            if previous_thread and previous_thread is not threading.current_thread():
                previous_thread.join(timeout=3)
                if previous_thread.is_alive():
                    self.on_status("Aguarde o microfone encerrar antes de trocar.")
                    return False

        try:
            save_selected_input_device(device_id)
        except Exception as exc:
            self.on_status(f"Não consegui salvar o microfone: {exc}")
            return False

        self.device_id = device_id
        if was_running:
            self.start()
        return True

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
                channels=1,
                device=self.device_id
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
