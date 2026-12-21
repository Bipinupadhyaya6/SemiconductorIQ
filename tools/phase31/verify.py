"""Phase 31A. Run checks in a checkout without production data or credentials."""
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from contextlib import closing

ROOT = Path(__file__).resolve().parents[2]
PY = sys.executable
UI = ROOT / "frontend/quality-console"

def run(*cmd):
    print("+", *cmd, flush=True)
    subprocess.run(cmd, cwd=ROOT, check=True)

def recovery(tmp):
    source = tmp / "store"
    source.mkdir()
    os.environ["SECOM_REVIEW_DIR"] = str(source)
    tables = {"accounts":"accounts", "reviews":"decisions", "predictions":"batches"}
    for name, table in tables.items():
        with closing(sqlite3.connect(source / (name+".sqlite3"))) as db:
            db.execute(f"CREATE TABLE {table}(id INTEGER)")
            db.execute(f"INSERT INTO {table} VALUES (31)")
            if name == "accounts":
                db.execute("CREATE TABLE sessions(id INTEGER)")
                db.execute("INSERT INTO sessions VALUES (1)")
            db.commit()
    tool = "tools/phase25/store.py"
    run(PY, tool, "backup", str(tmp/"snapshot"))
    run(PY, tool, "restore", str(tmp/"snapshot"), "--to", str(tmp/"restored"))
    for name, table in tables.items():
        with closing(sqlite3.connect(tmp/"restored"/(name+".sqlite3"))) as db:
            if db.execute(f"SELECT id FROM {table}").fetchall() != [(31,)]:
                raise RuntimeError("Restore failed for "+table)
            if name == "accounts" and db.execute("SELECT * FROM sessions").fetchall():
                raise RuntimeError("Restore retained a session")
    print("Synthetic recovery passed",flush=True)

if __name__ == "__main__":
    with TemporaryDirectory() as temp:
        tmp = Path(temp)
        os.environ.update(SECOM_REVIEW_DIR=str(tmp/"testdb"),PYTHONUTF8="1")
        for key in ("SIQ_PUBLIC_HOST","SECOM_OLLAMA_MODEL"):
            os.environ.pop(key, None)
        for path in ("backend/online.py","backend/quality_console.py","tools/phase25/store.py"):
            compile((ROOT/path).read_bytes(),path,"exec")
        tests = sorted((UI/"tests").glob("*.mjs"))
        if not tests:
            raise SystemExit("Missing frontend tests")
        for path in sorted((UI/"src").glob("*.js")):
            run("node","--check",str(path))
        run("node","--test",*map(str,tests))
        run(PY,"-m","unittest","discover","-s","machine_learning/secom_api","-t",".","-p","test_*.py")
        run(PY,"-m","unittest","backend.test_admin","backend.test_prediction_history","backend.test_review_history","backend.test_access")
        run(PY,"infrastructure/phase16/test_packaging.py")
        recovery(tmp)
    print("Phase 31A passed. No deployment performed.")
