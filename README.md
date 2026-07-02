# litellm-sessionid-callback

A [LiteLLM Proxy](https://github.com/BerriAI/litellm) custom logger callback
that extracts a session/chat identifier from incoming request metadata or
headers and propagates it into the request's `metadata`. This is useful for
logging, analytics, and downstream integrations (for example,
[Open WebUI](https://github.com/open-webui/open-webui)) that rely on a stable
`session_id` / `chat_id` / `conversation_id` value.

## How it works

The callback inspects the request `metadata` (and nested `headers`) for a
session identifier coming from any of the following sources, checked in order.
**Metadata keys take priority over headers**; within each group the first
non-empty match wins.

**Metadata keys** (highest priority):

1. `metadata.session_id`
2. `metadata.chat_id`
3. `metadata.conversation_id`

**Headers** (matched case-insensitively), checked in this order:

1. `x-openwebui-chat-id` — [Open WebUI](https://github.com/open-webui/open-webui)
2. `x-session-id` — generic session id
3. `x-conversation-id` — LibreChat / generic conversation id
4. `x-chat-id` — generic chat id
5. `x-request-id` — request/correlation id (fallback for tracing)

If an identifier is found, it is normalized to a string and written back into
`metadata.session_id`, `metadata.chat_id`, and `metadata.conversation_id`
(the default set — configurable via `SESSION_CB_TARGET_FIELDS`) so that every
downstream consumer sees a consistent value.

> **Note (Open WebUI):** For Open WebUI to actually forward the
> `x-openwebui-chat-id` header (and other user-info headers) to LiteLLM, it
> must be started with `ENABLE_FORWARD_USER_INFO_HEADERS=True`. Without this
> flag the header is not sent and the callback will fall back to whatever
> session identifier (if any) is present in the request metadata.

> **Extending:** Behavior is configurable via environment variables — see
> [Configuration](#configuration). You can also edit the module-level tuples
> at the top of `sessionid_callback.py` (`SESSION_ID_HEADER_NAMES`,
> `SESSION_ID_METADATA_KEYS`, `SESSION_ID_TARGET_FIELDS`) as a fallback.

## Configuration

All runtime tuning is done via environment variables (no code edits required).
Each accepts a comma-separated list; the defaults below reproduce the built-in
behavior. Env values override the defaults at proxy start.

| Variable | Default | Description |
|---|---|---|
| `SESSION_CB_HEADER_NAMES` | `x-openwebui-chat-id, x-session-id, x-conversation-id, x-chat-id, x-request-id` | Header names checked (case-insensitively), in priority order. First non-empty match wins. |
| `SESSION_CB_METADATA_KEYS` | `session_id, chat_id, conversation_id` | Metadata keys checked (highest priority), in order. |
| `SESSION_CB_TARGET_FIELDS` | `session_id, chat_id, conversation_id` | Metadata fields the resolved id is written back into. |
| `SESSION_CB_DEBUG` | _(unset = off)_ | When set to `true` (also accepts `1` / `yes` / `on`), prints incoming headers on every call. |

### Examples

Only check one header and write to a single field:

```bash
export SESSION_CB_HEADER_NAMES="x-continue-sessionid"
export SESSION_CB_TARGET_FIELDS="session_id"
```

Add Continue.dev / LangChain headers, drop the `x-request-id` fallback:

```bash
export SESSION_CB_HEADER_NAMES="x-continue-sessionid,x-openwebui-chat-id,x-session-id,x-conversation-id,x-chat-id"
```

Enable verbose logging of incoming headers:

```bash
export SESSION_CB_DEBUG=true
```

With the Docker image, pass the same vars via `-e`:

```bash
docker run ... \
  -e SESSION_CB_HEADER_NAMES="x-continue-sessionid,x-openwebui-chat-id" \
  -e SESSION_CB_DEBUG=true \
  ...
```

## Installation

The plugin is installed by placing `sessionid_callback.py` into a folder on
the LiteLLM proxy host and registering it in the LiteLLM config file under
`litellm_settings`:

```yaml
litellm_settings:
  callbacks: sessionid_callback.session_id_handler
```

### Steps

1. Copy `sessionid_callback.py` to a folder that is importable by the LiteLLM
   proxy process, e.g.:

   ```
   /path/to/litellm/plugins/sessionid_callback.py
   ```

2. Make sure that folder is on the Python path when the proxy starts. With the
   official Docker image you can mount the file and extend `PYTHONPATH`, for
   example:

   ```bash
   docker run ... \
     -v /path/to/litellm/plugins:/app/plugins \
     -e PYTHONPATH="/app/plugins:$PYTHONPATH" \
     -v /path/to/config.yaml:/app/config.yaml \
     ghcr.io/berriai/litellm:main-latest \
     --config /app/config.yaml
   ```

3. Add the callback to your `config.yaml`:

   ```yaml
   litellm_settings:
     callbacks: sessionid_callback.session_id_handler
   ```

   The value `sessionid_callback.session_id_handler` points Python at the
   `session_id_handler` instance exported at the bottom of
   `sessionid_callback.py`.

4. Restart the LiteLLM proxy. The callback will run before every call and
   normalize the session identifier.

## Requirements

- [LiteLLM](https://github.com/BerriAI/litellm) >= 1.x with the proxy server
  enabled (`litellm.integrations.custom_logger` and
  `litellm.proxy.proxy_server` must be available).

## License

[MIT](LICENSE)
