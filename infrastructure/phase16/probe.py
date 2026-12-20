"""Cheap readiness probe. No inference, file writes or training."""
import json
from urllib.error import HTTPError
from urllib.request import urlopen


def probe():
    base = "http://127.0.0.1:8000"
    for path in ("/console/", "/health"):
        with urlopen(base + path, timeout=5) as response:
            if path == "/console/":
                if b'main.js' not in response.read():
                    raise RuntimeError("Console not ready")
            else:
                json.load(response)
    try:
        with urlopen(base + "/api/v1/auth/me", timeout=5):
            raise RuntimeError("Authentication required")
    except HTTPError as exc:
        if exc.code != 401:
            raise


if __name__ == "__main__":
    probe()
