import os
import tempfile
import unittest
import json
import urllib.error
from unittest.mock import patch

os.environ.setdefault("GITCONTEXT_DATA_DIR", tempfile.mkdtemp())
os.environ.setdefault("APP_SECRET", "test-secret-for-unit-tests")

from app.services import auth  # noqa: E402


class TestAuth(unittest.TestCase):
    def test_password_roundtrip(self):
        stored = auth.hash_password("correct horse battery")
        self.assertTrue(auth.verify_password("correct horse battery", stored))
        self.assertFalse(auth.verify_password("wrong password", stored))
        self.assertNotIn("correct horse", stored)

    def test_api_key_encryption_roundtrip(self):
        encrypted = auth.encrypt_api_key("sk-example-key-123")
        self.assertNotIn("sk-example-key-123", encrypted)
        self.assertEqual(auth.decrypt_api_key(encrypted), "sk-example-key-123")

    def test_session_token_hashing(self):
        token = auth.new_session_token()
        self.assertNotEqual(auth.hash_token(token), token)
        self.assertEqual(auth.hash_token(token), auth.hash_token(token))


if __name__ == "__main__":
    unittest.main()


class TestProviders(unittest.TestCase):
    def test_known_providers_have_config(self):
        from app.services import providers

        for name in ("Groq", "Google AI Studio", "OpenRouter", "OpenAI"):
            config = providers.provider_config(name)
            self.assertIsNotNone(config, name)
            self.assertTrue(config["base_url"].startswith("https://"))
            self.assertTrue(config["model"])

    def test_unknown_provider(self):
        from app.services import providers

        self.assertIsNone(providers.provider_config("Nope"))
        ok, _ = providers.test_api_key("Nope", "sk-x")
        self.assertFalse(ok)

    @patch("urllib.request.urlopen", side_effect=TimeoutError())
    def test_provider_timeout_is_explained(self, _urlopen):
        from app.services import providers

        ok, message = providers.test_api_key("OpenAI", "sk-test")
        self.assertFalse(ok)
        self.assertIn("timed out", message)

    @patch("urllib.request.urlopen")
    def test_provider_auth_error_includes_provider_reason(self, urlopen):
        from app.services import providers

        response = urllib.error.HTTPError(
            "https://api.groq.com/openai/v1/models", 401, "Unauthorized", {},
            None
        )
        response.read = lambda: json.dumps({
            "error": {"message": "invalid_api_key"}
        }).encode()
        urlopen.side_effect = response
        ok, message = providers.test_api_key("Groq", "  'gsk-test'  ")
        self.assertFalse(ok)
        self.assertIn("invalid_api_key", message)
