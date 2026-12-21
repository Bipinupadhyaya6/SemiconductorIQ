"""Start a temporary HTTPS presentation. Ctrl+C closes both processes."""
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import uvicorn

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))


def main():
    binary=shutil.which("cloudflared")
    if not binary:
        raise SystemExit("Install cloudflared, then reopen Git Bash.")
    from backend.access import location,connect
    if not location().is_file():
        raise SystemExit("No accounts found. Use your existing Phase 24 environment.")
    with connect(location()) as db:
        if not db.execute("SELECT 1 FROM accounts WHERE active=1 AND role='admin'").fetchone():
            raise SystemExit("No active admin. Check SECOM_REVIEW_DIR.")
    from machine_learning.secom_api.api import status
    status()
    from backend.online import create_app
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        address="http://127.0.0.1:"+str(sock.getsockname()[1])
        proc=subprocess.Popen([binary,"tunnel","--url",address],stderr=subprocess.STDOUT,
                              stdout=subprocess.PIPE,text=True,encoding="utf-8",errors="replace")
        try:
            host=[]
            def log():
                for line in proc.stdout:
                    match=re.search(r"https://([a-z0-9-]+\.trycloudflare\.com)\b",line)
                    if match and not host:
                        host.append(match[1])
                    if "ERR " in line: print(line.strip(),flush=True)
            threading.Thread(target=log,daemon=True).start()
            for _ in range(600):
                if host or proc.poll() is not None: break
                time.sleep(.1)
            if not host or proc.poll() is not None:
                raise SystemExit("No temporary tunnel. Check Internet access and cloudflared configuration.")
            os.environ["SIQ_PUBLIC_HOST"]=host[0]
            server=uvicorn.Server(uvicorn.Config(create_app(),proxy_headers=False,access_log=False))
            def watch():
                while not server.started and not server.should_exit:
                    time.sleep(.1)
                if server.started:
                    print("OPEN https://"+host[0]+"/console/   |   Ctrl+C to stop",flush=True)
                proc.wait()
                server.should_exit=True
            threading.Thread(target=watch,daemon=True).start()
            server.run(sockets=[sock])
        finally:
            if proc.poll() is None:
                proc.terminate()
                try: proc.wait(timeout=5)
                except subprocess.TimeoutExpired: proc.kill();proc.wait()


if __name__=="__main__":
    main()
