from openai import OpenAI
import logging
import os
import ipaddress
from urllib.parse import urlsplit

logger = logging.getLogger(__name__)

_OPENAPI_KEY=None

def set_openai_key(key):
    global _OPENAPI_KEY
    _OPENAPI_KEY = key

def create_openai():
    global _OPENAPI_KEY
    return OpenAI(api_key=_OPENAPI_KEY)


def create_chat_client():
    """Use the normal OpenAI client unless an operator opts in to a separate chat endpoint.
    The ordinary OpenAI key is never passed to the alternative endpoint.
    """
    base_url = os.environ.get("OPENMOXIE_CHAT_BASE_URL", "").strip()
    if not base_url:
        return create_openai()

    try:
        parsed = urlsplit(base_url)
        host = parsed.hostname
        if (parsed.scheme not in ("http", "https") or not host
                or parsed.username or parsed.password or parsed.query or parsed.fragment):
            raise ValueError()
        # Validate port without logging the configured URL.
        _ = parsed.port
    except ValueError:
        raise ValueError("Invalid optional chat endpoint configuration") from None

    key = os.environ.get("OPENMOXIE_CHAT_API_KEY", "").strip()
    if parsed.scheme == "http":
        # Only trusted local endpoints may use HTTP without a real API key.
        local_host = host in ("localhost", "host.docker.internal")
        try:
            ip = ipaddress.ip_address(host)
            local_host = local_host or ip.is_loopback or (ip.is_private and not ip.is_unspecified)
        except ValueError:
            pass
        if not local_host or key:
            raise ValueError("Optional HTTP chat endpoint must be local and must not use an API key")

    return OpenAI(base_url=base_url, api_key=key or "local-no-auth",
                  organization="", project="")
