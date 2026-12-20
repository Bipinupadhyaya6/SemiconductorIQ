"""Phase 16 local launcher. Run from your trusted SemiconductorIQ checkout."""
import argparse
from hashlib import sha256
from importlib import metadata
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from verify import verify, validate

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
WORK = HERE / ".work"
ML = Path("machine_learning/secom_api")
LOCAL = ROOT / ML / "local"
UI = Path("frontend/quality-console/src")
ASSETS = ("400Regular.woff 700Bold.woff OFL.txt SpaceGrotesk-OFL.txt charts.js chip.svg client.js "
          "console.js motion.js journal.js session.js analytics.js replay.js assistant.js upload.js history.js admin.js access.css icons.js index.html main.js processor.webp space-400Regular.woff "
          "space-700Bold.woff style.css").split()
PACKAGES = {"numpy": "numpy", "sklearn": "scikit-learn", "pandas": "pandas", "joblib": "joblib"}
PROJECT = "semiconductoriq-phase16"


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def preflight():
    needed = [ROOT / UI / n for n in ASSETS]
    needed += [ROOT / "backend" / n for n in ("main.py", "quality_console.py", "investigate.py", "secom_team.py")]
    needed += [ROOT / "agents/secom_investigation.py", ROOT / "machine_learning/evaluation/secom_phase6_explanations.json"]
    needed += [LOCAL / n for n in ("models.joblib", "manifest.json", "example.json", "expected.json",
                                  "batch_queues.json", "monitoring_v1.json", "team_review.json")]
    missing = [str(p.relative_to(ROOT)) for p in needed if not p.is_file()]
    if missing:
        raise RuntimeError("Missing files. Check the Phase 15 branch and local exports.\n" + "\n".join(missing))
    meta = read(LOCAL / "manifest.json")
    digest = sha256((LOCAL / "models.joblib").read_bytes()).hexdigest()
    history, team = read(LOCAL / "monitoring_v1.json"), read(LOCAL / "team_review.json")
    if digest != meta["bundle_sha256"] or any(x["bundle_sha256"] != digest for x in (history, team)):
        raise RuntimeError("Model, handoff and monitoring exports must come from the same run.")
    if meta["version"] != "secom-review-v1" or meta["sensor_count"] != 590 or meta["validation_rows"] != 235:
        raise RuntimeError("Unexpected model manifest.")
    for key in ["python", *PACKAGES]:
        if not re.fullmatch(r"[0-9]+(?:[.][0-9]+){1,3}", meta["software"][key]):
            raise RuntimeError("Expected a release version in manifest.software." + key)
    print("Export versions", meta["software"], flush=True)
    return meta


