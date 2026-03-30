# Cognitive Nexus AI

Privacy-focused Streamlit AI assistant with local-model support, web research, memory, and optional reasoning views.

## Current App Shape

- Canonical browser entrypoint: `streamlit_app.py`
- Main app implementation: `cognitive_nexus_ai.py`
- Canonical developer launcher: `launch.py`
- Canonical packaged/runtime entrypoint: `run.py`
- Shared support modules: `cognitive_nexus/`
- Optional integrations in the main UI:
  - reasoning history and controls
  - URL extraction and research history
  - local image generation when dependencies are installed

## Quick Start

1. Install dependencies:
   ```bash
   python -m pip install -r requirements.txt
   ```
2. Start the app:
   ```bash
   python launch.py
   ```
3. Open `http://localhost:8501` if the browser does not open automatically.

You can also run Streamlit directly:

```bash
python -m streamlit run streamlit_app.py
```

If `python` is not available in your terminal on Windows, install Python 3 and enable `Add python.exe to PATH` during setup.

## Configuration

Supported environment variables:

```bash
COGNITIVE_NEXUS_HOST=localhost
COGNITIVE_NEXUS_PORT=8501
OLLAMA_URL=http://localhost:11434
ANTHROPIC_API_KEY=your_api_key_here
```

The app now uses a shared configuration layer in `cognitive_nexus/config.py` so launchers and the main app agree on ports, data paths, and runtime defaults.

## Repo Layout

```text
cognitive_nexus_ai.py        Main Streamlit implementation
streamlit_app.py             Dedicated Streamlit browser entrypoint
cognitive_nexus/             Shared config, runtime, launcher, and UI helpers
ai_reasoning_system.py       Reasoning renderer and history controls
web_research_module.py       URL extraction and chunking helpers
launch.py                    Developer launcher
run.py                       Packaged/runtime entrypoint
create_icon.py               One-time icon asset generator
```

Legacy `*Copy*`, backup, and demo files remain as historical references, but the files above are the supported implementation path.

## Optional Features

- Ollama for local chat models
- Hugging Face / OpenChat support
- Stable Diffusion image generation
- Advanced content extraction with `trafilatura`

When optional dependencies are unavailable, the app falls back gracefully and surfaces that state in the UI.

## Packaging

Packaging cleanup is partially complete:

- `run.py` is the supported runtime entrypoint.
- `create_icon.py` now produces a real `.ico` only when Pillow is installed.
- build and verification docs/scripts now target the active launcher flow.

See `PACKAGING_INSTRUCTIONS.md` for the current packaging workflow.
