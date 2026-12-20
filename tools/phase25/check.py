"""Run from the project root using the existing trusted Phase 24 environment."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[2]
node=shutil.which("node")
if not node:
    raise SystemExit("Node.js is required for frontend tests.")
py=sys.executable
suite=[
 [py,"-m","unittest","discover","-s","machine_learning/secom_api","-t",".","-p","test_*.py"],
 [py,"-m","unittest","backend.test_admin","backend.test_prediction_history","backend.test_review_history","backend.test_access"],
 [node,"--test",*[str(p.relative_to(ROOT)) for p in sorted((ROOT/"frontend/quality-console/tests").glob("*.mjs"))]],
 [py,"infrastructure/phase16/test_packaging.py"],
 [py,"infrastructure/phase16/run.py","check"],
 [py,"infrastructure/phase16/run.py","check","--reports"],
 [py,"tools/phase25/workflow.py"]]
with tempfile.TemporaryDirectory() as tmp:
    env=dict(os.environ,SECOM_REVIEW_DIR=tmp,PYTHONUTF8="1",SECOM_BACKEND="backend.main:app")
    for path in sorted((ROOT/"frontend/quality-console/src").glob("*.js")):
        subprocess.run([node,"--check",str(path)],cwd=ROOT,check=True,env=env)
    for args in suite:
        print("Running",*args,flush=True)
        subprocess.run(args,cwd=ROOT,env=env,check=True)
    print("PASS | Local checks complete. Browser and Docker runtime checks are separate.")
