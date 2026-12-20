"""Check local endpoints against the exporter's saved validation example."""
import json
import math
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from .model import LOCAL

BASE = "http://127.0.0.1:8001"


def call(path, payload=None, expected=200):
    body = None if payload is None else json.dumps(payload, allow_nan=False).encode()
    request = Request(BASE + path, data=body, headers={"Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=20) as response:
            status, data = response.status, json.load(response)
    except HTTPError as e:
        status, data = e.code, None
    if status != expected:
        raise RuntimeError(f"{path}: received HTTP {status}, expected {expected}. Check the API terminal.")
    print(path, status)
    return data


def main():
    example = json.loads((LOCAL / "example.json").read_text(encoding="utf-8"))
    reference = json.loads((LOCAL / "expected.json").read_text(encoding="utf-8"))
    if call("/health")["status"] != "ok" or call("/api/v1/model/status")["sensor_count"] != 590:
        raise RuntimeError("Unexpected API service or schema.")
    output = call("/api/v1/predict", example)
    if output["record_id"] != example["record_id"] or output["review_only"] is not True:
        raise RuntimeError("Unexpected prediction response.")
    for name, value in reference.items():
        if not math.isclose(output[name], value, abs_tol=1e-10, rel_tol=1e-9):
            raise RuntimeError(f"Score mismatch: {name}. Restart the API after exporting.")
    print(output)
    for features in ([1]*589, [1]*591, [None]*590, [True]+[1]*589, ["1"]+[1]*589):
        call("/api/v1/predict", {"features": features}, expected=422)
    call("/api/v1/predict", dict(example, quality_label=1), expected=422)
    print("PHASE 8 | API verified. Both scores matched. Six invalid requests rejected.")


if __name__ == "__main__":
    main()
