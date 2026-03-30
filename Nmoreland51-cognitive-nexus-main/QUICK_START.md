# Cognitive Nexus AI Quick Start

## For Developers

1. Install dependencies:
   ```bash
   python -m pip install -r requirements.txt
   ```
2. Launch the supported development entrypoint:
   ```bash
   python launch.py
   ```
3. Stop the app with `Ctrl+C`.

Alternative direct run:

```bash
python -m streamlit run streamlit_app.py
```

## For Packaged Builds

1. Build with:
   ```bash
   build_executable.bat
   ```
2. Run the packaged entrypoint:
   `dist\CognitiveNexusAI\CognitiveNexusAI.exe`

## Notes

- Default URL: `http://localhost:8501`
- Shared host/port settings live in `cognitive_nexus/config.py`
- `run.py` is the packaging/runtime wrapper
- `launch.py` is the supported local development launcher
- `streamlit_app.py` is the browser entrypoint
