import requests

OLLAMA_GENERATE_URL = "http://127.0.0.1:11434/api/generate"
OLLAMA_MODEL = "llama3.2:1b"
OLLAMA_TIMEOUT_SECONDS = 60


class OllamaError(Exception):
    """Base exception for Ollama integration errors."""


class OllamaUnavailableError(OllamaError):
    """Raised when the local Ollama server cannot be reached."""


class OllamaTimeoutError(OllamaError):
    """Raised when a request to Ollama exceeds the configured timeout."""


class OllamaResponseError(OllamaError):
    """Raised when Ollama returns an error status or invalid payload."""


def ask_ollama(
    prompt: str,
    model: str = OLLAMA_MODEL,
    timeout: int = OLLAMA_TIMEOUT_SECONDS,
) -> str:
    """Send a prompt to the local Ollama server and return the generated answer."""
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
    }

    try:
        response = requests.post(
            OLLAMA_GENERATE_URL,
            json=payload,
            timeout=timeout,
        )
    except requests.exceptions.Timeout as exc:
        raise OllamaTimeoutError("Ollama request timed out.") from exc
    except requests.exceptions.ConnectionError as exc:
        raise OllamaUnavailableError("Ollama service is unavailable.") from exc
    except requests.exceptions.RequestException as exc:
        raise OllamaResponseError("Failed to communicate with Ollama.") from exc

    if response.status_code != 200:
        raise OllamaResponseError(
            f"Ollama returned an unsuccessful status code ({response.status_code})."
        )

    try:
        data = response.json()
    except ValueError as exc:
        raise OllamaResponseError("Ollama returned invalid JSON.") from exc

    answer = data.get("response") if isinstance(data, dict) else None
    if not isinstance(answer, str) or not answer.strip():
        raise OllamaResponseError("Ollama returned an empty or invalid answer.")

    return answer.strip()
