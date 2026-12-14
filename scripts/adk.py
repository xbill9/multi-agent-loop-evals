#!/usr/bin/env python3
"""`adk` with mal_evals.otel_compat applied first; run_evals.py calls this."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mal_evals import otel_compat  # noqa: E402

otel_compat.patch()

from google.adk.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.argv[0] = "adk"
    sys.exit(main())
