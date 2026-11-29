"""Production entry point used by start.sh: `python -m app.serve`.

Reads HOST / PORT from the environment (default 127.0.0.1:8000), refuses a non-loopback bind without
PORTAL_PASSWORD (unless ALLOW_INSECURE_LAN=1), then runs one uvicorn worker serving app.main:app.
"""

from __future__ import annotations

import sys

from app.config import get_settings
from app.security import InsecureBindError, check_bind_safety


def _run_uvicorn(host: str, port: int) -> None:
    import uvicorn

    uvicorn.run("app.main:app", host=host, port=port, workers=1)


def main() -> None:
    settings = get_settings()
    try:
        check_bind_safety(settings.host, settings)
    except InsecureBindError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(2)
    _run_uvicorn(settings.host, settings.port)


if __name__ == "__main__":
    main()
