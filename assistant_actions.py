"""Allowlisted local actions for A.R.G.U.S.; no arbitrary shell execution."""
import json
import os
import sys

TOOLS = [
    {"type":"function","function":{"name":"get_system_status","description":"Read local CPU, RAM, disk, and temperature status.","parameters":{"type":"object","properties":{},"required":[]}}},
    {"type":"function","function":{"name":"open_spotify","description":"Open Spotify only. Interpret requests for 'música', 'sport', or 'abrir música' as opening Spotify.","parameters":{"type":"object","properties":{},"required":[]}}},
    {"type":"function","function":{"name":"control_spotify","description":"Control Spotify playback. Actions: play_pause, next, previous.","parameters":{"type":"object","properties":{"action":{"type":"string","enum":["play_pause","next","previous"]}},"required":["action"]}}},
    {"type":"function","function":{"name":"play_spotify_track","description":"Search Spotify for the requested song title and optional artist, then play the best match.","parameters":{"type":"object","properties":{"query":{"type":"string","description":"Song title and optional artist"}},"required":["query"]}}},
    {"type":"function","function":{"name":"control_webcam","description":"Start or stop the local webcam after the user approves.","parameters":{"type":"object","properties":{"action":{"type":"string","enum":["start","stop"]}},"required":["action"]}}}
]

CONFIRMATION_REQUIRED = {"control_webcam"}
ACTION_LABELS = {
    "open_spotify":"abrir o Spotify",
    "control_spotify":"avançar ou controlar a reprodução de música",
    "play_spotify_track":"buscar e tocar uma música no Spotify",
    "control_webcam":"controlar a webcam"
}


def approval_text(name, arguments):
    if name == "play_spotify_track":
        return f"Buscar e tocar “{arguments.get('query', 'música informada')}” no Spotify."
    if name == "control_spotify":
        action = {"play_pause":"play/pause","next":"próxima faixa","previous":"faixa anterior"}.get(arguments.get("action"), "controle de mídia")
        return f"Enviar {action} ao Spotify."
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

    if name in {"control_spotify", "play_spotify_track"}:
        from spotify_client import SpotifyClient, SpotifyError
        spotify = SpotifyClient()
        try:
            if name == "control_spotify":
                return spotify.control_playback(arguments.get("action"))
            return {"ok":True,"message":spotify.play_track(arguments.get("query", ""))}
        except SpotifyError as exc:
            return {"ok":False,"message":str(exc)}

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
