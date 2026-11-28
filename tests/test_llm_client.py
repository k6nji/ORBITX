"""Unit tests for the ORBITX LLMClient."""

import unittest
from unittest.mock import Mock, patch

import requests

from backend.llm_client import LLMClient


class TestLLMClient(unittest.TestCase):

    def setUp(self):
        self.client = LLMClient(
            api_key="test-api-key",
            base_url="https://api.example.com/v1",
            model="test-model",
            timeout=10,
        )

        self.messages = [
            {
                "role": "user",
                "content": "Hello ORBTIX",
            }
        ]

    def test_client_is_configured(self):
        self.assertTrue(self.client.is_configured())

    def test_client_is_not_configured(self):
        client = LLMClient(
            api_key=None,
            base_url=None,
            model=None,
        )

        self.assertFalse(client.is_configured())

    def test_chat_without_configuration_raises_error(self):
        client = LLMClient(
            api_key=None,
            base_url=None,
            model=None,
        )

        with self.assertRaises(RuntimeError):
            client.chat(self.messages)

    def test_empty_messages_raise_error(self):
        with self.assertRaises(ValueError):
            self.client.chat([])

    def test_invalid_messages_type_raises_error(self):
        with self.assertRaises(ValueError):
            self.client.chat("Hello")

    def test_invalid_temperature_type_raises_error(self):
        for bad_temp in ["high", True]:
            with self.subTest(temperature=bad_temp):
                with self.assertRaises(TypeError):
                    self.client.chat(
                        self.messages,
                        temperature=bad_temp,
                    )

    def test_invalid_temperature_range_raises_error(self):
        with self.assertRaises(ValueError):
            self.client.chat(
                self.messages,
                temperature=3,
            )

    def test_invalid_message_structure_raises_error(self):
        with self.assertRaises(TypeError):
            self.client.chat(["invalid message"])

    def test_missing_message_role_raises_error(self):
        with self.assertRaises(ValueError):
            self.client.chat([
                {"content": "Hello"},
            ])

    def test_invalid_message_content_raises_error(self):
        with self.assertRaises(ValueError):
            self.client.chat([
                {"role": "user", "content": 123},
            ])

    @patch("backend.llm_client.requests.post")
    def test_chat_success(self, mock_post):
        mock_response = Mock()
        mock_response.json.return_value = {
            "choices": [
                {
                    "message": {
                        "content": " ORBTIX response ",
                    }
                }
            ]
        }
        mock_response.raise_for_status.return_value = None
        mock_post.return_value = mock_response

        result = self.client.chat(self.messages)

        self.assertEqual(result, "ORBTIX response")
        mock_post.assert_called_once()

    @patch("backend.llm_client.requests.post")
    def test_chat_timeout_error(self, mock_post):
        mock_post.side_effect = requests.exceptions.Timeout()

        with self.assertRaisesRegex(
            RuntimeError,
            "timed out",
        ):
            self.client.chat(self.messages)

    @patch("backend.llm_client.requests.post")
    def test_chat_connection_error(self, mock_post):
        mock_post.side_effect = requests.exceptions.ConnectionError()

        with self.assertRaisesRegex(
            RuntimeError,
            "Could not connect",
        ):
            self.client.chat(self.messages)

    @patch("backend.llm_client.requests.post")
    def test_chat_http_error(self, mock_post):
        mock_response = Mock()
        mock_response.raise_for_status.side_effect = (
            requests.exceptions.HTTPError("401 Unauthorized")
        )
        mock_post.return_value = mock_response

        with self.assertRaisesRegex(
            RuntimeError,
            "HTTP error",
        ):
            self.client.chat(self.messages)

    @patch("backend.llm_client.requests.post")
    def test_chat_invalid_response(self, mock_post):
        mock_response = Mock()
        mock_response.json.return_value = {}
        mock_response.raise_for_status.return_value = None
        mock_post.return_value = mock_response

        with self.assertRaisesRegex(
            RuntimeError,
            "invalid response",
        ):
            self.client.chat(self.messages)

    @patch("backend.llm_client.requests.post")
    def test_chat_json_success(self, mock_post):
        mock_response = Mock()
        mock_response.json.return_value = {
            "choices": [
                {
                    "message": {
                        "content": '{"status": "success"}',
                    }
                }
            ]
        }
        mock_response.raise_for_status.return_value = None
        mock_post.return_value = mock_response

        result = self.client.chat_json(self.messages)

        self.assertEqual(
            result,
            {"status": "success"},
        )

    @patch("backend.llm_client.requests.post")
    def test_chat_json_strips_markdown_fences(self, mock_post):
        mock_response = Mock()
        mock_response.json.return_value = {
            "choices": [
                {
                    "message": {
                        "content": '```json\n{"status": "fenced_ok"}\n```',
                    }
                }
            ]
        }
        mock_response.raise_for_status.return_value = None
        mock_post.return_value = mock_response

        result = self.client.chat_json(self.messages)

        self.assertEqual(
            result,
            {"status": "fenced_ok"},
        )

    @patch("backend.llm_client.requests.post")
    def test_chat_json_invalid_json(self, mock_post):
        mock_response = Mock()
        mock_response.json.return_value = {
            "choices": [
                {
                    "message": {
                        "content": "Not JSON",
                    }
                }
            ]
        }
        mock_response.raise_for_status.return_value = None
        mock_post.return_value = mock_response

        with self.assertRaisesRegex(
            ValueError,
            "not valid JSON",
        ):
            self.client.chat_json(self.messages)

    @patch("backend.llm_client.requests.post")
    def test_chat_json_requires_dictionary(self, mock_post):
        mock_response = Mock()
        mock_response.json.return_value = {
            "choices": [
                {
                    "message": {
                        "content": "[1, 2, 3]",
                    }
                }
            ]
        }
        mock_response.raise_for_status.return_value = None
        mock_post.return_value = mock_response

        with self.assertRaisesRegex(
            ValueError,
            "must be an object",
        ):
            self.client.chat_json(self.messages)


if __name__ == "__main__":
    unittest.main()