def copy(source, dest):
    if source.is_symlink() or not source.is_file():
        raise RuntimeError(f"Expected a regular file at {source}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, dest)


def stage(context, meta, reports):
    src = context / "source"
    copy(HERE / "Dockerfile", context / "Dockerfile")
    copy(HERE / "probe.py", src / "probe.py")
    copy(ROOT / "backend/access.py", src / "backend/access.py")
    (src / "backend/__init__.py").touch()
    for name in ASSETS:
        copy(ROOT / UI / name, src / UI / name)
    requirements = ["fastapi>=0.115,<1", "pydantic>=2.8,<3", "uvicorn>=0.30,<1"]
    if reports:
        copy(HERE / "reports.py", src / "reports.py")
        # Only the disposable UI copy accepts the explicitly labeled offline API.
        client = src / UI / "client.js"
        original = client.read_text(encoding="utf-8")
        if "check(model.ready &&" not in original:
            raise RuntimeError("Reports mode needs the Phase 15 client. Check frontend changes.")
        client.write_text(original.replace("check(model.ready &&",
                          "check(model.reports_only === true && model.ready === false &&"), encoding="utf-8")
        page = src / UI / "index.html"
        page.write_text(page.read_text(encoding="utf-8").replace("<body>", '<body><div role="status" '
            'style="padding:10px;text-align:center;background:#c4fa51;color:#101010">'
            'Saved reports only · Inference disabled</div>'), encoding="utf-8")
        console = src / UI / "console.js"
        console.write_text(console.read_text(encoding="utf-8")
            .replace("The shared FastAPI server supplies historical results. Refresh to load the most recent saved reports.",
                     "This is a saved snapshot. Rebuild reports mode to refresh the underlying results.")
            .replace("Phase 14 API", "Saved reports"), encoding="utf-8")
    else:
        for name in ("main.py", "quality_console.py", "review_history.py", "prediction_history.py", "secom_team.py", "investigate.py", "investigate.html"):
            copy(ROOT / "backend" / name, src / "backend" / name)
        copy(ROOT / "agents/secom_investigation.py", src / "agents/secom_investigation.py")
        for name in ("__init__.py api.py batch.py model.py drift.py monitoring.py monitor_view.py "
                     "export.py explanations.py review.html").split():
            copy(ROOT / ML / name, src / ML / name)
        for name in ("backend", "machine_learning", "agents"):
            (src / name / "__init__.py").touch()
        requirements.extend(f"{pkg}=={meta['software'][k]}" for k, pkg in PACKAGES.items())
        for dist in ("scipy", "threadpoolctl"):
            version = metadata.version(dist)
            if not re.fullmatch(r"[0-9]+(?:[.][0-9]+){1,3}", version):
                raise RuntimeError(f"Expected a released {dist} version.")
            requirements.append(f"{dist}=={version}")
    (context / "requirements.txt").write_text("\n".join(requirements) + "\n", encoding="utf-8")


def snapshot():
    # Use the same trusted Python environment and the existing read-only handlers.
    sys.path.insert(0, str(ROOT))
    os.environ.pop("SECOM_OLLAMA_MODEL", None)
    os.environ["SECOM_BACKEND"] = "backend.main:app"
    from fastapi.encoders import jsonable_encoder
    from backend.quality_console import create_app
    from backend.investigate import InvestigationRequest, available_cases, report
    from machine_learning.secom_api import api, monitoring
    routes = {r.path: r.endpoint for r in create_app().routes if "GET" in getattr(r, "methods", set())}
    data = jsonable_encoder({
        "model/status": api.status(),
        "team/status": routes["/api/v1/team/status"](),
        "team/validation": routes["/api/v1/team/validation"](),
        "monitoring/validation": monitoring.validation(),
        "investigations": available_cases()
    })
    ids = validate(data["team/validation"], data["monitoring/validation"], data["investigations"])
    data["cases"] = {rid: jsonable_encoder(report(InvestigationRequest(record_id=rid))) for rid in sorted(ids)}
    data["model/status"].update(ready=False, reports_only=True)
    data["team/status"].update(shared=False, backend="saved_reports")
    data["investigations"]["ai_configured"] = False
    WORK.mkdir(exist_ok=True)
    tmp = WORK / "reports.tmp"
    tmp.write_text(json.dumps(data, allow_nan=False), encoding="utf-8")
    tmp.replace(WORK / "reports.json")


def run(*args):
    subprocess.run(["docker", *args], cwd=HERE, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["up", "check", "verify", "logs", "down", "status"])
    parser.add_argument("--reports", action="store_true", help="Serve a labeled validation snapshot without inference.")
    args = parser.parse_args()
    if args.action == "verify":
        return verify()
    if args.action == "check":
        meta = preflight()
        with TemporaryDirectory() as folder:
            stage(Path(folder), meta, args.reports)
        print("Preflight passed. Docker build has not run.")
        return
    if not shutil.which("docker"):
        raise RuntimeError("Install and open Docker Desktop with Linux containers, then reopen Git Bash.")
    base = ["compose", "-p", PROJECT, "-f", "compose.yaml"]
    if args.action != "up":
        run(*base, *{"logs": ["logs", "--tail", "100"], "status": ["ps"], "down": ["down"]}[args.action])
        return
    run("compose", "version")
    run("info", "--format", "{{.OSType}}")
    meta = preflight()
    mode = "reports" if args.reports else "full"
    compose = base + ["-f", mode + ".yaml"]
    tag = "semiconductoriq-reports:phase16" if args.reports else "semiconductoriq-console:phase16"
    python = "3.12" if args.reports else meta["software"]["python"]
    if args.reports:
        snapshot()
    run(*compose, "config", "--quiet")
    with TemporaryDirectory() as folder:
        stage(Path(folder), meta, args.reports)
        try:
            run("build", "--build-arg", "PYTHON_VERSION=" + python, "-t", tag, folder)
        except subprocess.CalledProcessError:
            if not args.reports:
                print("If the exact Python image or Linux wheels are unavailable, try "
                      "python infrastructure/phase16/run.py up --reports", file=sys.stderr)
            raise
    run(*compose, "up", "-d", "--force-recreate", "--wait", "--wait-timeout", "150")
    print("Create the first administrator inside the container, then run run.py verify. See docs/phase18-access.md.")


if __name__ == "__main__":
    try:
        main()
    except Exception as err:
        print("PHASE 16 |", str(err) or repr(err), file=sys.stderr)
        print("If the service started, inspect it with python infrastructure/phase16/run.py logs", file=sys.stderr)
        sys.exit(1)
