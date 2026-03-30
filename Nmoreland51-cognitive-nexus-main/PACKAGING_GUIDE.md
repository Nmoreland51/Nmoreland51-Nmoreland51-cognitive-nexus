# Cognitive Nexus AI Packaging Guide

## Canonical Entry Points

- Local development: `python launch.py`
- Packaged/runtime flow: `run.py`

## Manual Build

```bash
pip install pyinstaller
python create_icon.py
pyinstaller cognitive_nexus_ai.spec --clean
python package_size_report.py dist/CognitiveNexusAI
```

## Distribution Target

Share the `dist/CognitiveNexusAI/` folder after a successful build.

## Packaging Notes

- `create_icon.py` is a build helper, not a runtime step.
- `cognitive_nexus/` contains shared runtime modules and must be included with the app.
- `run.py` is the only supported packaged launcher path.
- `package_size_report.py` gives a quick before/after view of the packaged output.
- The spec keeps heavyweight optional AI libraries bundled only through narrow top-level hidden imports rather than broad "include everything" lists.
