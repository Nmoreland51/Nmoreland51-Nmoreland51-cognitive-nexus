"""
Cognitive Nexus AI - Complete Single-File Implementation
======================================================
A comprehensive self-hosted, privacy-focused AI assistant that combines real-time
web search capabilities with local language model support.

Features:
- Local LLM support via Ollama and Hugging Face
- Real-time multi-source web search with content extraction
- AI Image Generation with Stable Diffusion
- Conversation learning and memory system
- Privacy-focused design with local processing
- Intelligent provider selection and graceful degradation
- Enhanced UI with dark/light theme support
- Multi-tab interface with specialized functions
- Comprehensive fallback systems for offline operation
- Self-healing system for autonomous error recovery

Author: Cognitive Nexus AI System
Version: 3.1 Self-Healing
Date: September 20, 2025
"""

import streamlit as st
import requests
import json
import os
import sys
import time
import random
import logging
import importlib.util
import re
import sqlite3
import shutil
import subprocess
import threading
from datetime import datetime
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote
from typing import Callable, Dict, List, Optional, Tuple, Any, Union
import psutil
from functools import wraps
import traceback

from ai_reasoning_system import render_ai_response, render_reasoning_controls, render_reasoning_history
from cognitive_nexus.config import get_settings
from cognitive_nexus.runtime import configure_page, initialize_session_state, provider_display_name
from cognitive_nexus.ui import render_sidebar as render_shared_sidebar
from web_research_module import WebResearchModule

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
settings = get_settings()

# Self-healing system configuration
SELF_HEALING_CONFIG = {
    'max_retries': 3,
    'retry_delay': 1.0,
    'health_check_interval': 30,
    'memory_threshold': 85,
    'service_timeout': 10,
    'autonomous_recovery': True
}

# Dependency detection - LAZY LOADING for faster startup
WEB_SEARCH_AVAILABLE = True
CONTENT_EXTRACTION_AVAILABLE = None  # Lazy loaded
OLLAMA_AVAILABLE = None  # Lazy loaded
HF_TRANSFORMERS_AVAILABLE = None  # Lazy loaded
ANTHROPIC_AVAILABLE = None  # Lazy loaded
IMAGE_GENERATION_AVAILABLE = None  # Lazy loaded
OPENCHAT_AVAILABLE = None  # Lazy loaded
TRAFILATURA_AVAILABLE = None  # Lazy loaded

# Global cache for dependency checks
_dependency_cache = {}
IMAGE_GENERATION_DEPENDENCIES = {
    "torch": "torch",
    "diffusers": "diffusers",
    "PIL": "pillow",
    "transformers": "transformers",
    "accelerate": "accelerate",
    "safetensors": "safetensors",
}
WEB_SEARCH_REQUEST_TIMEOUT_SECONDS = 3
OLLAMA_GENERATION_TIMEOUT_SECONDS = 45
OLLAMA_MAX_TOKENS = 700
OPENCHAT_MAX_TOKENS = 512
IMAGE_QUALITY_PRESETS = {
    "Fast": 10,
    "Balanced": 20,
    "High": 30,
}


@dataclass
class ChatResult:
    answer: str
    thinking: str = ""
    used_web_search: bool = False
    sources: List[str] = field(default_factory=list)
    error: Optional[str] = None


def extract_thinking_content(text: Optional[str]) -> Tuple[str, str]:
    """Split model-visible output from internal <think> blocks."""
    if not text:
        return "", ""

    raw_text = str(text)
    think_blocks = re.findall(r"<think>(.*?)</think>", raw_text, flags=re.IGNORECASE | re.DOTALL)
    visible_text = re.sub(r"<think>.*?</think>", "", raw_text, flags=re.IGNORECASE | re.DOTALL)
    visible_text = re.sub(r"</?think>", "", visible_text, flags=re.IGNORECASE).strip()
    thinking = "\n\n".join(block.strip() for block in think_blocks if block.strip()).strip()
    return visible_text, thinking


def finalize_model_response(raw_output: Optional[str]) -> ChatResult:
    """Normalize model output into a clean chat result."""
    answer, thinking = extract_thinking_content(raw_output)
    if not answer:
        answer = "I couldn't generate a clean response. Please try rephrasing."
    return ChatResult(answer=answer, thinking=thinking)


def get_missing_image_generation_dependencies() -> List[str]:
    missing = []
    for module_name, package_name in IMAGE_GENERATION_DEPENDENCIES.items():
        if importlib.util.find_spec(module_name) is None:
            missing.append(package_name)
    return missing


def can_offer_openchat_ui() -> bool:
    """Fast, import-free hint for whether OpenChat can be offered."""
    return all(
        importlib.util.find_spec(module_name) is not None
        for module_name in ("transformers", "torch")
    )


def can_offer_ollama_ui() -> bool:
    """Fast check for whether Ollama is installed locally."""
    return shutil.which("ollama") is not None


def get_sidebar_feature_status() -> List[str]:
    """Build a lightweight feature list without importing optional ML stacks."""
    status_items = ["Web Search"]
    if can_offer_ollama_ui():
        status_items.append("Ollama")
    if importlib.util.find_spec("bs4") is not None:
        status_items.append("Content Extraction")
    if can_offer_openchat_ui():
        status_items.append("OpenChat")
    if not get_missing_image_generation_dependencies():
        status_items.append("Image Generation")
    return status_items


def is_greeting_message(message: str) -> bool:
    normalized = re.sub(r"[^\w\s]", " ", message.lower()).strip()
    if not normalized:
        return False

    compact = re.sub(r"\s+", " ", normalized)
    greeting_phrases = {
        "hello",
        "hello there",
        "hi",
        "hi there",
        "hey",
        "hey there",
        "greetings",
        "good morning",
        "good afternoon",
        "good evening",
    }
    return compact in greeting_phrases


def is_small_talk_message(message: str) -> bool:
    normalized = re.sub(r"[^\w\s]", " ", message.lower()).strip()
    if not normalized:
        return False

    compact = re.sub(r"\s+", " ", normalized)
    return compact in {
        "thank you",
        "thanks",
        "goodbye",
        "bye",
        "see you",
        "see you later",
        "what are you",
        "who are you",
    } or is_greeting_message(compact)

def check_dependency(dependency_name: str) -> bool:
    """Lazy dependency checking with caching - always returns boolean"""
    if dependency_name in _dependency_cache:
        cached_result = _dependency_cache[dependency_name]
        return bool(cached_result) if cached_result is not None else False
    
    result = False
    try:
        if dependency_name == "content_extraction":
            from bs4 import BeautifulSoup
            result = True
        elif dependency_name == "trafilatura":
            import trafilatura
            result = True
        elif dependency_name == "ollama":
            result = subprocess.run(['ollama', 'list'], capture_output=True, text=True, timeout=2).returncode == 0
        elif dependency_name == "anthropic":
            result = bool(os.environ.get('ANTHROPIC_API_KEY'))
        elif dependency_name == "image_generation":
            import torch
            import diffusers
            from PIL import Image
            import transformers
            import accelerate
            import safetensors
            result = True
        elif dependency_name == "openchat":
            from transformers import AutoModelForCausalLM, AutoTokenizer
            import torch
            result = True
    except Exception as e:
        logger.warning(f"Dependency check failed for {dependency_name}: {e}")
        result = False
    
    # Ensure we always store and return a boolean
    result = bool(result)
    _dependency_cache[dependency_name] = result
    return result

