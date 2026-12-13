# Backend security

## What we protect against

The server controls the (virtual) robot and later the camera. It listens only on this computer, but **any web page open in the browser can still send requests to 127.0.0.1**. So being local is not enough.

| Check | Stops |
|---|---|
| Listen on 127.0.0.1 only (other values are refused) | other computers on the network |
| Reject non-loopback client addresses | a mistake in how the server is launched |
| `Host` must be `127.0.0.1:PORT` or `localhost:PORT` | DNS rebinding (a web site whose name is re-pointed to this computer) |
| `Origin`, when present, must be allowed; required for WebSocket | other web pages sending commands |
| Bearer token on everything except health and ready | other programs and pages that do not know the secret |
| CORS lists exact origins, never `*` | other pages reading answers |

## The token

- Random each run (32 random bytes), or `GESTRO_API_TOKEN`. Printed to the console once when random; never logged.
- Compared in constant time.
- REST: `Authorization` header. WebSocket: the first message, never the address, because addresses end up in history and logs.
- It does not expire while the server runs. Restart to replace it.

## Logs and errors

- One JSON line per event: startup, model checks, requests (method, path without query, status, duration), robot changes, connections, refusals, failures.
- Never logged: tokens, headers, request bodies, images, video, landmarks, participant identifiers.
- Error responses carry a code and a fixed message. No traceback, path or exception text. Tracebacks of unexpected errors go to the local console only, and may contain local paths.

## MediaPipe isolation

Unchanged. This server does not import or run MediaPipe, and no sandbox policy was modified. When the camera is connected, detection must run in the existing no-network worker, with no unrestricted fallback.

## Network and telemetry

- The server process itself is **not** network-isolated: it has to serve the browser. Our code makes no outgoing connection. We did not capture traffic to prove this for every library.
- FastAPI installs `opentelemetry-api`. Alone it only defines functions and sends nothing. Do not add an OpenTelemetry SDK or exporter without review.

## Not covered

- Another program running as the same user can read the console or the process memory.
- No TLS: traffic stays on the loopback interface.
- No rate limiting. Guessing a random 256-bit token is not practical.
- A model file is a pickle. It is loaded only after its checksum matches the one in `configs/live_recognition.json`; whoever can edit that file and the model can run code.
- No independent security review has been done.
