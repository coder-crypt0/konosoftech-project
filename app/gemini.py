"""Schema-constrained generation through the Gemini Developer API."""
import json
import os
import re
from time import sleep

import requests

from .model_error import ModelError

DEFAULT_MODEL = "gemini-3.5-flash-lite"
RETRYABLE_STATUS = {500, 502, 503, 504}


class Gemini:
    name = "Gemini"

    def __init__(self, session: requests.Session, api_key: str):
        self.session = session
        self.api_key = api_key.strip()
        if not self.api_key:
            raise ModelError("Enter a Gemini API key.", 400)
        model_id = os.getenv("GEMINI_MODEL", "").strip()
        self.model = (model_id or DEFAULT_MODEL).removeprefix("models/")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", self.model):
            raise ModelError("Set GEMINI_MODEL to a valid Gemini model ID.", 503)

    def chat(self, instructions, data, output, max_tokens):
        body = {
            "systemInstruction": {"parts": [{"text": instructions}]},
            "contents": [{"role": "user", "parts": [{"text": json.dumps(data, ensure_ascii=False)}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "responseJsonSchema": output.model_json_schema(),
                "maxOutputTokens": max_tokens + 2048,
            },
        }
        try:
            for attempt in range(2):
                response = self.session.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent",
                    headers={"x-goog-api-key": self.api_key},
                    json=body,
                    timeout=(5, 120),
                    allow_redirects=False,
                )
                if response.status_code not in RETRYABLE_STATUS or attempt == 1:
                    break
                sleep(1)
        except requests.Timeout as error:
            raise ModelError("Gemini timed out. Try a shorter transcript.", 504) from error
        except requests.RequestException as error:
            raise ModelError("Could not reach the Gemini API.") from error

        if response.status_code in {401, 403}:
            raise ModelError("Gemini denied access. Check your API key and project permissions.", 503)
        if response.status_code == 404:
            raise ModelError(f"Gemini model {self.model} is unavailable for this project. Check GEMINI_MODEL.", 503)
        if response.status_code == 429:
            raise ModelError("The Gemini project reached a rate limit or quota.", 429)
        if response.status_code == 400:
            raise ModelError("Gemini rejected the request. Check the API key and the configured model.")
        if response.status_code in RETRYABLE_STATUS:
            raise ModelError(f"Gemini is temporarily unavailable (HTTP {response.status_code}). Try again shortly.", 503)
        if response.status_code != 200:
            raise ModelError(f"Gemini returned an unexpected HTTP {response.status_code} response.")

        try:
            payload = response.json()
            candidates = payload.get("candidates")
            if not candidates and payload.get("promptFeedback", {}).get("blockReason"):
                raise ModelError("Gemini declined to process part of this transcript.")
            if not candidates:
                raise ModelError("Gemini returned no structured response.")
            candidate = candidates[0]
            finish_reason = candidate.get("finishReason")
            if finish_reason == "MAX_TOKENS":
                raise ModelError("Gemini reached its output limit for an excerpt.")
            if finish_reason != "STOP":
                raise ModelError("Gemini stopped before completing the structured response.")
            parts = candidate["content"]["parts"]
            content = "".join(part.get("text", "") for part in parts if not part.get("thought"))
            return output.model_validate_json(content, strict=True)
        except (ValueError, TypeError, KeyError, AttributeError) as error:
            raise ModelError("Gemini returned an invalid structured response.") from error
