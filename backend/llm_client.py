
"""
ORBTIX - LLM Client
Handles communication with an OpenAI-compatible chat completion API.
"""

import os
import json
from typing import Any, Dict, List

import requests
from dotenv import load_dotenv


# Load environment variables from the .env file
load_dotenv()

# Distinguish between omitted arguments and explicitly passed None
_UNSET = object()


class LLMClient:

    def __init__(
        self,
        api_key=_UNSET,
        base_url=_UNSET,
        model=_UNSET,
        timeout: int = 60,
    ):

        self.api_key = (
            os.getenv("LLM_API_KEY")
            if api_key is _UNSET
            else api_key
        )

        self.base_url = (
            os.getenv("LLM_BASE_URL")
            if base_url is _UNSET
            else base_url
        )

        self.model = (
            os.getenv("LLM_MODEL")
            if model is _UNSET
            else model
        )

        self.timeout = timeout

    def is_configured(self) -> bool:
        """Check whether the required API settings exist."""

        return bool(
            self.api_key
            and self.base_url
            and self.model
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

        if not isinstance(temperature, (int, float)):
            raise TypeError("Temperature must be a number.")

        if not 0 <= temperature <= 2:
            raise ValueError("Temperature must be between 0 and 2.")

        for message in messages:
            if not isinstance(message, dict):
                raise TypeError("Each message must be a dictionary.")

            if not isinstance(message.get("role"), str):
                raise ValueError("Each message must have a valid role.")

            if not isinstance(message.get("content"), str):
                raise ValueError("Each message must have string content.")

        endpoint = (
            self.base_url.rstrip("/") + "/chat/completions"
        )

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        payload = {
            "model": self.model,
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
            raise RuntimeError(
                "Could not connect to the AI service."
            ) from error

        except requests.exceptions.HTTPError as error:
            raise RuntimeError(
                f"AI service returned HTTP error: {error}"
            ) from error

        except (KeyError, IndexError, ValueError) as error:
            raise RuntimeError(
                "The AI service returned an invalid response."
            ) from error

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

        response_text = self.chat(
            json_messages,
            temperature=temperature,
        )

        try:
            result = json.loads(response_text)

        except json.JSONDecodeError as error:
            raise ValueError(
                "The AI response is not valid JSON."
            ) from error

        if not isinstance(result, dict):
            raise ValueError(
                "The AI JSON response must be an object."
            )

        return result
