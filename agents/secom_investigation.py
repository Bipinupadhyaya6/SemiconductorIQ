"""Retrospective evidence review. No model fitting, process controls or external API keys."""
import json
import os
import re
from http.client import HTTPConnection, HTTPException

MODEL_ENV = "SECOM_OLLAMA_MODEL"


def local_model():
    value = os.getenv(MODEL_ENV, "").strip()
    if re.fullmatch(r"[a-zA-Z0-9_./:-]{1,100}", value) and "cloud" not in value.lower():
        return value
    return None


def propose_order(model, observations, checks):
    """Send only derived, anonymous evidence to an explicitly enabled loopback service."""
    ids = [item["id"] for item in checks]
    schema = {"type": "object", "properties": {"order": {"type": "array",
              "items": {"type": "string", "enum": ids}, "minItems": len(ids),
              "maxItems": len(ids)}}, "required": ["order"], "additionalProperties": False}
    prompt = {"evidence": observations, "allowed_checks": checks, "schema": schema}
    request = {"model": model, "stream": False, "format": schema, "options": {"temperature": 0},
               "messages": [
                   {"role": "system", "content": "Prioritize the supplied human review checks by relevance to the evidence. "
                    "Consider imputation and uncertainty. Return every ID exactly once, most useful first. "
                    "Use only the supplied JSON schema."},
                   {"role": "user", "content": json.dumps(prompt, allow_nan=False)}]}
    conn = HTTPConnection("127.0.0.1", 11434, timeout=45)
    try:
        conn.request("POST", "/api/chat", body=json.dumps(request).encode(),
                     headers={"Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError("Model unavailable")
        envelope = json.loads(response.read(65536))
        answer = json.loads(envelope["message"]["content"])
        if not isinstance(answer, dict) or set(answer) != {"order"}:
            raise ValueError("Unexpected response")
        return answer["order"]
    finally:
        conn.close()


def order_checks(observations, checks, use_ai):
    if not use_ai:
        return checks, "rules", "Default order based on saved evidence."
    model = local_model()
    if not model:
        return checks, "rules_fallback", "No local model configured. Default order retained."
    by_id = {c["id"]: c for c in checks}
    try:
        chosen = propose_order(model, observations, checks)
        if not isinstance(chosen, list) or sorted(chosen) != sorted(by_id):
            raise ValueError("Incomplete or unexpected check IDs")
        return [by_id[i] for i in chosen], "ollama", "Review order suggested by " + model + "."
    except (OSError, HTTPException, ValueError, TypeError, KeyError, RecursionError):
        return checks, "rules_fallback", "Local model unavailable or its output was invalid. Default order retained."


def investigate(index, case, drift, use_ai=False):
    """Combine saved model effects with population context. Never infer physical causes."""
    signals = []
    ref = {r["sensor"]: r for r in drift["flagged"]}
    for name, result, rank in (("Classifier", case.classifier, case.classifier_rank),
                               ("Isolation Forest", case.isolation_forest, case.isolation_rank)):
        effects = []
        for item in result.top_inputs:
            flag = ref.get(item.input)
            effects.append(dict(input=item.input, contribution=item.contribution,
                                standard_error=item.mc_se, imputed=item.was_imputed,
                                drift=flag))
        signals.append(dict(model=name, score=result.score, rank=rank, background=result.background_score,
                            selected=rank <= index.reviews_per_model, effects=effects))
    checks = []

    def add(key, action, evidence):
        checks.append(dict(id=key, action=action, evidence=evidence))

    all_effects = [e for s in signals for e in s["effects"]]
    imputed = sorted({e["input"] for e in all_effects if e["imputed"]})
    flagged = sorted({e["input"] for e in all_effects if e["drift"]})
    common = sorted({e["input"] for e in signals[0]["effects"] if e["input"].startswith("sensor_")}
                    & {e["input"] for e in signals[1]["effects"]})
    if imputed:
        add("missing", "Check the collection log for missing readings before interpreting their effects.",
            "Imputed inputs in the displayed effects include " + ", ".join(imputed) + ".")
    if flagged:
        add("drift", "Compare sampling coverage and distributions with earlier production lots.",
            "These displayed inputs also crossed a population drift threshold: " + ", ".join(flagged) + ".")
    if common:
        add("common", "Compare the shared readings with passing records from comparable lots.",
            "Both models list " + ", ".join(common) + " among their six largest absolute effects.")
    if signals[0]["selected"] != signals[1]["selected"]:
        add("disagreement", "Compare the two rankings with nearby passing records and check which measurements differ.",
            f"Classifier rank {case.classifier_rank}, anomaly rank {case.isolation_rank}, review limit {index.reviews_per_model}.")
    for j, signal in enumerate(signals):
        lead = max(signal["effects"], key=lambda e: abs(e["contribution"]))
        direction = "raised" if lead["contribution"] > 0 else "lowered" if lead["contribution"] < 0 else "did not change"
        action = ("Check the sensor mapping, measurement units and calibration history for " + lead["input"] + "."
                  if lead["input"].startswith("sensor_") else
                  "Trace the engineered input " + lead["input"] + " back to its contributing readings.")
        add("classifier" if j == 0 else "anomaly", action,
            f"{lead['input']} {direction} the {signal['model']} score ({lead['contribution']:+.5f} estimated contribution).")
    ranked, mode, message = order_checks(signals, checks, use_ai)
    return dict(record_id=case.record_id, scope="historical_validation", reviewed_by=case.reviewed_by,
                records=index.records, review_limit=index.reviews_per_model, mode=mode, message=message,
                models=signals, common_inputs=common, imputed_inputs=imputed, drift_overlap=flagged,
                checks=ranked, root_cause=None, human_review_required=True,
                limitation="The models explain scores. Population drift describes a period. Neither establishes a physical cause.",
                sources=["Phase 6 saved explanations", "Phase 9 validation queues", "Phase 11 validation drift"])
