#!/usr/bin/env python3
"""Packaged/runtime entrypoint for Cognitive Nexus AI."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from cognitive_nexus.config import get_settings
from cognitive_nexus.launcher import launch_streamlit_app


def resolve_app_path() -> Path:
    if getattr(sys, "frozen", False):
        base_path = Path(getattr(sys, "_MEIPASS", Path.cwd()))
    else:
        base_path = Path(__file__).parent

    streamlit_entry = base_path / "streamlit_app.py"
    if streamlit_entry.exists():
        return streamlit_entry

    settings = get_settings()
    return base_path / settings.main_app_file


def main() -> int:
    settings = get_settings()
    app_path = resolve_app_path()
    if not app_path.exists():
        sys.stderr.write(f"Main app not found: {app_path}\n")
        return 1

    os.chdir(app_path.parent)
    sys.stdout.write("Starting Cognitive Nexus AI runtime entrypoint\n")
    sys.stdout.write(f"Opening {settings.app_url}\n")
    sys.stdout.write("Press Ctrl+C to stop the app\n")
    return launch_streamlit_app(app_path, settings=settings)


if __name__ == "__main__":
    raise SystemExit(main())
