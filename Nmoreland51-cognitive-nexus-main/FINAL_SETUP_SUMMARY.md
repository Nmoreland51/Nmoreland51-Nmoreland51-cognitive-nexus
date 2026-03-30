# Cognitive Nexus AI Setup Summary

## Active Entry Points

- Developer launcher: `launch.py`
- Runtime / packaged entrypoint: `run.py`
- Main app: `cognitive_nexus_ai.py`

## Packaging Files

- `cognitive_nexus_ai.spec`
- `build_executable.bat`
- `create_icon.py`
- `requirements_packaging.txt`
- `verify_setup.py`

## Current Workflow

1. Install dependencies with `pip install -r requirements.txt`
2. Run locally with `python launch.py`
3. Build with `build_executable.bat`
4. Distribute `dist/CognitiveNexusAI/` after a successful build

## Notes

- `launch_cognitive_nexus.bat` is no longer part of the supported flow.
- Shared runtime/config helpers now live under `cognitive_nexus/`.
- The app creates `data/` and `ai_system/` directories at runtime as needed.
