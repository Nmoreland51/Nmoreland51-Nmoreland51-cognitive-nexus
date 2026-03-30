#!/usr/bin/env python3
"""Developer launcher for Cognitive Nexus AI."""

from __future__ import annotations

import sys
from pathlib import Path

from cognitive_nexus.config import get_settings
from cognitive_nexus.launcher import launch_streamlit_app


def main() -> int:
    settings = get_settings()
    app_path = Path(__file__).parent / "streamlit_app.py"

    if not app_path.exists():
        sys.stderr.write(f"Main app not found: {app_path}\n")
        return 1

    sys.stdout.write("Starting Cognitive Nexus AI developer launcher\n")
    sys.stdout.write(f"Opening {settings.app_url}\n")
    sys.stdout.write("Press Ctrl+C to stop the app\n")
    return launch_streamlit_app(app_path, settings=settings)


if __name__ == "__main__":
    raise SystemExit(main())
