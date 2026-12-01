"""Schema-constrained chat against the local Ollama server."""
import json
import os

import requests

from .model_error import ModelError

DEFAULT_MODEL = "qwen3:4b-instruct"


class Ollama:
    name = "Ollama"

    def __init__(self, session: requests.Session):
        self.session = session
        self.session.trust_env = False
        self.model = os.getenv("SPEECH_GRAPH_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL

    def chat(self, instructions, data, output, max_tokens):
        try:
            response = self.session.post(
                "http://127.0.0.1:11434/api/chat",
                json={
                    "model": self.model,
                    "stream": False,
                    "think": False,
                    "format": output.model_json_schema(),
                    "options": {"temperature": 0, "num_ctx": 4096, "num_predict": max_tokens},
                    "messages": [
                        {"role": "system", "content": instructions},
                        {"role": "user", "content": json.dumps(data, ensure_ascii=False)},
                    ],
                },
                timeout=(3, 150),
                allow_redirects=False,
            )
        except requests.Timeout as error:
            raise ModelError("Ollama timed out. Try a shorter transcript or a smaller local model.", 504) from error
        except requests.ConnectionError as error:
            raise ModelError("Start Ollama on port 11434, or choose the spaCy baseline.", 503) from error
        except requests.RequestException as error:
            raise ModelError("The request to Ollama failed. Check the local Ollama server.") from error

        if response.status_code == 404:
            raise ModelError(f"Model unavailable. Run: ollama pull {self.model}", 503)
        if response.status_code != 200:
            raise ModelError("Ollama could not run the selected model. Check its server log and model settings.")
        try:
            payload = response.json()
            if payload.get("done_reason") == "length":
                raise ModelError("Ollama reached the output limit. Try a shorter transcript or another local model.")
            return output.model_validate_json(payload["message"]["content"], strict=True)
        except (ValueError, TypeError, KeyError, AttributeError) as error:
            raise ModelError("Ollama returned an invalid structured response. Try again or select another local model.") from error
