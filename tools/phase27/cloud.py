"""Build a private Docker context with the local verified exports. Never publish this archive."""
import shutil
import sys
import tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/"infrastructure/phase16"))
import run

def main():
    destination=Path.home()/"SIQ-private-deploy"
    destination.mkdir(mode=0o700,exist_ok=False)
    meta=run.preflight()
    with tempfile.TemporaryDirectory() as temp:
        folder=Path(temp)
        ctx=folder/"build"
        run.stage(ctx,meta,False)
        run.copy(ROOT/"backend/online.py",ctx/"source/backend/online.py")
        for name in ["models.joblib","manifest.json","example.json","expected.json","batch_queues.json","monitoring_v1.json","team_review.json"]:
            run.copy(run.LOCAL/name,folder/"artifacts"/name)
        run.copy(ROOT/"machine_learning/evaluation/secom_phase6_explanations.json",folder/"evaluation/secom_phase6_explanations.json")
        for name in ["Caddyfile","compose.yaml"]:
            run.copy(HERE/name,folder/name)
        (folder/"python.env").write_text("PYTHON_VERSION="+meta["software"]["python"]+"\n",encoding="ascii")
        print(shutil.make_archive(str(destination/"private"),"gztar",folder))

if __name__=="__main__":
    main()
