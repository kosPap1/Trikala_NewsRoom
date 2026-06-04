from __future__ import annotations

import subprocess
import time

import requests

from config.settings import OLLAMA_CONTAINER_NAME, OLLAMA_MODEL, OLLAMA_TAGS_URL, OLLAMA_URL


def is_ollama_running(timeout: float = 1.5) -> bool:
    try:
        return requests.get(OLLAMA_TAGS_URL, timeout=timeout).ok
    except Exception:
        return False


def start_ollama_container(container_name: str = OLLAMA_CONTAINER_NAME) -> bool:
    result = subprocess.run(
        ["docker", "start", container_name],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()
        print(f"[WARN] Ollama Docker start failed: {detail}")
        return False
    return True


def wait_for_ollama(timeout_seconds: int = 15) -> bool:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        if is_ollama_running(timeout=1.5):
            return True
        time.sleep(1)
    return False


def model_available(model: str = OLLAMA_MODEL) -> bool:
    try:
        response = requests.get(OLLAMA_TAGS_URL, timeout=5)
        response.raise_for_status()
        data = response.json()
    except Exception:
        return False

    return any(item.get("name") == model for item in data.get("models", []))


def warmup_model(model: str = OLLAMA_MODEL) -> bool:
    payload = {
        "model": model,
        "prompt": "test",
        "stream": False,
        "options": {"num_predict": 5, "temperature": 0},
    }
    try:
        response = requests.post(OLLAMA_URL, json=payload, timeout=60)
        response.raise_for_status()
    except Exception as exc:
        print(f"[WARN] Ollama warmup failed: {exc}")
        return False
    return True


def ensure_ollama_available() -> bool:
    if is_ollama_running():
        print("[OLLAMA] Already running")
    else:
        print(f"[OLLAMA] Starting Docker container: {OLLAMA_CONTAINER_NAME}")
        if not start_ollama_container():
            return False
        if not wait_for_ollama():
            print("[WARN] Ollama Docker container started, but API did not become ready")
            return False
        print("[OLLAMA] Ready")

    if not model_available():
        print(f"[WARN] Ollama model not found: {OLLAMA_MODEL}")
        return False

    return warmup_model()