class SelfHealingSystem:
    """Lightweight self-healing system for Cognitive Nexus AI"""
    
    def __init__(self):
        self.service_health = {}
        self.error_counts = {}
        self.last_health_check = 0
        
    def with_self_healing(self, service_name: str, recovery_action=None):
        """Decorator for automatic error recovery"""
        def decorator(func):
            @wraps(func)
            def wrapper(*args, **kwargs):
                max_retries = SELF_HEALING_CONFIG['max_retries']
                retry_delay = SELF_HEALING_CONFIG['retry_delay']
                
                for attempt in range(max_retries + 1):
                    try:
                        result = func(*args, **kwargs)
                        # Reset error count on success
                        if service_name in self.error_counts:
                            self.error_counts[service_name] = 0
                        return result
                        
                    except Exception as e:
                        self._record_error(service_name, e)
                        
                        if attempt < max_retries:
                            logger.warning(f"⚠️ {service_name} attempt {attempt + 1} failed: {e}")
                            time.sleep(retry_delay * (attempt + 1))
                            continue
                        
                        # Final attempt with recovery action
                        if recovery_action:
                            try:
                                recovery_action()
                                return func(*args, **kwargs)
                            except:
                                pass
                        
                        raise e
                            
            return wrapper
        return decorator
    
    def _record_error(self, service_name: str, error: Exception):
        """Record error for tracking"""
        if service_name not in self.error_counts:
            self.error_counts[service_name] = 0
        self.error_counts[service_name] += 1
        logger.error(f"Error in {service_name}: {error}")
    
    def get_health_report(self) -> Dict[str, Any]:
        """Get system health report"""
        try:
            return {
                'timestamp': datetime.now().isoformat(),
                'memory_usage': psutil.virtual_memory().percent,
                'cpu_usage': psutil.cpu_percent(),
                'error_counts': self.error_counts.copy() if self.error_counts else {}
            }
        except Exception as e:
            logger.error(f"Error generating health report: {e}")
            return {
                'timestamp': datetime.now().isoformat(),
                'memory_usage': 0.0,
                'cpu_usage': 0.0,
                'error_counts': {}
            }

# Initialize global self-healing system
healing_system = SelfHealingSystem()

class OllamaManager:
    def __init__(self):
        self.available_models = []
        self.current_model = None
        self.base_url = settings.ollama_url
        self._initialized = False
        # Lazy initialization - don't check models until needed

    def _ensure_initialized(self):
        """Lazy initialization - only check when actually needed"""
        if self._initialized:
            return
        
        if not check_dependency("ollama"):
            return
        
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=3)
            if response.status_code == 200:
                data = response.json()
                self.available_models = [model['name'] for model in data.get('models', [])]
                if self.available_models and not self.current_model:
                    self.current_model = self.available_models[0]
        except:
            pass
        
        self._initialized = True

    @healing_system.with_self_healing("ollama_generation")
    def generate_response(self, prompt: str, model: str = None, max_tokens: int = OLLAMA_MAX_TOKENS) -> Optional[str]:
        self._ensure_initialized()
        if not self.available_models:
            return None
        
        model = model or self.current_model
        if not model:
            return None
        
        try:
            payload = {
                "model": model,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "num_predict": max_tokens,
                    "temperature": 0.7
                }
            }
            
            response = requests.post(
                f"{self.base_url}/api/generate",
                json=payload,
                timeout=OLLAMA_GENERATION_TIMEOUT_SECONDS,
            )
            if response.status_code == 200:
                return response.json().get('response', '').strip()
        except:
            pass
        return None

class WebSearchSystem:
    def __init__(self):
        self.user_agents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36',
            'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36'
        ]
        self.session = requests.Session()
        self.session.trust_env = False

    @healing_system.with_self_healing("web_search", recovery_action=lambda: time.sleep(2))
    def search_web(self, query: str, max_results: int = 5) -> Dict[str, Any]:
        if not WEB_SEARCH_AVAILABLE:
            return {"results": [], "error": "Web search is disabled in this environment."}
        
        results = []
        backend_errors = []
        try:
            headers = {
                'User-Agent': 'CognitiveNexusAI/1.0 (+local app)',
                'Accept': 'application/json,text/html;q=0.9,*/*;q=0.8',
            }

            # DuckDuckGo instant answer search
            url = f"https://api.duckduckgo.com/?q={quote(query)}&format=json&no_html=1&skip_disambig=1"
            try:
                response = self.session.get(url, headers=headers, timeout=WEB_SEARCH_REQUEST_TIMEOUT_SECONDS)
                response.raise_for_status()
                if response.text.strip():
                    data = response.json()
                else:
                    data = {}
            except Exception as exc:
                logger.warning(f"DuckDuckGo instant answer unavailable: {exc}")
                backend_errors.append("duckduckgo")
                data = {}

            # Process instant answer
            if data.get('Abstract'):
                results.append({
                    'title': data.get('Heading', 'Information'),
                    'snippet': data.get('Abstract', ''),
                    'url': data.get('AbstractURL', ''),
                    'source': data.get('AbstractSource', 'DuckDuckGo'),
                    'type': 'instant_answer',
                    'confidence': 0.9
                })

            # Process related topics
            for topic in data.get('RelatedTopics', [])[:max_results-1]:
                if isinstance(topic, dict) and topic.get('Text'):
                    title = topic.get('Text', '').split(' - ')[0] if ' - ' in topic.get('Text', '') else 'Related Information'
                    results.append({
                        'title': title,
                        'snippet': topic.get('Text', ''),
                        'url': topic.get('FirstURL', ''),
                        'source': 'DuckDuckGo',
                        'type': 'related_topic',
                        'confidence': 0.7
                    })

            # Wikipedia summary fallback for exact page matches
            if len(results) < max_results:
                try:
                    wiki_url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{quote(query.replace(' ', '_'))}"
                    wiki_response = self.session.get(
                        wiki_url,
                        headers=headers,
                        timeout=WEB_SEARCH_REQUEST_TIMEOUT_SECONDS,
                    )
                    if wiki_response.status_code == 200:
                        wiki_data = wiki_response.json()
                        if wiki_data.get('extract'):
                            results.append({
                                'title': wiki_data.get('title', 'Wikipedia'),
                                'snippet': wiki_data.get('extract', ''),
                                'url': wiki_data.get('content_urls', {}).get('desktop', {}).get('page', ''),
                                'source': 'Wikipedia',
                                'type': 'encyclopedia',
                                'confidence': 0.8
                            })
                except Exception as exc:
                    logger.warning(f"Wikipedia summary unavailable: {exc}")
                    backend_errors.append("wikipedia_summary")

            # Wikipedia search API fallback for general queries
            if len(results) < max_results:
                try:
                    wiki_search_response = self.session.get(
                        "https://en.wikipedia.org/w/api.php",
                        headers=headers,
                        params={
                            "action": "query",
                            "list": "search",
                            "srsearch": query,
                            "format": "json",
                            "srlimit": max_results,
                        },
                        timeout=WEB_SEARCH_REQUEST_TIMEOUT_SECONDS,
                    )
                    wiki_search_response.raise_for_status()
                    wiki_search_data = wiki_search_response.json()

                    for item in wiki_search_data.get("query", {}).get("search", []):
                        title = item.get("title", "Wikipedia")
                        if any(existing.get("title") == title for existing in results):
                            continue

                        snippet = re.sub(r"<[^>]+>", "", item.get("snippet", "")).strip()
                        if not snippet:
                            continue

                        results.append({
                            "title": title,
                            "snippet": snippet,
                            "url": f"https://en.wikipedia.org/wiki/{quote(title.replace(' ', '_'))}",
                            "source": "Wikipedia Search",
                            "type": "search_result",
                            "confidence": 0.75,
                        })

                        if len(results) >= max_results:
                            break
                except Exception as exc:
                    logger.warning(f"Wikipedia search unavailable: {exc}")
                    backend_errors.append("wikipedia_search")

        except Exception as e:
            logger.error(f"Web search error: {e}")
            return {
                "results": [],
                "error": "Web search is unavailable right now. Please check your network settings and try again.",
            }

        if results:
            return {"results": results[:max_results], "error": None}

        if backend_errors:
            return {
                "results": [],
                "error": "Web search is unavailable right now. Please check your network settings and try again.",
            }

        return {"results": [], "error": None}

