"""
ORBITX - LLM Client
Handles communication with an OpenAI-compatible chat completion API.
"""

import json
import os
import re
from typing import Any, Dict, List
import requests

_UNSET = object()


def _load_dotenv_if_present() -> None:
    """Load simple KEY=VALUE pairs from .env without overriding existing env vars."""
    env_path = os.path.join(os.getcwd(), ".env")
    if not os.path.isfile(env_path):
        return
    try:
        with open(env_path, "r", encoding="utf-8") as f:
            for raw_line in f:
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                if key and key not in os.environ:
                    os.environ[key] = value
    except OSError:
        pass


def _strip_code_fences(text: str) -> str:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if len(lines) >= 2:
            lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            cleaned = "\n".join(lines).strip()
    return cleaned


def _extract_json_object(text: str) -> Dict[str, Any]:
    cleaned = _strip_code_fences(text)
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
        raise ValueError("The AI JSON response must be an object.")
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
    if match:
        parsed = json.loads(match.group(0))
        if isinstance(parsed, dict):
            return parsed

    raise ValueError("The AI response is not valid JSON.")


_load_dotenv_if_present()


class LLMClient:

    def __init__(
        self,
        api_key=_UNSET,
        base_url=_UNSET,
        model=_UNSET,
        timeout: int = 60,
    ):
        self.api_key = (
            os.getenv("LLM_API_KEY") if api_key is _UNSET else api_key
        )
        self.base_url = (
            os.getenv("LLM_BASE_URL") if base_url is _UNSET else base_url
        )
        self.model = (
            os.getenv("LLM_MODEL") if model is _UNSET else model
        )
        self.timeout = timeout

    def is_configured(self) -> bool:
        """Check whether the required API settings exist."""
        return bool(
            isinstance(self.api_key, str) and self.api_key.strip()
            and isinstance(self.base_url, str) and self.base_url.strip()
            and isinstance(self.model, str) and self.model.strip()
        )

    def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.3,
    ) -> str:
        """Send messages to the AI model and return its response."""
        if not isinstance(messages, list) or not messages:
            raise ValueError("Messages must be a non-empty list.")

        if not self.is_configured():
            raise RuntimeError(
                "LLM is not configured. Set LLM_API_KEY, "
                "LLM_BASE_URL, and LLM_MODEL."
            )

        if not isinstance(temperature, (int, float)) or isinstance(temperature, bool):
            raise TypeError("Temperature must be a number.")

        if not 0 <= temperature <= 2:
            raise ValueError("Temperature must be between 0 and 2.")

        for message in messages:
            if not isinstance(message, dict):
                raise TypeError("Each message must be a dictionary.")
            if not isinstance(message.get("role"), str) or not message["role"].strip():
                raise ValueError("Each message must have a valid role.")
            if not isinstance(message.get("content"), str):
                raise ValueError("Each message must have string content.")

        endpoint = self.base_url.strip().rstrip("/") + "/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key.strip()}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model.strip(),
            "messages": messages,
            "temperature": temperature,
        }

        try:
            response = requests.post(
                endpoint,
                headers=headers,
                json=payload,
                timeout=self.timeout,
            )
            response.raise_for_status()
            data = response.json()
            content = data["choices"][0]["message"]["content"]

            if not isinstance(content, str):
                raise ValueError("The model returned an invalid response.")

            return content.strip()

        except requests.exceptions.Timeout as error:
            raise RuntimeError("The AI request timed out.") from error

        except requests.exceptions.ConnectionError as error:
            raise RuntimeError("Could not connect to the AI service.") from error

        except requests.exceptions.HTTPError as error:
            raise RuntimeError(f"AI service returned HTTP error: {error}") from error

        except (KeyError, IndexError, TypeError, ValueError) as error:
            raise RuntimeError("The AI service returned an invalid response.") from error

    def chat_json(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.2,
    ) -> Dict[str, Any]:
        """Request a JSON response and parse it."""
        json_messages = list(messages)
        json_messages.append({
            "role": "system",
            "content": (
                "Return only valid JSON. "
                "Do not include Markdown code fences."
            ),
        })

        response_text = self.chat(json_messages, temperature=temperature)

        try:
            return _extract_json_object(response_text)
        except json.JSONDecodeError as error:
            raise ValueError("The AI response is not valid JSON.") from error