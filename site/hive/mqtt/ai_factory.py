from openai import OpenAI
import logging

logger = logging.getLogger(__name__)

_OPENAPI_KEY=None
_generation = object()


def client_generation():
    return _generation


def set_openai_key(key):
    global _OPENAPI_KEY, _generation
    if key != _OPENAPI_KEY:
        _OPENAPI_KEY = key
        _generation = object()

def create_openai():
    global _OPENAPI_KEY
    return OpenAI(api_key=_OPENAPI_KEY)
