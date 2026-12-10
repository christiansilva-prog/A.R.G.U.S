"""System tray controls for the local A.R.G.U.S. assistant."""
import threading

from PIL import Image, ImageDraw


class AssistantTray:
    def __init__(self, show_assistant, show_dashboard, toggle_microphone, exit_app, disable_startup):
        self._show_assistant = show_assistant
        self._show_dashboard = show_dashboard
        self._toggle_microphone = toggle_microphone
        self._exit_app = exit_app
        self._disable_startup = disable_startup
        self._icon = None

    @staticmethod
    def _image():
        image = Image.new("RGB", (64, 64), (8, 17, 22))
        draw = ImageDraw.Draw(image)
        draw.ellipse((6, 6, 58, 58), outline=(96, 232, 208), width=3)
        draw.text((17, 18), "A", fill=(96, 232, 208))
        return image

    def start(self):
        try:
            import pystray
            menu = pystray.Menu(
                pystray.MenuItem("Abrir A.R.G.U.S.", lambda icon, item: self._show_assistant()),
                pystray.MenuItem("Abrir painel", lambda icon, item: self._show_dashboard()),
                pystray.MenuItem("Ativar / pausar microfone", lambda icon, item: self._toggle_microphone()),
                pystray.MenuItem("Desativar início com Windows", lambda icon, item: self._disable_startup()),
                pystray.MenuItem("Sair", lambda icon, item: self._exit_app())
            )
            self._icon = pystray.Icon("ARGUS", self._image(), "A.R.G.U.S. local", menu)
            threading.Thread(target=self._icon.run, name="argus-tray", daemon=True).start()
            return True
        except Exception as exc:
            print(f"Não foi possível iniciar o ícone da bandeja: {exc}")
            return False

    def stop(self):
        if self._icon:
            self._icon.stop()
