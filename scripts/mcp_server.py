# -*- coding: utf-8 -*-
"""Stdio MCP entry point (newline-delimited JSON-RPC 2.0).

stdout is reserved for protocol frames. Diagnostics go to stderr via the engine
module, so a host can never mistake a log line for a JSON-RPC response.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from jobhunter.mcp_server import main  # noqa: E402


if __name__ == "__main__":
    raise SystemExit(main())


# LOGGING_AND_COMMENTS_DECISIONS
# No logging here: the engine owns the stderr startup line. Any print added to
# this wrapper would corrupt the stdout frame stream and break the host handshake.
