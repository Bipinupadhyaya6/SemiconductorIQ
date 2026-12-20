"""Smoke-test the local investigation service against the actual saved explanations."""
import argparse
import math
from urllib.request import urlopen
from .check_batch import call, require


def main(port=8013, use_ai=False):
    index = call(port, "investigations")
    require(len(index["cases"]) == 4, "Expected four explanations.")
    for item in index["cases"]:
        rid = item["record_id"]
        case = call(port, "explanations/" + rid)
        result = call(port, "investigations", {"record_id": rid})
        require(result["mode"] == "rules" and result["root_cause"] is None and
                result["human_review_required"] is True and result["record_id"] == rid,
                "Unexpected scope, mode or record.")
        require(len(result["models"]) == 2 and len(result["checks"]) >= 2, "Incomplete evidence.")
        for s, name in zip(result["models"], ("classifier", "isolation_forest")):
            expected = case[name]
            require(math.isclose(s["score"], expected["score"], abs_tol=1e-10), "Score mismatch.")
            require(len(s["effects"]) == 6 and s["selected"] == (s["rank"] <= result["review_limit"]),
                    "Unexpected evidence or queue selection.")
            for source, shown in zip(expected["top_inputs"], s["effects"]):
                require(source["input"] == shown["input"] and source["contribution"] == shown["contribution"],
                        "Effect mismatch.")
        print(rid, "|", result["reviewed_by"], "| Suggested checks", len(result["checks"]))
    call(port, "investigations", {"record_id": "secom-999999"}, expected=404)
    call(port, "investigations", {"record_id": "bad-id"}, expected=422)
    call(port, "investigations", {"record_id": rid, "quality_label": 1}, expected=422)
    with urlopen(f"http://127.0.0.1:{port}/investigate", timeout=10) as response:
        require(response.status == 200 and b"Case investigation" in response.read(), "Page unavailable.")
    print("PHASE 14 | Four cases, eight scores and 48 input effects verified.")
    print("Rules verified. No new training, scoring or equipment actions.")
    if use_ai:
        candidate = call(port, "investigations", {"record_id": rid, "use_ai": True})
        require(candidate["mode"] == "ollama", "AI ranking was not verified. " + candidate["message"])
        require(sorted(c["id"] for c in candidate["checks"]) == sorted(c["id"] for c in result["checks"]),
                "AI changed the set of allowed checks.")
        print("Optional AI ranking verified for", rid)
    else:
        print("Optional AI ranking was not requested.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8013)
    parser.add_argument("--ai", action="store_true")
    args = parser.parse_args()
    main(args.port, args.ai)
