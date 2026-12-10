"""Compact assistant window with explicit, per-action approval prompts."""
import threading

import customtkinter as ctk
from assistant_actions import approval_text
from wake_word import list_input_devices


class AssistantOverlay:
    def __init__(self, root, on_message, on_toggle_microphone, on_select_microphone, selected_microphone_id=None):
        self.root = root
        self.on_message = on_message
        self.on_toggle_microphone = on_toggle_microphone
        self.on_select_microphone = on_select_microphone
        self.window = ctk.CTkToplevel(root)
        self.window.title("A.R.G.U.S. · Bala")
        self.window.geometry("440x590")
        self.window.resizable(False, False)
        self.window.attributes("-topmost", True)
        self.window.protocol("WM_DELETE_WINDOW", self.hide)

        self.status = ctk.CTkLabel(self.window, text="Preparando assistente local…", anchor="w")
        self.status.pack(fill="x", padx=18, pady=(16, 6))

        controls = ctk.CTkFrame(self.window, fg_color="transparent")
        controls.pack(fill="x", padx=14)
        ctk.CTkLabel(controls, text="A.R.G.U.S.", font=("Arial", 18, "bold")).pack(side="left", padx=4)
        self.mic_button = ctk.CTkButton(controls, text="Pausar microfone", width=130, command=self._toggle_mic)
        self.mic_button.pack(side="right", padx=4)
        ctk.CTkButton(controls, text="—", width=36, command=self.hide).pack(side="right", padx=4)

        microphone_row = ctk.CTkFrame(self.window, fg_color="transparent")
        microphone_row.pack(fill="x", padx=16, pady=(8, 0))
        ctk.CTkLabel(microphone_row, text="Microfone", width=76, anchor="w").pack(side="left")
        self.microphone_selector = ctk.CTkComboBox(
            microphone_row, values=["Padrão do Windows"], state="normal"
        )
        self.microphone_selector.pack(side="left", fill="x", expand=True, padx=(0, 6))
        ctk.CTkButton(microphone_row, text="↻", width=34, command=self._refresh_microphones).pack(side="right")

        microphone_actions = ctk.CTkFrame(self.window, fg_color="transparent")
        microphone_actions.pack(fill="x", padx=16, pady=(4, 0))
        ctk.CTkButton(
            microphone_actions, text="Usar microfone selecionado", width=190,
            command=self._apply_microphone
        ).pack(side="right")
        self._microphone_options = {"Padrão do Windows": None}
        self._device_signature = None
        self._selected_microphone_id = selected_microphone_id
        self._refresh_microphones()
        self.window.after(2000, self._poll_microphones)

        self.chat = ctk.CTkTextbox(self.window, wrap="word", state="disabled")
        self.chat.pack(fill="both", expand=True, padx=16, pady=12)
        self.add_message("A.R.G.U.S.: Assistente local pronto. Diga “Bala” ou escreva aqui.")

        entry_row = ctk.CTkFrame(self.window, fg_color="transparent")
        entry_row.pack(fill="x", padx=16, pady=(0, 16))
        self.input = ctk.CTkEntry(entry_row, placeholder_text="Fale com o A.R.G.U.S…")
        self.input.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.input.bind("<Return>", self._send)
        self.send_button = ctk.CTkButton(entry_row, text="Enviar", width=72, command=self._send)
        self.send_button.pack(side="right")

    def _refresh_microphones(self):
        self._update_microphones(preserve_text=True)

    def _poll_microphones(self):
        if not self.window.winfo_exists():
            return
        self._update_microphones(preserve_text=True)
        self.window.after(2000, self._poll_microphones)

    def _update_microphones(self, preserve_text=False):
        try:
            devices = list_input_devices()
        except Exception as exc:
            self.set_status(f"Não consegui listar microfones: {exc}")
            devices = []

        signature = tuple(
            (device["id"], device["name"], device["host_api"])
            for device in devices
        )
        if signature == self._device_signature:
            return

        previous_options = self._microphone_options
        previous_text = self.microphone_selector.get().strip() if preserve_text else ""
        self._device_signature = signature
        self._microphone_options = {"Padrão do Windows": None}
        for device in devices:
            self._microphone_options[device["label"]] = device["id"]

        labels = list(self._microphone_options)
        self.microphone_selector.configure(values=labels)
        if previous_text and (
            previous_text not in previous_options
            or previous_text in self._microphone_options
        ):
            selected = previous_text
        else:
            selected = next(
                (label for label, device_id in self._microphone_options.items()
                 if device_id == self._selected_microphone_id),
                "Padrão do Windows",
            )
        self.microphone_selector.set(selected)

        if previous_options != {"Padrão do Windows": None} and signature != ():
            self.set_status(f"Lista de microfones atualizada · {len(devices)} entrada(s)")

    def _apply_microphone(self):
        selection = self.microphone_selector.get().strip()
        device_id = self._microphone_options.get(selection)
        if selection not in self._microphone_options:
            matches = [
                (label, value) for label, value in self._microphone_options.items()
                if selection and selection.casefold() in label.casefold()
            ]
            if len(matches) != 1:
                self.set_status("Escolha um microfone da lista ou atualize os dispositivos.")
                return
            selection, device_id = matches[0]

        if self.on_select_microphone(device_id):
            self._selected_microphone_id = device_id
            self.microphone_selector.set(selection)
            self.set_status(f"Microfone selecionado: {selection}")

    def show(self):
        self.window.deiconify()
        self.window.lift()
        self.window.attributes("-topmost", True)
        self.input.focus_set()

    def hide(self):
        self.window.withdraw()

    def set_status(self, text):
        if self.window.winfo_exists():
            self.status.configure(text=text)

    def set_busy(self, busy):
        self.send_button.configure(state="disabled" if busy else "normal")

    def add_message(self, text):
        self.chat.configure(state="normal")
        self.chat.insert("end", text + "\n\n")
        self.chat.see("end")
        self.chat.configure(state="disabled")

    def submit_voice(self, text):
        self.window.after(0, lambda: self._submit(text, source="voice"))

    def _toggle_mic(self):
        active = self.on_toggle_microphone()
        self.mic_button.configure(text="Pausar microfone" if active else "Ativar microfone")

    def _send(self, _event=None):
        text = self.input.get().strip()
        if text:
            self.input.delete(0, "end")
            self._submit(text, source="text")

    def _submit(self, text, source):
        self.add_message(f"Você ({source}): {text}")
        self.set_busy(True)
        self.set_status("Processando localmente…")
        self.on_message(text)

    def ask_permission(self, name, arguments):
        """Show the requested tool and wait for a one-time yes/no decision."""
        completed = threading.Event()
        result = {"allowed": False}

        def show_prompt():
            self.show()
            prompt = ctk.CTkToplevel(self.window)
            prompt.title("Aprovação necessária")
            prompt.geometry("390x230")
            prompt.resizable(False, False)
            prompt.transient(self.window)
            prompt.attributes("-topmost", True)
            prompt.grab_set()
            ctk.CTkLabel(prompt, text="O A.R.G.U.S. está pedindo permissão:", wraplength=340).pack(padx=22, pady=(22, 8))
            ctk.CTkLabel(prompt, text=approval_text(name, arguments), wraplength=340, justify="left").pack(padx=22, pady=8)

            def finish(allowed):
                result["allowed"] = allowed
                completed.set()
                prompt.destroy()

            buttons = ctk.CTkFrame(prompt, fg_color="transparent")
            buttons.pack(fill="x", padx=18, pady=16)
            ctk.CTkButton(buttons, text="Permitir uma vez", command=lambda: finish(True)).pack(side="left", expand=True, padx=5)
            ctk.CTkButton(buttons, text="Negar", fg_color="#8c3c3c", hover_color="#a54848", command=lambda: finish(False)).pack(side="right", expand=True, padx=5)
            prompt.protocol("WM_DELETE_WINDOW", lambda: finish(False))

        self.window.after(0, show_prompt)
        if not completed.wait(timeout=90):
            return False
        return result["allowed"]
