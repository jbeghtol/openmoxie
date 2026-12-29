"""Offline tests for an opt-in chat-only OpenAI-compatible endpoint."""
import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

class ChatEndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import django
        from django.conf import settings
        if not settings.configured:
            settings.configure(INSTALLED_APPS=["hive"],TEMPLATES=[{"BACKEND":"django.template.backends.django.DjangoTemplates"}],SECRET_KEY="synthetic-only")
        django.setup()
        from hive.mqtt import conversations, ai_factory
        cls.conversations = conversations
        cls.factory = ai_factory

    def setUp(self):
        env = patch.dict(os.environ, {}, clear=True)
        env.start(); self.addCleanup(env.stop)
        key = patch.object(self.factory, "_OPENAPI_KEY", "synthetic-openai")
        key.start(); self.addCleanup(key.stop)
        client = patch.object(self.factory, "OpenAI")
        self.constructor = client.start(); self.addCleanup(client.stop)
        self.constructor.return_value.chat.completions.create.return_value = SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="synthetic reply"))])
        self.session = self.conversations.SingleContextChatSession(model="synthetic-local-model",max_tokens=70,temperature=0.5)

    def test_default_chat_preserves_openai_configuration(self):
        self.session.next_response("synthetic input",[])
        self.constructor.assert_called_once_with(api_key="synthetic-openai")

    def test_opt_in_chat_never_reuses_openai_credential(self):
        os.environ["OPENMOXIE_CHAT_BASE_URL"]="http://localhost:1234/v1"
        os.environ["OPENAI_ORG_ID"]="synthetic-org"
        os.environ["OPENAI_PROJECT_ID"]="synthetic-project"
        self.session.next_response("synthetic input",[])
        self.constructor.assert_called_once_with(base_url="http://localhost:1234/v1",api_key="local-no-auth",organization="",project="")

    def test_summary_uses_same_chat_endpoint(self):
        os.environ["OPENMOXIE_CHAT_BASE_URL"]="https://example.invalid/v1"
        os.environ["OPENMOXIE_CHAT_API_KEY"]="synthetic-local-key"
        self.session.summarize(append_transcript=False)
        self.constructor.assert_called_once_with(base_url="https://example.invalid/v1",api_key="synthetic-local-key",organization="",project="")

    def test_stt_factory_remains_unchanged(self):
        os.environ["OPENMOXIE_CHAT_BASE_URL"]="http://localhost:1234/v1"
        self.factory.create_openai()
        self.constructor.assert_called_once_with(api_key="synthetic-openai")

    def test_invalid_endpoint_fails_closed(self):
        os.environ["OPENMOXIE_CHAT_BASE_URL"]="file:///synthetic/path"
        self.session.next_response("synthetic input",[])
        self.constructor.assert_not_called()

    def test_real_key_requires_https(self):
        os.environ["OPENMOXIE_CHAT_BASE_URL"]="http://localhost:1234/v1"
        os.environ["OPENMOXIE_CHAT_API_KEY"]="synthetic-provider-key"
        self.session.next_response("synthetic input",[])
        self.constructor.assert_not_called()

    def test_public_http_and_embedded_credentials_are_rejected(self):
        for url in ("http://example.invalid/v1", "https://user:secret@example.invalid/v1"):
            with self.subTest(url=url):
                self.constructor.reset_mock()
                os.environ["OPENMOXIE_CHAT_BASE_URL"]=url
                self.session.next_response("synthetic input",[])
                self.constructor.assert_not_called()

if __name__=="__main__":
    unittest.main()
