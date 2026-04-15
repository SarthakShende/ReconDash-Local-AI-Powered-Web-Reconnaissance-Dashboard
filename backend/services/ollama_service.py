"""
Ollama Service — talks to the local Ollama API.
Default model: mistral (change OLLAMA_MODEL env var to use llama3, etc.)

Ollama must be running: `ollama serve`
Pull a model first: `ollama pull mistral`
"""

import os
import json
import httpx
from utils.logger import setup_logger

logger = setup_logger("ollama_service")

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL    = os.getenv("OLLAMA_MODEL",    "mistral")
OLLAMA_TIMEOUT  = int(os.getenv("OLLAMA_TIMEOUT", "60"))

FALLBACK_MESSAGE = (
    "[Ollama unavailable] AI assessment skipped. "
    "Ensure Ollama is running: `ollama serve` and model is pulled: `ollama pull mistral`."
)


async def ask_ollama(prompt: str) -> str:
    """
    Send a prompt to the local Ollama API and return the response text.
    Falls back gracefully if Ollama is not running.
    """
    payload = {
        "model":  OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.3,   # Low temp for factual/security context
            "num_predict": 300,
        },
    }

    try:
        async with httpx.AsyncClient(timeout=OLLAMA_TIMEOUT) as client:
            logger.info(f"Sending prompt to Ollama ({OLLAMA_MODEL})...")
            response = await client.post(
                f"{OLLAMA_BASE_URL}/api/generate",
                json=payload,
            )
            response.raise_for_status()
            data = response.json()
            answer = data.get("response", "").strip()
            logger.info(f"Ollama responded: {len(answer)} chars")
            return answer if answer else "[Ollama returned empty response]"

    except httpx.ConnectError:
        logger.warning("Ollama not reachable at localhost:11434 — is `ollama serve` running?")
        return FALLBACK_MESSAGE

    except httpx.TimeoutException:
        logger.warning(f"Ollama request timed out after {OLLAMA_TIMEOUT}s")
        return "[Ollama timed out] Try a smaller model or increase OLLAMA_TIMEOUT."

    except Exception as e:
        logger.error(f"Unexpected Ollama error: {e}")
        return f"[Ollama error] {str(e)}"


async def list_models() -> list:
    """Return list of locally available Ollama models."""
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.get(f"{OLLAMA_BASE_URL}/api/tags")
            r.raise_for_status()
            return [m["name"] for m in r.json().get("models", [])]
    except Exception:
        return []
