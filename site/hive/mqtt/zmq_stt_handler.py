from .moxie_zmq_handler import ZMQHandler
from .protos.embodied.perception.audio.zmqSTT_pb2 import zmqSTTRequest,zmqSTTResponse
from google.protobuf.message import DecodeError
import soundfile as sf
import numpy as np
import io
import time
import logging
import concurrent.futures
import threading
from .ai_factory import create_openai

# Experimental staging limits. PCM16 mono at 16 kHz.
MAX_AUDIO = 30 * 32000
MAX_ACTIVE = 16
MAX_PENDING = 10
MAX_WAIT = 3
IDLE = 30
LOG_WAV=False
OPENAI_MODEL='whisper-1'

logger = logging.getLogger(__name__)

def now_ms():
    return time.time_ns() // 1_000_000


'''
An STT Session is a stream of contiguous audio coming out of the Robot's voice activity detector (VAD). This
is a very simple implementation tuned to OpenAI Whisper.  Their API doesn't support streaming, so we simply
accumulate the audio frames, then transcribe them when complete.
'''
class STTSession:
    def __init__(self, parent, device_id, session_id):
        self._parent = parent
        self._device_id = device_id
        self._session_id = session_id
        self._stream_bytes = bytearray()
        self._start_ts = None

    def on_request(self, req):
        # future ref, this is technically wrong in the design, this ts is realtime on robot, not audio timestamp
        if not self._start_ts:
            self._start_ts = req.timestamp
        self._stream_bytes += req.audio_content
        return len(self._stream_bytes)
    
    def perform(self):
        logger.info(f'Processing session_id {self._session_id} with {len(self._stream_bytes)} bytes')
        buffer = io.BytesIO()
        sf.write(
            buffer,  # File-like object (None for bytes)
            np.frombuffer(self._stream_bytes, dtype=np.int16),
            16000,
            format='WAV',
            subtype='PCM_16'  # 16-bit PCM
            )
        wav_bytes = buffer.getvalue()
        # Create proto response, send regardless
        resp = zmqSTTResponse()
        resp.uuid = self._session_id
        resp.type = resp.ResponseType.FINAL
        resp.timestamp = now_ms()

        try:
            client = self._parent.get_stt_client()
            transcript = client.audio.transcriptions.create(
                file=('test.wav', wav_bytes),
                model=OPENAI_MODEL,
                response_format="verbose_json",
                timestamp_granularities=["segment"])
            resp.speech = transcript.text
            # Moxie needs phrase boundaries, not an alignment for every word.
            segments = transcript.segments or []
            min_start = min(d.start for d in segments) if segments else 0
            max_end = max(d.end for d in segments) if segments else 0
            resp.start_timestamp = self._start_ts + int(min_start*1000)
            resp.end_timestamp = self._start_ts + int(max_end*1000)
            logger.info(f'STT-FINAL: {transcript.text}')
        except Exception as e:
            logger.warning(f'Exception handling openAI request: {e}')
            resp.error_code = 66
            resp.error_message = str(e)

        # send response to device
        self._parent.zmq_reply(self._device_id, resp)

        if LOG_WAV:
            logfile = f'{self._session_id}.wav'
            with open(logfile, 'wb') as f:
                f.write(wav_bytes)
                logger.info(f'Wrote WAV data to {logfile}')

'''
This is the handler for all Speech data packets.  By default, the Robot uses stt:4, which begins sending
audio data during session to be transcribed.  If Robot is using stt:0, no STT packets will arrive here.
This is also very simple.  We create unique sessions for each device_id / session pair, pass them all the
data inline, and when a session hits end-of-speech, queue transcription to run in the background.
'''
class STTHandler(ZMQHandler):

    def __init__(self, server):
        super().__init__(server)
        self._sessions = {}
        self._guard = threading.Lock()
        self._timer = None
        self._slots = threading.BoundedSemaphore(MAX_PENDING)
        self._discard = {}
        self._client_state = threading.local()
        self._worker_queue = concurrent.futures.ThreadPoolExecutor(max_workers=5)

    def get_stt_client(self):
        # Reuse connections within each worker, without sharing clients across threads.
        client = getattr(self._client_state, "client", None)
        if client is None:
            client = create_openai()
            self._client_state.client = client
        return client

    def _error(self, key, reason):
        device, uuid = key
        self.zmq_reply(device, zmqSTTResponse(
            uuid=uuid, type=zmqSTTResponse.FINAL, timestamp=now_ms(),
            error_code=66, error_message=reason))

    def _arm(self):
        if self._timer is None and (self._sessions or self._discard):
            self._timer = threading.Timer(IDLE, self._expire)
            self._timer.daemon = True
            self._timer.start()

    def _drop(self, key, now):
        if len(self._discard) >= MAX_ACTIVE:
            self._discard.pop(next(iter(self._discard)))
        self._discard[key] = now

    def _expire(self):
        with self._guard:
            self._timer = None
            now = time.monotonic()
            self._discard = {k:t for k,t in self._discard.items() if now-t < IDLE}
            expired = [k for k,s in self._sessions.items() if now-s.last_seen >= IDLE]
            for key in expired:
                del self._sessions[key]
                self._drop(key, now)
            self._arm()
        for key in expired:
            self._error(key, "Audio session expired")

    def _run(self, key, session, queued):
        try:
            if time.monotonic() - queued >= MAX_WAIT:
                self._error(key, "Speech queue timeout")
            else:
                session.perform()
        finally:
            self._slots.release()

    def handle_zmq(self, device_id, protoname, protodata):
        req = zmqSTTRequest()
        try:
            req.ParseFromString(protodata)
        except DecodeError:
            # Corrupt packets have no trustworthy request identifier.
            logger.warning("Discarding malformed STT frame")
            return
        key = (device_id, req.uuid)
        end = req.vad == req.VADState.END_OF_SPEECH
        now = time.monotonic()
        reason = None
        with self._guard:
            if key in self._discard:
                if end:
                    del self._discard[key]
                return
            session = self._sessions.get(key)
            if session is None and len(self._sessions) >= MAX_ACTIVE:
                reason = "Too many speech sessions"
            else:
                session = session or STTSession(self, *key)
                if len(session._stream_bytes) + len(req.audio_content) > MAX_AUDIO:
                    reason = "Speech buffer full"
                else:
                    session.last_seen = now
                    size = session.on_request(req)
                    if end and not size:
                        reason = "No audio received"
            if reason or end:
                self._sessions.pop(key, None)
                if not end:
                    self._drop(key, now)
            else:
                self._sessions[key] = session
            self._arm()
        if reason:
            self._error(key, reason)
        elif end:
            if not self._slots.acquire(blocking=False):
                self._error(key, "Speech queue full")
                return
            try:
                self._worker_queue.submit(self._run, key, session, now)
            except RuntimeError:
                self._slots.release()
                self._error(key, "Speech worker unavailable")
