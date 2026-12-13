"""Start the backend on this computer only.

    python backend/run.py

Without GESTRO_API_TOKEN a new token is made for this run and printed once.
"""

from __future__ import annotations

import sys

import uvicorn

from app.core.config import Settings
from app.main import create_app


def main() -> int:
    try:
        settings = Settings.from_env()
    except ValueError as error:
        print(f"Configuration error: {error}", file=sys.stderr)
        return 2
    app = create_app(settings)
    if settings.token_generated:  # printed, deliberately not logged
        print(f"Access token for this run: {settings.api_token.get_secret_value()}", flush=True)
    uvicorn.run(app, host=settings.host, port=settings.port,
                access_log=False,        # it would record query strings
                proxy_headers=False,     # never trust forwarded addresses
                server_header=False, ws_max_size=4096, log_level="warning")
    return 0


if __name__ == "__main__":
    sys.exit(main())
