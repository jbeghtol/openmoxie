from unittest import TestCase
from unittest.mock import Mock, patch
from hive.mqtt import zmq_stt_handler as stt


class LimitsTest(TestCase):
    def setUp(self):
        self.server = Mock()
        self.h = stt.STTHandler(self.server)
        self.addCleanup(self.h._worker_queue.shutdown)
        self.h.get_stt_client = Mock()
        self.jobs = []
        self.h._worker_queue.submit = lambda fn,*args: self.jobs.append(lambda: fn(*args))

    def send(self, key='demo', data=b'00', end=False):
        q = stt.zmqSTTRequest(uuid=key, audio_content=data)
        if end:
            q.vad = q.VADState.END_OF_SPEECH
        self.h.handle_zmq('fake','',q.SerializeToString())

    def error(self):
        self.server.send_zmq_to_bot.assert_called_once()
        r = self.server.send_zmq_to_bot.call_args.args[1]
        self.assertEqual((r.type,r.error_code),(r.FINAL,66))
        self.h.get_stt_client.assert_not_called()

    def test_idle_without_next_packet(self):
        with patch.object(stt.threading,'Timer') as timer, patch.object(stt.time,'monotonic',return_value=0) as now:
            self.send()
            timer.return_value.start.assert_called_once()
            now.return_value = 61
            timer.call_args.args[1]()
            self.assertFalse(self.h._sessions)
            self.error()

    def test_overflow_discards_tail(self):
        self.send(data=b'0'*960000)
        self.send()
        self.send(end=True)
        self.assertFalse(self.jobs)
        self.assertFalse(self.h._sessions)
        self.error()

    def test_queue_age(self):
        with patch.object(stt.time,'monotonic',return_value=0) as now:
            self.send(end=True)
            now.return_value = 5
            self.jobs.pop()()
            self.error()

    def test_capacity_recovers(self):
        with patch.object(stt.time,'monotonic',return_value=0) as now:
            for i in range(11):
                self.send(str(i),end=True)
            self.assertEqual(len(self.jobs),10)
            self.error()
            now.return_value = 5
            self.jobs.pop()()
            self.send('new',end=True)
            self.assertEqual(len(self.jobs),10)

    def test_active_cap(self):
        for i in range(17):
            self.send(str(i))
        self.assertEqual(len(self.h._sessions),16)
        self.error()

    def test_shutdown_returns_slot(self):
        with patch.object(self.h._worker_queue,'submit',side_effect=RuntimeError('closed')):
            self.send(end=True)
            self.error()
        for i in range(10):
            self.send(str(i),end=True)
        self.assertEqual(len(self.jobs),10)

    def test_truncated_frame_is_discarded(self):
        self.h.handle_zmq('fake', '', b'\x80')
        self.assertFalse(self.h._sessions)
        self.assertFalse(self.jobs)
        self.h.get_stt_client.assert_not_called()

    def test_empty_end_gets_error_without_provider_call(self):
        self.send(data=b'', end=True)
        self.error()
        self.assertFalse(self.jobs)
