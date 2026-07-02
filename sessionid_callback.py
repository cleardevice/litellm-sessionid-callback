import os
from litellm.integrations.custom_logger import CustomLogger
from litellm.proxy.proxy_server import UserAPIKeyAuth, DualCache
from typing import Iterable, Literal, Optional, Tuple


def _env_list(name: str, default: Tuple[str, ...]) -> Tuple[str, ...]:
    """Read a comma-separated list from the environment, falling back to default."""
    raw = os.getenv(name)
    if not raw:
        return default
    return tuple(s.strip() for s in raw.split(",") if s.strip())


# Header names checked (case-insensitively) when looking for a session id.
# Listed in priority order; the first non-empty match wins.
# Override at runtime via the SESSION_CB_HEADER_NAMES env var (comma-separated).
SESSION_ID_HEADER_NAMES = _env_list(
    "SESSION_CB_HEADER_NAMES",
    (
        "x-openwebui-chat-id",
        "x-session-id",
        "x-conversation-id",
        "x-chat-id",
        "x-request-id",
    ),
)

# Metadata keys checked (in order) when looking for a session id.
# Override at runtime via the SESSION_CB_METADATA_KEYS env var.
SESSION_ID_METADATA_KEYS = _env_list(
    "SESSION_CB_METADATA_KEYS",
    ("session_id", "chat_id", "conversation_id"),
)

# Metadata fields the resolved session id is written back into.
# Override at runtime via the SESSION_CB_TARGET_FIELDS env var.
SESSION_ID_TARGET_FIELDS = _env_list(
    "SESSION_CB_TARGET_FIELDS",
    ("session_id", "chat_id", "conversation_id"),
)

# When true, prints the incoming headers on every call for debugging.
DEBUG = os.getenv("SESSION_CB_DEBUG", "").lower() in ("true", "1", "yes", "on")


def _get_header_ci(headers: dict, name: str) -> Optional[object]:
    """Return a header value by name, matching case-insensitively."""
    if not headers:
        return None
    name_l = name.lower()
    for k, v in headers.items():
        if str(k).lower() == name_l:
            return v
    return None


def _first_present(headers: dict, names: Iterable[str]) -> Optional[object]:
    for n in names:
        v = _get_header_ci(headers, n)
        if v:
            return v
    return None


class SessionIdCallback(CustomLogger):
    async def async_pre_call_hook(
        self,
        user_api_key_dict: UserAPIKeyAuth,
        cache: DualCache,
        data: dict,
        call_type: Literal["completion", "text_completion", "embeddings", "image_generation", "moderation", "audio_transcription"],
    ):
        metadata = data.get("metadata") or {}

        headers = metadata.get("headers") or {}
        if not headers:
            headers = metadata.get("requester_metadata", {}).get("headers") or {}
        if DEBUG:
            print("headers", dict(headers))

        chat_id = _first_present(headers, SESSION_ID_HEADER_NAMES)
        session_id = (
            next(
                (metadata.get(k) for k in SESSION_ID_METADATA_KEYS if metadata.get(k)),
                None,
            )
            or chat_id
        )

        if session_id:
            if "metadata" not in data or data["metadata"] is None:
                data["metadata"] = {}

            session_id = str(session_id)
            for field in SESSION_ID_TARGET_FIELDS:
                data["metadata"][field] = session_id

        return data

session_id_handler = SessionIdCallback()
