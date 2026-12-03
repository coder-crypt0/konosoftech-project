"""Schema-constrained extraction using the existing llama.cpp GGUF runtime."""
import ipaddress
import json
import os
from urllib.parse import urlsplit

import requests

from .model_error import ModelError

DEFAULT_URL = "http://127.0.0.1:8089"
DEFAULT_MODEL = "gork-27b"


def server_url() -> str:
    value = os.getenv("SPEECH_GRAPH_NATIVE_URL", DEFAULT_URL).strip().rstrip("/")
    try:
        parsed = urlsplit(value)
        host = parsed.hostname or ""
        local = host == "localhost" or ipaddress.ip_address(host).is_loopback
        valid_port = parsed.port is None or 1 <= parsed.port <= 65535
    except ValueError as error:
        raise ModelError("SPEECH_GRAPH_NATIVE_URL must be a valid loopback HTTP origin.", 503) from error
    if (parsed.scheme != "http" or not local or not valid_port or parsed.username
            or parsed.password or parsed.path or parsed.query or parsed.fragment):
        raise ModelError("Set SPEECH_GRAPH_NATIVE_URL to a loopback HTTP origin, for example http://127.0.0.1:8089.", 503)
    return value


def runtime_status() -> dict:
    """Readiness only: never loads a model or invokes generation."""
    try:
        url = server_url()
        with requests.Session() as session:
            session.trust_env = False
            response = session.get(f"{url}/health", timeout=(2, 3), allow_redirects=False)
        if response.status_code == 200 and response.json().get("status") == "ok":
            return {"ready": True, "message": "Native model ready", "model": os.getenv("SPEECH_GRAPH_NATIVE_MODEL", DEFAULT_MODEL)}
        if response.status_code == 503:
            return {"ready": False, "message": "Native model is loading. Wait for it to become ready."}
        return {"ready": False, "message": "The native runtime returned an unexpected health response."}
    except (requests.RequestException, ValueError, TypeError, AttributeError):
        return {"ready": False, "message": "Native model is not running. Start the app with run.ps1 -Engine native."}
    except ModelError as error:
        return {"ready": False, "message": str(error)}


class Native:
    name = "Native llama.cpp"

    def __init__(self, session: requests.Session):
        self.session = session
        self.session.trust_env = False
        self.url = server_url()
        self.model = os.getenv("SPEECH_GRAPH_NATIVE_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL

    def chat(self, instructions, data, output, max_tokens):
        try:
            response = self.session.post(
                f"{self.url}/v1/chat/completions",
                json={
                    "model": self.model,
                    "stream": False,
                    "temperature": 0,
                    "max_tokens": max_tokens,
                    "cache_prompt": True,
                    "chat_template_kwargs": {"enable_thinking": False},
                    "response_format": {"type": "json_schema", "json_schema": {
                        "name": output.__name__, "strict": True, "schema": output.model_json_schema(),
                    }},
                    "messages": [
                        {"role": "system", "content": instructions + "\nReturn compact JSON only. Keep labels and explanations concise."},
                        {"role": "user", "content": json.dumps(data, ensure_ascii=False)},
                    ],
                },
                timeout=(3, 1800),
                allow_redirects=False,
            )
        except requests.Timeout as error:
            raise ModelError("The native model timed out. Use a shorter excerpt; 27B generation is slow on shared-memory hardware.", 504) from error
        except requests.ConnectionError as error:
            raise ModelError("Native model unavailable. Start run.ps1 -Engine native and wait for model loading to finish.", 503) from error
        except requests.RequestException as error:
            raise ModelError("The request to the native model failed. Check the llama.cpp server log.") from error
        if response.status_code == 503:
            raise ModelError("The native model is still loading or has no available inference slot. Try again when ready.", 503)
        if response.status_code == 400:
            raise ModelError("The native runtime rejected the context or JSON schema. Start it with at least 4096 context tokens and use a shorter excerpt.", 502)
        if response.status_code == 404:
            raise ModelError(f"The native runtime could not find model alias {self.model}.", 503)
        if response.status_code != 200:
            raise ModelError(f"The native runtime returned HTTP {response.status_code}. Check its server log.")
        try:
            choice = response.json()["choices"][0]
            if choice.get("finish_reason") == "length":
                raise ModelError("The native model reached its output or context limit. Use a shorter excerpt.")
            if choice.get("finish_reason") != "stop":
                raise ModelError("The native model stopped before completing its structured response.")
            return output.model_validate_json(choice["message"]["content"], strict=True)
        except (ValueError, TypeError, KeyError, IndexError, AttributeError) as error:
            raise ModelError("The native model returned an invalid structured response.") from error