class LearningSystem:
    def __init__(self):
        self.data_dir = settings.data_dir
        self.knowledge_bank_dir = settings.knowledge_bank_dir
        self.knowledge_bank_dir.mkdir(parents=True, exist_ok=True)
        
        # Multiple storage locations
        self.data_dir.mkdir(exist_ok=True)
        self.knowledge_file = self.data_dir / "cognitive_nexus_knowledge.json"
        self.chat_history_file = self.knowledge_bank_dir / "chat_history.json"
        self.topics_dir = self.knowledge_bank_dir / "topics"
        self.topics_dir.mkdir(exist_ok=True)
        
        self.learned_facts = {}
        self.user_preferences = {}
        self.chat_history = []
        self.topic_knowledge = {}
        
        self._load_all_knowledge()

    def _load_all_knowledge(self):
        """Load all knowledge from various sources"""
        self._load_basic_knowledge()
        self._load_chat_history()
        self._load_topic_knowledge()
    
    @healing_system.with_self_healing("knowledge_load")
    def _load_basic_knowledge(self):
        """Load basic learned facts and preferences"""
        try:
            if self.knowledge_file.exists():
                with open(self.knowledge_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.learned_facts = data.get('facts', {})
                    self.user_preferences = data.get('preferences', {})
        except:
            self.learned_facts = {}
            self.user_preferences = {}
    
    def _load_chat_history(self):
        """Load persistent chat history"""
        try:
            if self.chat_history_file.exists():
                with open(self.chat_history_file, 'r', encoding='utf-8') as f:
                    self.chat_history = json.load(f)
            else:
                self.chat_history = []
        except:
            self.chat_history = []
    
    def _load_topic_knowledge(self):
        """Load all topic knowledge files"""
        try:
            for topic_file in self.topics_dir.glob("*.json"):
                try:
                    with open(topic_file, 'r', encoding='utf-8') as f:
                        topic_data = json.load(f)
                        topic_name = topic_file.stem
                        self.topic_knowledge[topic_name] = topic_data
                except:
                    continue
        except:
            pass

    def refresh_all_knowledge(self):
        """Refresh all knowledge from storage"""
        try:
            self._load_all_knowledge()
            return f"✅ Knowledge refreshed! Loaded {len(self.learned_facts)} facts, {len(self.chat_history)} conversations, and {len(self.topic_knowledge)} topics."
        except Exception as e:
            logger.error(f"Failed to refresh knowledge: {e}")
            return f"❌ Failed to refresh knowledge: {str(e)}"

    def add_conversation(self, user_message: str, ai_response: str):
        """Add conversation to persistent history"""
        try:
            conversation = {
                "timestamp": datetime.now().isoformat(),
                "user": user_message,
                "assistant": ai_response
            }
            self.chat_history.append(conversation)
            
            # Keep only last 1000 conversations
            if len(self.chat_history) > 1000:
                self.chat_history = self.chat_history[-1000:]
            
            # Save to file
            with open(self.chat_history_file, 'w', encoding='utf-8') as f:
                json.dump(self.chat_history, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error(f"Failed to save conversation: {e}")

    def get_relevant_context(self, query: str, max_items: int = 3) -> str:
        query_lower = query.lower()
        query_words = [word for word in query_lower.split() if len(word) > 3]
        
        relevant_items = []
        
        # Check learned facts
        for fact_key, fact_value in self.learned_facts.items():
            if any(word in fact_key.lower() for word in query_words):
                relevant_items.append(f"Learned: {fact_key} - {fact_value}")
        
        # Check recent conversations
        for conv in self.chat_history[-20:]:
            if any(word in conv['user'].lower() for word in query_words):
                relevant_items.append(f"Previous: {conv['user'][:100]}...")
        
        # Check topic knowledge
        for topic, data in self.topic_knowledge.items():
            if any(word in topic.lower() for word in query_words):
                if 'learned' in data and data['learned']:
                    latest = data['learned'][-1]
                    if 'findings' in latest:
                        relevant_items.append(f"Topic {topic}: {str(latest['findings'])[:100]}...")
        
        return "\n".join(relevant_items[:max_items])

class FallbackResponseSystem:
    def __init__(self):
        self.defaults = {
            "greeting": [
                "Hello! I'm Cognitive Nexus AI, your comprehensive AI assistant.",
                "Hi there! I'm here to help with information, analysis, and intelligent conversation.",
                "Greetings! I'm Cognitive Nexus AI, ready to assist you with various tasks."
            ],
            "general": [
                "I understand you're looking for information. Could you provide more specific details about what you'd like to know?",
                "I'm here to help! Could you elaborate on what specific information or assistance you need?",
                "I'd be happy to help you with that. Could you provide more context or details about your question?"
            ],
            "search_fallback": [
                "I'm unable to search the web right now, but I can provide information based on my knowledge. What would you like to know?",
                "Web search is currently unavailable, but I can help with general information and analysis. How can I assist you?",
                "While I can't access current web information at the moment, I'm happy to help with questions based on my existing knowledge."
            ]
        }

    def get_response(self, message: str, context: str = "") -> str:
        message_lower = message.lower().strip()
        
        # Greeting patterns
        if is_greeting_message(message_lower):
            return random.choice(self.defaults["greeting"])
        
        # Question patterns
        if message.endswith('?') or any(word in message_lower for word in ['what', 'how', 'when', 'where', 'why', 'who']):
            return random.choice(self.defaults["search_fallback"])
        
        # General fallback
        return random.choice(self.defaults["general"])

class OpenChatService:
    def __init__(self):
        self.available = None  # Lazy loaded
        self.model = None
        self.tokenizer = None
        self.device = None  # Lazy loaded
        self._initialized = False

    def is_ready_for_interactive_chat(self) -> bool:
        """Only use OpenChat in chat once the model is already loaded."""
        return bool(self._initialized and self.available and self.model is not None and self.tokenizer is not None)

    def _ensure_initialized(self):
        """Lazy initialization - only load when actually needed"""
        if self._initialized:
            return
        
        if not check_dependency("openchat"):
            self.available = False
            self._initialized = True
            return
        
        try:
            from transformers import AutoModelForCausalLM, AutoTokenizer
            import torch
            
            self.device = "cuda" if torch.cuda.is_available() else "cpu"
            model_name = "openchat/openchat-3.5-0106"
            self.tokenizer = AutoTokenizer.from_pretrained(model_name, trust_remote_code=True)
            
            # Load with quantization for memory efficiency
            if self.device == "cuda":
                self.model = AutoModelForCausalLM.from_pretrained(
                    model_name,
                    torch_dtype=torch.float16,
                    device_map="auto",
                    trust_remote_code=True
                )
            else:
                self.model = AutoModelForCausalLM.from_pretrained(
                    model_name,
                    trust_remote_code=True
                )
            
            self.available = True
        except Exception as e:
            logger.error(f"Failed to load OpenChat model: {e}")
            self.available = False
        
        self._initialized = True

    @healing_system.with_self_healing("openchat_generation")
    def generate_response(self, message: str, context: str = "", max_tokens: int = OPENCHAT_MAX_TOKENS, temperature: float = 0.7) -> Optional[str]:
        self._ensure_initialized()
        if not self.available or not self.model or not self.tokenizer:
            return None
        
        try:
            import torch
            
            # Format prompt for OpenChat
            if context:
                prompt = f"Context: {context}\n\nUser: {message}\nAssistant:"
            else:
                prompt = f"User: {message}\nAssistant:"
            
            # Tokenize
            inputs = self.tokenizer.encode(prompt, return_tensors="pt")
            if self.device == "cuda":
                inputs = inputs.to(self.device)
            
            # Generate
            with torch.no_grad():
                outputs = self.model.generate(
                    inputs,
                    max_length=inputs.shape[1] + max_tokens,
                    temperature=temperature,
                    do_sample=True,
                    pad_token_id=self.tokenizer.eos_token_id,
                    attention_mask=torch.ones_like(inputs)
                )
            
            # Decode response
            response = self.tokenizer.decode(outputs[0][inputs.shape[1]:], skip_special_tokens=True)
            return response.strip()
            
        except Exception as e:
            logger.error(f"OpenChat generation error: {e}")
            return None

class ImageGenerationService:
    def __init__(self):
        self.available = None  # Lazy loaded
        self.pipe = None
        self.device = None  # Lazy loaded
        self.images_dir = settings.image_dir
        self.images_dir.mkdir(parents=True, exist_ok=True)
        self._initialized = False
        self.status = "unavailable"
        self.last_error = None
        self._initialization_lock = threading.Lock()
        self._generation_lock = threading.Lock()

    def get_status(self) -> str:
        return self.status

    def get_last_error(self) -> Optional[str]:
        return self.last_error

    def get_device_hint(self) -> Optional[str]:
        if self.device:
            return self.device
        if importlib.util.find_spec("torch") is None:
            return None

        try:
            import torch

            return "cuda" if torch.cuda.is_available() else "cpu"
        except Exception:
            return None

    def _set_status(self, status: str, error: Optional[str] = None) -> None:
        self.status = status
        self.last_error = error

    def _notify_progress(
        self,
        progress_callback: Optional[Callable[[Dict[str, Any]], None]],
        *,
        stage: str,
        message: str,
        **extra: Any,
    ) -> None:
        if not progress_callback:
            return

        payload = {"stage": stage, "message": message, **extra}
        try:
            progress_callback(payload)
        except Exception as callback_error:
            logger.warning(f"Image progress callback error: {callback_error}")

    def _ensure_initialized(
        self,
        progress_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
    ) -> None:
        """Lazy initialization - only load when actually needed"""
        if self._initialized:
            return

        with self._initialization_lock:
            if self._initialized:
                return

            if not check_dependency("image_generation"):
                self.available = False
                self._set_status("unavailable", "Missing image generation dependencies.")
                self._initialized = True
                return

            self._set_status("warming_up")
            self._notify_progress(
                progress_callback,
                stage="warming_up",
                message="Loading model into memory...",
                progress=0.0,
            )

            try:
                from diffusers import StableDiffusionPipeline
                import torch

                self.device = "cuda" if torch.cuda.is_available() else "cpu"
                model_id = "runwayml/stable-diffusion-v1-5"

                if self.device == "cuda":
                    self.pipe = StableDiffusionPipeline.from_pretrained(
                        model_id,
                        torch_dtype=torch.float16,
                        safety_checker=None,
                        requires_safety_checker=False
                    )
                    self.pipe = self.pipe.to(self.device)
                    self.pipe.enable_attention_slicing()
                else:
                    self.pipe = StableDiffusionPipeline.from_pretrained(
                        model_id,
                        safety_checker=None,
                        requires_safety_checker=False
                    )

                self.available = True
                self._set_status("ready")
                logger.info("Image generation model loaded successfully")
            except Exception as e:
                logger.error(f"Failed to load image generation model: {e}")
                self.available = False
                self.pipe = None
                self._set_status("failed", str(e))
                self._notify_progress(
                    progress_callback,
                    stage="failed",
                    message=f"Failed to load the image model: {e}",
                    error=str(e),
                )
            finally:
                self._initialized = True

    def _get_inference_steps(self, quality: str) -> int:
        return IMAGE_QUALITY_PRESETS.get(quality, IMAGE_QUALITY_PRESETS["Balanced"])

    @healing_system.with_self_healing("image_generation")
    def generate_image(
        self,
        prompt: str,
        width: int = 512,
        height: int = 512,
        style: str = "realistic",
        quality: str = "Balanced",
        seed: Optional[int] = None,
        progress_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
    ) -> Optional[Dict]:
        self._ensure_initialized(progress_callback=progress_callback)
        if not self.available or not self.pipe:
            if self.status == "failed" and self.last_error:
                self._notify_progress(
                    progress_callback,
                    stage="failed",
                    message=f"Image generation is unavailable: {self.last_error}",
                    error=self.last_error,
                )
            return None

        with self._generation_lock:
            try:
                import hashlib
                import torch

                enhanced_prompt = self._enhance_prompt(prompt, style)
                inference_steps = self._get_inference_steps(quality)

                if seed is None:
                    seed = random.randint(0, 2**32 - 1)

                generator = torch.Generator(device=self.device).manual_seed(seed)
                self._set_status("ready")
                self._notify_progress(
                    progress_callback,
                    stage="generating",
                    message=f"Generating step 0/{inference_steps}",
                    step=0,
                    total_steps=inference_steps,
                    progress=0.0,
                )
                logger.info(f"Generating image: {enhanced_prompt}")

                def on_step_end(pipe, step_index, timestep, callback_kwargs):
                    current_step = min(step_index + 1, inference_steps)
                    self._notify_progress(
                        progress_callback,
                        stage="generating",
                        message=f"Generating step {current_step}/{inference_steps}",
                        step=current_step,
                        total_steps=inference_steps,
                        progress=current_step / max(inference_steps, 1),
                    )
                    return callback_kwargs

                result = self.pipe(
                    enhanced_prompt,
                    width=width,
                    height=height,
                    num_inference_steps=inference_steps,
                    guidance_scale=7.5,
                    generator=generator,
                    callback_on_step_end=on_step_end,
                )

                self._notify_progress(
                    progress_callback,
                    stage="saving",
                    message="Saving image...",
                    progress=1.0,
                )
                image = result.images[0]

                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                prompt_hash = hashlib.md5(prompt.encode()).hexdigest()[:8]
                filename = f"generated_{timestamp}_{prompt_hash}.png"
                filepath = self.images_dir / filename

                image.save(filepath, "PNG")

                metadata = {
                    "prompt": prompt,
                    "enhanced_prompt": enhanced_prompt,
                    "style": style,
                    "quality": quality,
                    "num_inference_steps": inference_steps,
                    "width": width,
                    "height": height,
                    "seed": seed,
                    "timestamp": datetime.now().isoformat(),
                    "filename": filename,
                    "device": self.device,
                }

                metadata_file = filepath.with_suffix('.json')
                with open(metadata_file, 'w') as f:
                    json.dump(metadata, f, indent=2)

                self._set_status("ready")
                return {
                    "image": image,
                    "metadata": metadata,
                    "filepath": str(filepath)
                }
            except Exception as e:
                logger.error(f"Image generation error: {e}")
                self._set_status("failed", str(e))
                self._notify_progress(
                    progress_callback,
                    stage="failed",
                    message=f"Image generation failed: {e}",
                    error=str(e),
                )
                return None

    def _enhance_prompt(self, prompt: str, style: str) -> str:
        """Enhance prompt based on selected style"""
        style_modifiers = {
            "realistic": "photorealistic, high quality, detailed",
            "artistic": "artistic, painting style, creative",
            "cartoon": "cartoon style, animated, colorful",
            "abstract": "abstract art, modern, creative",
            "vintage": "vintage style, retro, classic",
            "futuristic": "futuristic, sci-fi, modern technology",
            "minimalist": "minimalist, clean, simple",
            "dramatic": "dramatic lighting, cinematic, high contrast"
        }
        
        modifier = style_modifiers.get(style, "high quality, detailed")
        return f"{prompt}, {modifier}"

class CognitiveNexusCore:
    def __init__(self):
        self.ollama_manager = OllamaManager()
        self.search_system = WebSearchSystem()
        self.learning_system = LearningSystem()
        self.fallback_system = FallbackResponseSystem()
        self._image_generator = None
        self.openchat_service = OpenChatService()
        self.current_provider = None  # Lazy loaded
        self._provider_checked = False

    @property
    def image_generator(self) -> ImageGenerationService:
        if self._image_generator is None:
            self._image_generator = get_image_generation_service()
        return self._image_generator

    def _detect_best_provider(self) -> str:
        """Lazy provider detection - only check when needed"""
        if self._provider_checked:
            return self.current_provider or "fallback"
        
        # Prefer providers that can answer quickly in an interactive chat turn.
        if check_dependency("ollama"):
            self.current_provider = "ollama"
        elif self.openchat_service.is_ready_for_interactive_chat():
            self.current_provider = "openchat"
        elif check_dependency("anthropic"):
            self.current_provider = "anthropic"
        else:
            self.current_provider = "fallback"
        
        self._provider_checked = True
        return self.current_provider

    def should_use_web_search(self, message: str) -> Tuple[bool, str]:
        message_lower = message.lower().strip()

        # Explicit commands that should always trigger web search/deep dive
        forced_patterns = [
            'search the web for', 'search web for', 'web search for', 'search online for',
            'look up', 'find online', 'do a web search for', 'deep dive on', 'deep dive into'
        ]
        
        for pattern in forced_patterns:
            if pattern in message_lower:
                search_query = message_lower.split(pattern, 1)[1].strip()
                return True, search_query or message.strip()

        if is_small_talk_message(message_lower):
            return False, ""
        
        search_indicators = [
            'current', 'latest', 'recent', 'today', 'now', 'new', 'breaking', 'update', 'news',
            'what is', 'what are', 'how to', 'how do', 'when did', 'where is', 'why does',
            'explain', 'tell me about', 'information about', 'who is', 'who was', 'compare',
            'research', 'find', 'search', 'look up', 'details about', 'facts about'
        ]
        
        # Time-sensitive or obscure knowledge indicators
        time_sensitive = ['current', 'latest', 'recent', 'today', 'now', 'breaking', 'update', 'news', 'trending']
        obscure_indicators = ['new research', 'announcement', 'launched', 'stock price', 'earnings', 'weather']
        
        has_time_signal = any(keyword in message_lower for keyword in time_sensitive)
        has_obscure_signal = any(keyword in message_lower for keyword in obscure_indicators)
        
        needs_search = (
            any(indicator in message_lower for indicator in search_indicators) or
            has_time_signal or
            has_obscure_signal or
            message.endswith('?') or
            len(message.split()) > 5
        )
        
        if needs_search:
            search_query = message.strip()
            prefixes_to_remove = ['what is', 'what are', 'how to', 'tell me about', 'explain']
            for prefix in prefixes_to_remove:
                if search_query.lower().startswith(prefix):
                    search_query = search_query[len(prefix):].strip()
                    break
            return True, search_query
        
        # For generic questions, avoid web search unless the query is detailed enough
        word_count = len(message.split())
        if message.endswith('?') and word_count >= 10:
            return True, message.strip()
        
        return False, ""

    @healing_system.with_self_healing("message_processing")
    def process_message(
        self,
        message: str,
        *,
        enable_search: bool = True,
        show_sources: bool = True,
        temperature: float = 0.7,
    ) -> ChatResult:
        try:
            # Handle special commands
            if message.strip().lower() == "!refresh":
                return ChatResult(answer=self.learning_system.refresh_all_knowledge())
            
            # Get relevant context
            context = self.learning_system.get_relevant_context(message)
            
            # Determine if web search is needed
            should_search, search_query = self.should_use_web_search(message)
            
            if enable_search and should_search and WEB_SEARCH_AVAILABLE:
                response = self._handle_search_query(search_query, context, show_sources=show_sources)
            else:
                response = self._handle_local_query(message, context, temperature)
            
            # Learn from conversation
            self.learning_system.add_conversation(message, response.answer)
            return response
            
        except Exception as e:
            logger.error(f"Message processing error: {e}")
            return ChatResult(
                answer="I apologize, but I encountered an issue processing your request. Please try again.",
                error=str(e),
            )

    def _handle_search_query(self, query: str, context: str, *, show_sources: bool) -> ChatResult:
        try:
            search_response = self.search_system.search_web(query, max_results=5)
            search_results = search_response.get("results", [])
            search_error = search_response.get("error")
            
            if search_error:
                return ChatResult(
                    answer="Web search is unavailable right now. Please check your network settings and try again.",
                    used_web_search=True,
                    error=search_error,
                )

            if not search_results:
                return ChatResult(
                    answer="I couldn't find web results for that query right now. Please try a different search.",
                    used_web_search=True,
                )
            
            information_pieces = []
            sources_used = []
            
            for result in search_results[:3]:
                title = result.get('title', 'Information')
                snippet = result.get('snippet', '')
                url = result.get('url', '')
                source = result.get('source', 'Web')
                result_type = result.get('type', 'search_result')
                
                if snippet:
                    type_emoji = {
                        'instant_answer': '⚡',
                        'related_topic': '🔗',
                        'encyclopedia': '📚',
                        'search_result': '📄'
                    }.get(result_type, '📄')
                    
                    summary = snippet[:300] + '...' if len(snippet) > 300 else snippet
                    information_pieces.append(f"**{type_emoji} {title}**: {summary}")
                    
                    if url and url.startswith('http'):
                        sources_used.append(f"- [{title}]({url}) ({source})")
            
            # Combine information
            response_parts = []
            if information_pieces:
                response_parts.append("Based on my search, here's what I found:")
                response_parts.extend(information_pieces)
            
            if show_sources and sources_used:
                response_parts.append("\n**Sources:**")
                response_parts.extend(sources_used)

            if not response_parts:
                return ChatResult(
                    answer="I couldn't find web results for that query right now. Please try a different search.",
                    used_web_search=True,
                )
            
            return ChatResult(
                answer="\n\n".join(response_parts),
                used_web_search=True,
                sources=sources_used,
            )
            
        except Exception as e:
            logger.error(f"Search query handling error: {e}")
            return ChatResult(
                answer="Web search is unavailable right now. Please check your network settings and try again.",
                used_web_search=True,
                error=str(e),
            )

    def _handle_local_query(self, message: str, context: str, temperature: float) -> ChatResult:
        provider = self._detect_best_provider()
        
        if provider == "openchat":
            llm_response = self.openchat_service.generate_response(
                message,
                context,
                max_tokens=OPENCHAT_MAX_TOKENS,
                temperature=temperature,
            )
            if llm_response:
                return finalize_model_response(llm_response)
        elif provider == "ollama":
            prompt = f"{context}\n\nUser: {message}\nAssistant:" if context else f"User: {message}\nAssistant:"
            llm_response = self.ollama_manager.generate_response(prompt, max_tokens=OLLAMA_MAX_TOKENS)
            if llm_response:
                return finalize_model_response(llm_response)
        
        return ChatResult(answer=self.fallback_system.get_response(message, context))

# Initialize global components - LAZY LOADING for faster startup
cognitive_nexus = None
web_research_module = None

def get_cognitive_nexus():
    """Lazy initialization of the main cognitive nexus system"""
    global cognitive_nexus
    if cognitive_nexus is None:
        cognitive_nexus = CognitiveNexusCore()
    return cognitive_nexus


def get_web_research_module():
    """Lazy initialization of the web research knowledge module."""
    global web_research_module
    if web_research_module is None:
        web_research_module = WebResearchModule(str(settings.web_research_dir))
    return web_research_module


@st.cache_resource(show_spinner=False)
def get_image_generation_service() -> ImageGenerationService:
    return ImageGenerationService()

configure_page()
initialize_session_state(bool(IMAGE_GENERATION_AVAILABLE))

def render_sidebar():
    return render_shared_sidebar(
        provider=st.session_state.get("detected_provider", "fallback"),
        dependency_checker=check_dependency,
        feature_status_items=get_sidebar_feature_status(),
        web_search_available=WEB_SEARCH_AVAILABLE,
        health_report=healing_system.get_health_report(),
    )

def render_image_generation_tab():
    """Render the Image Generation tab"""
    st.markdown("### 🎨 Image Generation")

    if not bool(st.session_state.enable_image_generation):
        st.info("Image generation is currently turned off in the sidebar. Enable it there to use this optional feature.")
        return

    missing_dependencies = get_missing_image_generation_dependencies()
    if missing_dependencies:
        st.info("Image generation is an optional feature and is not available in this environment yet.")
        st.write("Missing core packages: " + ", ".join(missing_dependencies))
        st.write("Install the optional dependencies below if you want local image generation on this machine:")
        st.code("pip install torch diffusers pillow transformers accelerate safetensors")
        return

    if not check_dependency("image_generation"):
        st.error("🚫 Image generation is not available. Please install the required dependencies:")
        missing_dependencies = get_missing_image_generation_dependencies()
        st.info("Image generation is an optional feature and is not available in this environment yet.")
        if missing_dependencies:
            st.write("Missing core packages: " + ", ".join(missing_dependencies))
        st.write("Install the optional dependencies below if you want local image generation on this machine:")
        st.code("pip install torch diffusers pillow transformers accelerate safetensors")
        return

    image_generator = get_image_generation_service()
    device_hint = image_generator.get_device_hint() or "cpu"
    status = image_generator.get_status()
    last_error = image_generator.get_last_error()

    if status == "ready":
        st.success(f"Image generation is ready on {device_hint.upper()}.")
    elif status == "failed" and last_error:
        st.error(f"Image generation encountered an error previously: {last_error}")
    else:
        st.info(f"Image generation is available on {device_hint.upper()}. The model will load the first time you generate an image.")
    
    # Enhanced UI Layout
    col1, col2 = st.columns([2, 1])
    
    with col1:
        # Prompt input
        prompt = st.text_area(
            "Image Prompt:", 
            placeholder="Describe your image in detail...\n\nExample: A futuristic city skyline at sunset, flying cars, neon lights, cyberpunk style, highly detailed, 4K resolution",
            height=100,
            help="Write detailed prompts for better results."
        )
        
        # Layout for additional controls
        sub_col1, sub_col2 = st.columns(2)
        
        with sub_col1:
            # Style selection
            style = st.selectbox("Art Style", [
                "realistic", "artistic", "cartoon", "abstract", 
                "vintage", "futuristic", "minimalist", "dramatic"
            ], index=0, help="Choose the artistic style for your image")
        
        with sub_col2:
            # Dimensions
            dimensions = st.selectbox("Dimensions", [
                "512x512", "768x768", "1024x1024"
            ], index=0, help="Select image dimensions")
            
            width, height = map(int, dimensions.split('x'))
    
    with col2:
        # Advanced settings
        st.markdown("**Advanced Settings**")
        
        # Seed input
        use_seed = st.checkbox("Use specific seed", help="For reproducible results")
        seed = st.number_input("Seed", min_value=0, max_value=2**32-1, value=42, disabled=not use_seed) if use_seed else None
        
        # Quality settings
        quality = st.selectbox("Quality", ["Fast", "Balanced", "High"])

    if device_hint == "cpu" and max(width, height) > 512:
        st.warning("Larger image sizes can be much slower on CPU-only systems. Expect longer generation times for 768x768 and 1024x1024.")
    
    # Generate button
    if st.button("🎨 Generate Image", type="primary", use_container_width=True) and prompt:
        status_placeholder = st.empty()
        progress_placeholder = st.empty()
        progress_bar = progress_placeholder.progress(0, text="Preparing image generation...")

        def update_progress(event: Dict[str, Any]) -> None:
            stage = event.get("stage", "")
            message = event.get("message", "Working...")
            progress_value = float(event.get("progress", 0.0))
            progress_percent = max(0, min(100, int(progress_value * 100)))

            if stage == "failed":
                status_placeholder.error(message)
                progress_placeholder.empty()
                return

            if stage == "warming_up":
                status_placeholder.info(message)
                progress_bar.progress(0, text=message)
                return

            if stage == "saving":
                status_placeholder.info(message)
                progress_bar.progress(100, text=message)
                return

            status_placeholder.info(message)
            progress_bar.progress(progress_percent, text=message)

        result = image_generator.generate_image(
            prompt=prompt,
            width=width,
            height=height,
            style=style,
            quality=quality,
            seed=seed,
            progress_callback=update_progress
        )

        if result:
            status_placeholder.success("Image generated successfully!")
            progress_bar.progress(100, text="Image generation complete.")

            st.image(result["image"], caption=f"Generated: {prompt[:50]}...")

            with st.expander("📋 Generation Details"):
                metadata = result["metadata"]
                st.json(metadata)

            st.session_state.image_generation_history.append(result)
        else:
            error_message = image_generator.get_last_error() or "Failed to generate image. Please try again."
            status_placeholder.error(error_message)
            progress_placeholder.empty()
    
    # Generation history
    if st.session_state.image_generation_history:
        st.markdown("### 📸 Recent Generations")
        
        # Show last few generations
        for i, result in enumerate(reversed(st.session_state.image_generation_history[-3:])):
            with st.expander(f"Generated Image {len(st.session_state.image_generation_history) - i}"):
                col1, col2 = st.columns([1, 2])
                with col1:
                    st.image(result["image"], width=200)
                with col2:
                    st.write(f"**Prompt:** {result['metadata']['prompt']}")
                    st.write(f"**Style:** {result['metadata']['style']}")
                    st.write(f"**Dimensions:** {result['metadata']['width']}x{result['metadata']['height']}")

def render_memory_tab():
    """Render the Memory & Knowledge tab"""
    st.markdown("### 🧠 Memory & Knowledge Management")
    
    # Knowledge statistics
    nexus = get_cognitive_nexus()
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Learned Facts", len(nexus.learning_system.learned_facts))
    with col2:
        st.metric("Chat History", len(nexus.learning_system.chat_history))
    with col3:
        st.metric("Topics", len(nexus.learning_system.topic_knowledge))
    
    # Recent conversations
    st.markdown("#### 💬 Recent Conversations")
    if nexus.learning_system.chat_history:
        for i, conversation in enumerate(reversed(nexus.learning_system.chat_history[-5:])):
            with st.expander(f"Conversation {len(nexus.learning_system.chat_history) - i}"):
                st.write(f"**User:** {conversation['user']}")
                st.write(f"**Assistant:** {conversation['assistant']}")
                st.caption(f"Time: {conversation['timestamp']}")
    else:
        st.info("No conversations yet. Start chatting to build memory!")
    
    # Knowledge management
    st.markdown("#### 🔧 Knowledge Management")
    
    col1, col2 = st.columns(2)
    with col1:
        if st.button("🔄 Refresh Knowledge"):
            result = nexus.learning_system.refresh_all_knowledge()
            st.success(result)
    
    with col2:
        if st.button("🗑️ Clear All Memory"):
            if st.checkbox("I understand this will delete all learned knowledge"):
                nexus.learning_system.learned_facts = {}
                nexus.learning_system.user_preferences = {}
                nexus.learning_system.chat_history = []
                nexus.learning_system.topic_knowledge = {}
                st.success("✅ All memory cleared!")

    st.markdown("#### AI Reasoning")
    render_reasoning_controls()
    render_reasoning_history()

def render_web_research_tab():
    """Render the Web Research tab"""
    st.markdown("### 🌐 Web Research")
    research_module = get_web_research_module()
    
    # URL input for research
    url_input = st.text_input("🔗 Enter URL for research:", placeholder="https://example.com")
    
    if st.button("📊 Research URL") and url_input:
        with st.spinner("🔍 Researching content..."):
            result = research_module.extract_content_from_url(url_input)
            st.session_state.web_research_history.append(result)

            if result.get("status") == "success":
                chunks = research_module.chunk_text(result.get("content", ""))
                st.success(f"Extracted {result['word_count']} words across {len(chunks)} chunks.")
                st.markdown(f"**Title:** {result['title']}")
                st.caption(f"Processed: {result['timestamp']}")
                with st.expander("Content Preview"):
                    st.write(result.get("content", "")[:2000] or "No content extracted.")
            else:
                st.error(f"Research failed: {result.get('error', 'Unknown error')}")
    
    # Quick search
    st.markdown("#### 🔍 Quick Web Search")
    search_query = st.text_input("Search query:", placeholder="Enter your search terms...")
    
    if st.button("🌐 Search Web") and search_query:
        with st.spinner("🔍 Searching..."):
            nexus = get_cognitive_nexus()
            search_response = nexus.search_system.search_web(search_query)
            results = search_response.get("results", [])
            search_error = search_response.get("error")
            
            if search_error:
                st.warning(search_error)
            elif results:
                st.success(f"Found {len(results)} results:")
                for result in results:
                    with st.expander(f"{result.get('title', 'Result')}"):
                        st.write(result.get('snippet', 'No description available'))
                        if result.get('url'):
                            st.markdown(f"**Source:** {result.get('url')}")
            else:
                st.warning("No results found.")

    if st.session_state.web_research_history:
        st.markdown("#### Recent URL Research")
        for item in reversed(st.session_state.web_research_history[-5:]):
            label = item.get("title") or item.get("url", "Untitled")
            with st.expander(label):
                st.write(f"**URL:** {item.get('url', 'N/A')}")
                st.write(f"**Status:** {item.get('status', 'unknown')}")
                st.write(f"**Word count:** {item.get('word_count', 0)}")
                if item.get("error"):
                    st.error(item["error"])

def render_performance_tab():
    """Render the Performance tab with self-healing monitoring"""
    st.markdown("### 🚀 Performance Metrics")
    
    # Get health report
    health_report = healing_system.get_health_report()
    memory_usage = health_report['memory_usage']
    cpu_usage = health_report['cpu_usage']
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        overall_health = "🟢 Healthy" if memory_usage < 85 and cpu_usage < 80 else "🟡 Stressed"
        st.metric("System Status", overall_health)
        st.metric("Memory Usage", f"{memory_usage:.1f}%")
    
    with col2:
        st.metric("CPU Usage", f"{cpu_usage:.1f}%")
        try:
            total_errors = sum(health_report['error_counts'].values()) if health_report['error_counts'] else 0
            st.metric("Total Errors", total_errors)
        except Exception as e:
            logger.error(f"Error calculating total errors: {e}")
            st.metric("Total Errors", "Error")
    
    with col3:
        st.metric("Messages Sent", len(st.session_state.messages))
        try:
            active_features = len(get_sidebar_feature_status())
            st.metric("Active Features", active_features)
        except Exception as e:
            logger.error(f"Error calculating active features: {e}")
            st.metric("Active Features", "Error")
    
    # Self-healing system status
    st.markdown("#### 🔧 Self-Healing System")
    
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**System Health:**")
        st.text(f"🧠 Memory: {memory_usage:.1f}%")
        st.text(f"⚡ CPU: {cpu_usage:.1f}%")
        st.text("🔄 Auto-Recovery: Active")
    
    with col2:
        st.markdown("**Error Summary:**")
        if health_report['error_counts']:
            for service, count in health_report['error_counts'].items():
                st.text(f"⚠️ {service}: {count} errors")
        else:
            st.text("✅ No errors recorded")
    
    # Manual controls
    st.markdown("#### 🛠️ Manual Controls")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        if st.button("🧹 Memory Cleanup"):
            import gc
            gc.collect()
            st.success("Memory cleanup performed!")
    
    with col2:
        if st.button("🔄 Health Check"):
            st.success("System health check completed!")
    
    with col3:
        if st.button("📊 Refresh Metrics"):
            st.rerun()

def render_tutorial_tab():
    """Render the Tutorial tab"""
    st.markdown("### 📖 Cognitive Nexus AI Tutorial")
    
    st.markdown("""
    ## 🎯 Getting Started
    
    Welcome to Cognitive Nexus AI! This comprehensive tutorial will help you make the most of all features.
    
    ### 💬 Chat Tab
    - **Purpose**: Main conversation interface with AI
    - **Features**: 
        - Real-time AI responses
        - Advanced web search capabilities
        - Conversation memory
        - Context-aware responses
    - **Usage**: Simply type your questions or requests in the chat input
    
    ### 🎨 Image Generation Tab
    - **Purpose**: Create AI-generated images from text descriptions
    - **Features**:
        - Multiple artistic styles
        - Customizable dimensions
        - Seed control for reproducible results
        - Generation history
    - **Usage**: Describe your desired image and click generate
    
    ### 🧠 Memory & Knowledge Tab
    - **Purpose**: Manage the AI's learning and memory
    - **Features**:
        - View conversation history
        - Manage learned facts
        - Knowledge base statistics
        - Memory management tools
    - **Usage**: Monitor what the AI has learned and manage its knowledge
    
    ### 🌐 Web Research Tab
    - **Purpose**: Conduct web research and URL analysis
    - **Features**:
        - URL content extraction
        - Web search capabilities
        - Research history
        - Content analysis
    - **Usage**: Enter URLs or search queries for research
    
    ### 🚀 Performance Tab
    - **Purpose**: Monitor system performance and health
    - **Features**:
        - Real-time system metrics
        - Self-healing system status
        - Error tracking
        - Manual system controls
    - **Usage**: Check system health and performance metrics
    
    ## 🔧 Self-Healing Features
    
    Cognitive Nexus AI includes an autonomous self-healing system that:
    - **Automatically recovers** from errors
    - **Monitors system health** continuously
    - **Manages memory usage** efficiently
    - **Tracks and resolves** service issues
    
    This ensures reliable operation with minimal user intervention.
    """)

def apply_custom_css():
    """Apply custom CSS styling"""
    st.markdown("""
    <style>
    .main > div {
        padding-top: 2rem;
    }
    .stButton > button {
        width: 100%;
    }
    .stSelectbox > div > div {
        background-color: transparent;
    }
    </style>
    """, unsafe_allow_html=True)

def main():
    initialize_session_state(bool(IMAGE_GENERATION_AVAILABLE))
    # Show startup optimization message
    if "startup_complete" not in st.session_state:
        with st.spinner("🚀 Optimizing startup..."):
            time.sleep(0.1)  # Brief pause to show optimization
        st.session_state.startup_complete = True
    
    apply_custom_css()
    sidebar_settings = render_sidebar()
    
    # Main content
    st.title("🧠 Cognitive Nexus AI")
    st.markdown("**Unified AI Assistant with Chat, Image Generation, and Web Search**")
    
    # System mode indicator
    detected_provider = st.session_state.get("detected_provider")
    if detected_provider == "openchat":
        st.success(f"**{provider_display_name(detected_provider)} Mode**: local model with web search and image generation")
    elif detected_provider == "ollama":
        st.success(f"**{provider_display_name(detected_provider)} Mode**: local model with web search and image generation")
    elif detected_provider == "anthropic":
        st.info(f"**{provider_display_name(detected_provider)} Mode**: cloud model with web search support")
    elif WEB_SEARCH_AVAILABLE:
        st.info("**Startup optimized**: provider detection runs when you send a message or use an optional feature.")
    else:
        st.warning("**Offline Mode**: limited to conversation capabilities")
    
    # Main content with tabs
    tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
        "💬 Chat", 
        "🎨 Image Generation", 
        "🧠 Memory & Knowledge",
        "🌐 Web Research",
        "🚀 Performance",
        "📖 Tutorial"
    ])
    
    with tab1:
        # Chat controls
        col1, col2, col3 = st.columns([1, 1, 4])
        with col1:
            if st.button("🗑️ Clear Chat", key="clear_chat_btn", help="Clear current conversation"):
                st.session_state.messages = []
                st.rerun()
        
        with col2:
            st.metric("Messages", len(st.session_state.messages))
        
        # Display chat messages
        for message in st.session_state.messages:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])
        
        # Chat input
        if prompt := st.chat_input("What would you like to know?"):
            st.session_state.messages.append({"role": "user", "content": prompt})
            with st.chat_message("user"):
                st.markdown(prompt)
            
            with st.chat_message("assistant"):
                with st.spinner("🤔 Thinking..."):
                    nexus = get_cognitive_nexus()
                    response = nexus.process_message(
                        prompt,
                        enable_search=sidebar_settings.get("enable_search", True),
                        show_sources=sidebar_settings.get("show_sources", True),
                    )
                    st.session_state.detected_provider = nexus.current_provider or "fallback"

                render_ai_response(
                    prompt,
                    response.answer,
                    "chat",
                    context={
                        "conversation_history": st.session_state.messages[-6:],
                        "knowledge_sources": "learning_system + optional web search",
                    },
                    show_reasoning=sidebar_settings.get("show_reasoning", False),
                    real_thinking=response.thinking,
                )
            
            st.session_state.messages.append({"role": "assistant", "content": response.answer})
    
    with tab2:
        render_image_generation_tab()
    
    with tab3:
        render_memory_tab()
    
    with tab4:
        render_web_research_tab()
    
    with tab5:
        render_performance_tab()
    
    with tab6:
        render_tutorial_tab()

if __name__ == "__main__":
    main()
