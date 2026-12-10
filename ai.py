"""Natural conversation with the local Ollama model and a strict tool allowlist."""
import json
import os
import threading
from datetime import datetime

import requests

from assistant_actions import TOOLS, execute_tool, requires_confirmation

OLLAMA_URL = os.getenv("ARGUS_OLLAMA_URL", "http://127.0.0.1:11434/api/chat")
OLLAMA_MODEL = os.getenv("ARGUS_OLLAMA_MODEL", "qwen3:1.7b")
SYSTEM_PROMPT = (
    "Você é A.R.G.U.S., um assistente local para Windows. Converse em português de forma natural, "
    "sem respostas decoradas. Use ferramentas apenas quando forem necessárias e solicitadas pelo usuário. "
    "Ações com acesso ao Spotify ou webcam exigem aprovação explícita do usuário; nunca diga que uma ação "
    "foi feita se ela foi negada ou falhou. Não invente acesso ao computador. Você só pode usar as ferramentas "
    "listadas; nunca tente contornar essa limitação."
)


class AI:
    def __init__(self, user_name="Usuário"):
        self.user_name = user_name
        self.system_status = "NORMAL"
        self.last_status_message = ""
        self.conversation_history = []
        self._messages = [{"role":"system","content":SYSTEM_PROMPT}]
        self._lock = threading.Lock()

    def set_system_status(self, status, message=""):
        self.system_status = status
        self.last_status_message = message

    def analyze_system(self, stats):
        cpu = stats.get("cpu", 0)
        ram = stats.get("ram", 0)
        disk = stats.get("disk", 0)
        temp = stats.get("temperature", 0)
        return (
            f"CPU {cpu:.1f}%, RAM {ram:.1f}%, disco {disk:.1f}%, "
            f"temperatura {temp:.1f}°C."
        )

    def _request(self, messages, tools=None):
        payload = {
            "model": OLLAMA_MODEL,
            "messages": messages,
            "stream": False,
        }
        if tools:
            payload["tools"] = tools
        response = requests.post(OLLAMA_URL, json=payload, timeout=(3, 120))
        response.raise_for_status()
        return response.json().get("message", {})

    def get_response(self, user_input, request_permission=None, tool_executor=None):
        """Return a local model reply; never executes tools without a permission callback."""
        with self._lock:
            self._messages.append({"role":"user","content":user_input})
            try:
                assistant_message = self._request(self._messages[-24:], TOOLS)
            except requests.RequestException as exc:
                self._messages.pop()
                return (
                    "Não consegui conectar ao modelo local. Abra o Ollama e instale o modelo "
                    f"{OLLAMA_MODEL}. Detalhe: {exc}"
                )
            except (ValueError, TypeError) as exc:
                self._messages.pop()
                return f"O modelo local retornou uma resposta inválida: {exc}"

            tool_calls = assistant_message.get("tool_calls") or []
            content = str(assistant_message.get("content") or "").strip()
            if not tool_calls:
                self._messages.append({"role":"assistant","content":content})
                self._trim_messages()
                self.add_to_history(user_input, content)
                return content or "O modelo local não retornou texto."

            self._messages.append(assistant_message)
            call = tool_calls[0]
            function = call.get("function", {})
            name = function.get("name")
            arguments = function.get("arguments") or {}
            if not isinstance(arguments, dict):
                arguments = {}

            try:
                if tool_executor is None or name not in {tool["function"]["name"] for tool in TOOLS}:
                    result = {"ok":False,"message":"Ferramenta não autorizada."}
                elif requires_confirmation(name):
                    allowed = bool(request_permission and request_permission(name, arguments))
                    result = tool_executor(name, arguments) if allowed else {"ok":False,"message":"O usuário negou a ação."}
                else:
                    result = tool_executor(name, arguments)
            except Exception as exc:
                result = {"ok":False,"message":str(exc)}

            self._messages.append({
                "role":"tool",
                "tool_name":name or "unknown",
                "content":json.dumps(result, ensure_ascii=False, default=str)
            })
            try:
                final_message = self._request(self._messages[-24:])
                reply = str(final_message.get("content") or "").strip()
            except requests.RequestException as exc:
                reply = f"A ação terminou, mas não consegui gerar a resposta final pelo modelo local: {exc}"
            self._messages.append({"role":"assistant","content":reply})
            self._trim_messages()
            self.add_to_history(user_input, reply)
            return reply or "O modelo local não retornou a resposta final."

    def _trim_messages(self):
        if len(self._messages) > 25:
            self._messages = [self._messages[0], *self._messages[-24:]]

    def get_greeting(self):
        return "A.R.G.U.S. está pronto para conversar."

    def get_status_message(self):
        return f"Status local: {self.system_status}. {self.last_status_message}".strip()

    def get_tip(self):
        return "Peça ao A.R.G.U.S. uma informação ou ação disponível."

    def add_to_history(self, user_msg, ai_msg):
        self.conversation_history.append({
            "timestamp":datetime.now(),
            "user":user_msg,
            "ai":ai_msg
        })


ai = AI()
