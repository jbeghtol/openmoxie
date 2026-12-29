from unittest import TestCase
from unittest.mock import Mock, patch
from hive.mqtt import ai_factory as factory
from hive.mqtt.zmq_stt_handler import STTHandler


class RefreshTest(TestCase):
    def test_worker_rotation(self):
        h = STTHandler(Mock())
        self.addCleanup(h._worker_queue.shutdown)
        a, b = Mock(), Mock()
        with patch.object(factory, '_OPENAPI_KEY', None), patch.object(factory, '_generation', object()), patch.object(
                factory, 'OpenAI', side_effect=[a, b]) as create:
            factory.set_openai_key('synthetic-A')
            self.assertIs(h.get_stt_client(), a)
            factory.set_openai_key('synthetic-A')
            self.assertIs(h.get_stt_client(), a)
            factory.set_openai_key('synthetic-B')
            self.assertIs(h.get_stt_client(), b)
            self.assertIs(h.get_stt_client(), b)
            self.assertEqual(create.call_count, 2)
            a.close.assert_called_once_with()
            b.close.assert_not_called()
