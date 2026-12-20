"""Cheap readiness probe. No inference, file writes or training."""
import json
from urllib.request import urlopen


def probe():
    base = "http://127.0.0.1:8000"
    for path in ("/console/", "/api/v1/team/validation", "/api/v1/monitoring/validation", "/api/v1/investigations"):
        with urlopen(base + path, timeout=5) as response:
            if path == "/console/":
                if b'main.js' not in response.read():
                    raise RuntimeError("Console not ready")
            else:
                json.load(response)


if __name__ == "__main__":
    probe()
