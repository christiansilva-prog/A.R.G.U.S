"""Spotify Web API client using local PKCE authorization (no Client Secret)."""
import base64
import hashlib
import json
import os
import secrets
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

import requests


AUTH_FILE = Path(__file__).resolve().parent / "database" / "spotify_auth.json"
AUTH_URL = "https://accounts.spotify.com/authorize"
TOKEN_URL = "https://accounts.spotify.com/api/token"
API_URL = "https://api.spotify.com/v1"
REDIRECT_URI = "http://127.0.0.1:8765/callback"
SCOPES = "user-read-playback-state user-modify-playback-state"


class SpotifyError(RuntimeError):
    pass


class SpotifyClient:
    def __init__(self):
        self._lock = threading.RLock()

    def _load(self):
        try:
            return json.loads(AUTH_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _save(self, data):
        AUTH_FILE.parent.mkdir(parents=True, exist_ok=True)
        temporary = AUTH_FILE.with_suffix(".tmp")
        temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(AUTH_FILE)

    @property
    def client_id(self):
        return self._load().get("client_id", "").strip()

    @property
    def is_connected(self):
        data = self._load()
        return bool(data.get("refresh_token") or data.get("access_token"))

    def set_client_id(self, client_id):
        client_id = client_id.strip()
        if not client_id:
            raise SpotifyError("Cole o Client ID do seu app Spotify.")
        data = self._load()
        if data.get("client_id") != client_id:
            data = {"client_id": client_id}
        else:
            data["client_id"] = client_id
        self._save(data)

    def authorize(self):
        client_id = self.client_id
        if not client_id:
            raise SpotifyError("Configure o Client ID no botão Conectar Spotify.")

        verifier = secrets.token_urlsafe(64)
        challenge = base64.urlsafe_b64encode(
            hashlib.sha256(verifier.encode("ascii")).digest()
        ).rstrip(b"=").decode("ascii")
        state = secrets.token_urlsafe(24)
        callback = {}
        completed = threading.Event()

        class CallbackHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                params = parse_qs(urlparse(self.path).query)
                returned_state = params.get("state", [""])[0]
                if returned_state != state:
                    callback["error"] = "A validação de segurança do Spotify falhou."
                elif params.get("error"):
                    callback["error"] = "A autorização do Spotify foi cancelada."
                else:
                    callback["code"] = params.get("code", [""])[0]
                completed.set()
                body = (
                    "<html><meta charset='utf-8'><title>A.R.G.U.S.</title>"
                    "<body>Spotify conectado. Você pode voltar ao A.R.G.U.S.</body></html>"
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_args):
                return

        try:
            server = HTTPServer(("127.0.0.1", 8765), CallbackHandler)
        except OSError as exc:
            raise SpotifyError(
                "Não consegui abrir o retorno local do Spotify na porta 8765. "
                "Feche outra conexão do A.R.G.U.S. e tente novamente."
            ) from exc

        server.timeout = 1
        params = {
            "client_id": client_id,
            "response_type": "code",
            "redirect_uri": REDIRECT_URI,
            "scope": SCOPES,
            "state": state,
            "code_challenge_method": "S256",
            "code_challenge": challenge,
        }
        webbrowser.open(f"{AUTH_URL}?{urlencode(params)}")
        deadline = time.monotonic() + 180
        try:
            while not completed.is_set() and time.monotonic() < deadline:
                server.handle_request()
        finally:
            server.server_close()

        if not completed.is_set():
            raise SpotifyError("A autorização expirou. Tente conectar novamente.")
        if callback.get("error"):
            raise SpotifyError(callback["error"])
        code = callback.get("code")
        if not code:
            raise SpotifyError("O Spotify não retornou o código de autorização.")

        response = requests.post(
            TOKEN_URL,
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": REDIRECT_URI,
                "client_id": client_id,
                "code_verifier": verifier,
            },
            timeout=20,
        )
        if not response.ok:
            raise SpotifyError(self._error_message(response))
        token = response.json()
        self._save({
            "client_id": client_id,
            "access_token": token["access_token"],
            "refresh_token": token.get("refresh_token"),
            "expires_at": time.time() + int(token.get("expires_in", 3600)),
            "scope": token.get("scope", ""),
        })
        return "Spotify conectado."

    @staticmethod
    def _error_message(response):
        try:
            data = response.json()
            detail = data.get("error", {})
            if isinstance(detail, dict):
                detail = detail.get("message") or detail.get("error_description")
            if not detail:
                detail = data.get("error_description") or data.get("message")
        except ValueError:
            detail = None
        return str(detail or f"Spotify respondeu HTTP {response.status_code}.")

    def _access_token(self, force_refresh=False):
        with self._lock:
            data = self._load()
            if not data.get("client_id"):
                raise SpotifyError("Conecte o Spotify pelo botão do painel do A.R.G.U.S.")
            if not force_refresh and data.get("access_token") and data.get("expires_at", 0) > time.time() + 60:
                return data["access_token"]
            refresh_token = data.get("refresh_token")
            if not refresh_token:
                raise SpotifyError("Conecte sua conta Spotify pelo botão do painel do A.R.G.U.S.")

            response = requests.post(
                TOKEN_URL,
                data={
                    "grant_type": "refresh_token",
                    "refresh_token": refresh_token,
                    "client_id": data["client_id"],
                },
                timeout=20,
            )
            if not response.ok:
                raise SpotifyError(self._error_message(response))
            refreshed = response.json()
            data["access_token"] = refreshed["access_token"]
            data["refresh_token"] = refreshed.get("refresh_token", refresh_token)
            data["expires_at"] = time.time() + int(refreshed.get("expires_in", 3600))
            self._save(data)
            return data["access_token"]

    def _api(self, method, path, *, params=None, body=None, retry=True):
        token = self._access_token()
        response = requests.request(
            method,
            API_URL + path,
            headers={"Authorization": f"Bearer {token}"},
            params=params,
            json=body,
            timeout=20,
        )
        if response.status_code == 401 and retry:
            self._access_token(force_refresh=True)
            return self._api(method, path, params=params, body=body, retry=False)
        if not response.ok:
            detail = self._error_message(response)
            if response.status_code == 403:
                detail += " O controle de reprodução exige Spotify Premium."
            raise SpotifyError(detail)
        return response

    def _playback_device(self):
        for attempt in range(12):
            response = self._api("GET", "/me/player/devices")
            devices = response.json().get("devices", [])
            active = next(
                (device for device in devices if device.get("is_active") and not device.get("is_restricted")),
                None,
            )
            usable = active or next(
                (device for device in devices if not device.get("is_restricted")),
                None,
            )
            if usable:
                return usable["id"]
            if attempt == 0 and os.name == "nt":
                os.startfile("spotify:")
            time.sleep(1)
        raise SpotifyError("Abra o Spotify, entre na sua conta e tente novamente.")

    def play_track(self, query):
        query = query.strip()
        if not query:
            raise SpotifyError("Diga o nome da música e, se souber, o artista.")
        response = self._api(
            "GET",
            "/search",
            params={"q": query, "type": "track", "limit": 5, "market": "from_token"},
        )
        tracks = response.json().get("tracks", {}).get("items", [])
        track = next((item for item in tracks if item.get("is_playable") is not False), None)
        if track is None:
            raise SpotifyError(f"Não encontrei uma faixa tocável para “{query}”.")

        device_id = self._playback_device()
        self._api(
            "PUT",
            "/me/player/play",
            params={"device_id": device_id},
            body={"uris": [track["uri"]]},
        )
        artist = ", ".join(item["name"] for item in track.get("artists", []))
        description = f"{track['name']} — {artist}" if artist else track["name"]
        return f"Tocando {description} no Spotify."

    def control_playback(self, action):
        if action == "play_pause":
            state = self._api("GET", "/me/player")
            is_playing = state.json().get("is_playing", False) if state.content else False
            path = "/me/player/pause" if is_playing else "/me/player/play"
            self._api("PUT", path)
            return {"ok": True, "message": "Música pausada no Spotify." if is_playing else "Música retomada no Spotify."}
        paths = {"next": ("POST", "/me/player/next"), "previous": ("POST", "/me/player/previous")}
        if action not in paths:
            raise SpotifyError("Comando de reprodução desconhecido.")
        method, path = paths[action]
        self._api(method, path)
        return {"ok": True, "message": "Comando enviado ao Spotify."}
