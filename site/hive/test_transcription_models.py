"""Offline regressions for opt-in GPT-Transcribe (no real requests)."""
import unittest
from unittest.mock import Mock, patch
from types import SimpleNamespace
from hive.mqtt import zmq_stt_handler as stt


class TranscriptionModels(unittest.TestCase):
    def session(self, transcript, model):
        parent = Mock()
        api = parent.get_stt_client.return_value.audio.transcriptions.create
        api.return_value = transcript
        session = stt.STTSession(parent, 'synthetic-robot', 'synthetic-session')
        session.on_request(stt.zmqSTTRequest(timestamp=1000, audio_content=bytes(16000)))
        with patch.object(stt, 'OPENAI_MODEL', model), patch.object(stt, 'LOG_WAV', False):
            session.perform()
        api.assert_called_once()
        parent.zmq_reply.assert_called_once()
        return api.call_args.kwargs, parent.zmq_reply.call_args.args[1]

    def check_language(self, text):
        options, response = self.session(SimpleNamespace(text=text), 'gpt-transcribe')
        self.assertEqual(options['response_format'], 'json')
        self.assertNotIn('timestamp_granularities', options)
        self.assertIn('Cantonese', options['prompt'])
        self.assertEqual(response.speech, text)
        self.assertEqual(response.start_timestamp, 1000)
        self.assertEqual(response.end_timestamp, 1500 if text else 1000)
        self.assertEqual(response.type, response.ResponseType.FINAL)

    def test_cantonese(self):
        self.check_language('你今日想食咩呀？')

    def test_mandarin(self):
        self.check_language('你今天想吃什麼？')

    def test_mixed(self):
        self.check_language('今日去 park 好嗎？')

    def test_empty(self):
        self.check_language('')

    def test_legacy_segment_boundary_unchanged(self):
        options, response = self.session(SimpleNamespace(text='Hello', segments=[
            SimpleNamespace(start=0.1, end=0.4)]), 'whisper-1')
        self.assertEqual(options['response_format'], 'verbose_json')
        self.assertEqual(options['timestamp_granularities'], ['segment'])
        self.assertNotIn('prompt', options)
        self.assertEqual(response.start_timestamp, 1100)
        self.assertEqual(response.end_timestamp, 1400)
