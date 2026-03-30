"""Shared application configuration for Cognitive Nexus AI."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path


@dataclass(frozen=True)
class CognitiveNexusSettings:
    app_title: str = "Cognitive Nexus AI"
    page_icon: str = ":brain:"
    host: str = "localhost"
    port: int = 8501
    ollama_url: str = "http://localhost:11434"
    data_dir: Path = Path("data")
    app_dir: Path = Path("ai_system")
    knowledge_bank_dir: Path = Path("ai_system/knowledge_bank")
    reasoning_dir: Path = Path("ai_system/knowledge_bank/reasoning")
    image_dir: Path = Path("ai_system/knowledge_bank/images")
    web_research_dir: Path = Path("ai_system/knowledge_bank/web_research")
    icon_path: Path = Path("icon.ico")
    main_app_file: str = "cognitive_nexus_ai.py"

    @property
    def app_url(self) -> str:
        return f"http://{self.host}:{self.port}"


@lru_cache(maxsize=1)
def get_settings() -> CognitiveNexusSettings:
    host = os.environ.get("COGNITIVE_NEXUS_HOST", "localhost")
    port = int(os.environ.get("COGNITIVE_NEXUS_PORT", "8501"))
    ollama_url = os.environ.get("OLLAMA_URL", "http://localhost:11434")

    settings = CognitiveNexusSettings(host=host, port=port, ollama_url=ollama_url)
    ensure_directories(settings)
    return settings


def ensure_directories(settings: CognitiveNexusSettings) -> None:
    for path in (
        settings.data_dir,
        settings.app_dir,
        settings.knowledge_bank_dir,
        settings.reasoning_dir,
        settings.image_dir,
        settings.web_research_dir,
    ):
        path.mkdir(parents=True, exist_ok=True)
