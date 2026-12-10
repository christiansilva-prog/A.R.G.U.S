"""Allowlisted local actions for A.R.G.U.S.; no arbitrary shell execution."""
import ctypes
import json
import os
import sys

TOOLS = [
    {"type":"function","function":{"name":"get_system_status","description":"Read local CPU, RAM, disk, and temperature status.","parameters":{"type":"object","properties":{},"required":[]}}},
    {"type":"function","function":{"name":"open_spotify","description":"Open Spotify only. Interpret requests for 'música', 'sport', or 'abrir música' as opening Spotify.","parameters":{"type":"object","properties":{},"required":[]}}},
    {"type":"function","function":{"name":"control_spotify","description":"After approval, control playback with Windows media keys. Interpret 'mudar música' as action next. The media key may reach whichever player Windows has active. Actions: play_pause, next, previous.","parameters":{"type":"object","properties":{"action":{"type":"string","enum":["play_pause","next","previous"]}},"required":["action"]}}},
    {"type":"function","function":{"name":"control_webcam","description":"Start or stop the local webcam after the user approves.","parameters":{"type":"object","properties":{"action":{"type":"string","enum":["start","stop"]}},"required":["action"]}}}
]

CONFIRMATION_REQUIRED = {"open_spotify","control_spotify","control_webcam"}
ACTION_LABELS = {
    "open_spotify":"abrir o Spotify",
    "control_spotify":"avançar ou controlar a reprodução de música",
    "control_webcam":"controlar a webcam"
}


def approval_text(name, arguments):
    if name == "control_spotify":
        action = {"play_pause":"play/pause","next":"próxima faixa","previous":"faixa anterior"}.get(arguments.get("action"), "controle de mídia")
        return f"Enviar {action} ao Spotify usando a tecla multimídia do Windows. O Windows pode encaminhar essa tecla ao reprodutor de mídia ativo."
    if name == "control_webcam":
        return "Iniciar a webcam e transmitir a imagem ao A.R.G.U.S." if arguments.get("action") == "start" else "Parar a webcam."
    return ACTION_LABELS.get(name, "executar esta ação")


def execute_tool(name, arguments):
    """Executa somente ferramentas declaradas neste módulo."""
    if name == "get_system_status":
        from monitor import monitor
        stats = monitor.get_all_stats()
        return {key: stats.get(key) for key in ("cpu","ram","disk","temperature","processes","gpu","gpu_available")}

    if name == "open_spotify":
        if os.name != "nt":
            return {"ok":False,"message":"A abertura do Spotify está configurada para Windows."}
        os.startfile("spotify:")
        return {"ok":True,"message":"Solicitação enviada ao Windows para abrir o Spotify."}

    if name == "control_spotify":
        if os.name != "nt":
            return {"ok":False,"message":"O controle de mídia está configurado para Windows."}
        virtual_keys = {"play_pause":0xB3,"next":0xB0,"previous":0xB1}
        action = arguments.get("action")
        if action not in virtual_keys:
            return {"ok":False,"message":"Ação de mídia desconhecida."}
        user32 = ctypes.windll.user32
        user32.keybd_event(virtual_keys[action], 0, 0, 0)
        user32.keybd_event(virtual_keys[action], 0, 2, 0)
        return {"ok":True,"message":"Comando de mídia enviado ao Windows."}

    if name == "control_webcam":
        from webcam import webcam
        action = arguments.get("action")
        if action == "start":
            return {"ok":bool(webcam.start_recording()),"message":"Webcam iniciada." if webcam.is_recording else "Não foi possível iniciar a webcam."}
        if action == "stop":
            webcam.stop_recording()
            return {"ok":True,"message":"Webcam parada."}
        return {"ok":False,"message":"Ação de webcam desconhecida."}

    return {"ok":False,"message":"Ferramenta não autorizada."}


def requires_confirmation(name):
    return name in CONFIRMATION_REQUIRED
