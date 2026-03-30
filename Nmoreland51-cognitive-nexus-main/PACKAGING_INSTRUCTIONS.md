# Cognitive Nexus AI Packaging Instructions

This repo now uses one runtime wrapper for packaging: `run.py`.

## Build Workflow

1. Verify Python is available on PATH.
2. Install packaging dependencies:
   ```bash
   pip install -r requirements_packaging.txt
   ```
3. Generate or refresh the icon if needed:
   ```bash
   python create_icon.py
   ```
4. Build:
   ```bash
   build_executable.bat
   ```
5. Review the generated size summary or run:
   ```bash
   python package_size_report.py dist/CognitiveNexusAI
   ```

## Supported Files

```text
cognitive_nexus_ai.py      Main Streamlit app
run.py                     Packaged/runtime entrypoint
cognitive_nexus_ai.spec    PyInstaller spec
build_executable.bat       Build script
icon.ico                   Application icon asset
```

## Expected Behavior

- The packaged executable launches the Streamlit app through `run.py`.
- The app opens at `http://localhost:8501` unless overridden by environment variables.
- Browser launch uses Microsoft Edge when available and falls back to the system browser.

## Current Constraints

- Packaging is still based on the cleaned monolith plus shared helper modules.
- Optional local-model and image-generation dependencies still dominate build size when installed.
- Some legacy docs and demo files remain in the repo as references, but they are not part of the supported packaging flow.

## What The Spec Optimizes

- Packages only runtime files needed by the app and launcher flow.
- Avoids bundling docs, tests, backups, demo scripts, and copy files.
- Keeps hidden imports narrow so PyInstaller does not pull in extra trees "just in case."
- Uses explicit excludes for unrelated notebook, test, media, and scientific stacks that are not part of the shipped app.
