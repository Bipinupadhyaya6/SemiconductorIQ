"""Optional Playwright checks against an isolated loopback server and temporary account."""
import os
from pathlib import Path
import secrets
import socket
import sys
import tempfile
import threading
import time
import uvicorn
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))


def exercise(browser,url,pw):
    for width,height in [(360,800),(768,1024),(1440,900)]:
        page=browser.new_page(viewport={"width":width,"height":height},reduced_motion="reduce")
        errors=[]
        page.on("pageerror",lambda e: errors.append(str(e)))
        page.set_default_timeout(20000)
        def fit(name):
            if page.evaluate("document.documentElement.scrollWidth > window.innerWidth + 1"):
                raise RuntimeError(f"{name} has horizontal overflow at {width}px")
        def click(action):
            page.locator('[data-act="'+action+'"]').first.click()
        page.goto(url)
        page.fill('[name=username]',"qa")
        page.fill('[name=password]',pw)
        fit("Login")
        page.click(".loginPanel button")
        page.wait_for_selector(".hero")
        fit("Overview")
        if page.locator("header [data-act=menu]").is_visible():
            page.locator("header [data-act=menu]").click()
        click("go:analytics")
        page.wait_for_selector(".axGrid")
        fit("Analytics")
        with page.expect_download() as dl:
            click("report")
        if b"section" not in dl.value.path().read_bytes():
            raise RuntimeError("CSV did not contain the expected headers")
        page.locator("header .brand").click()
        click("go:upload")
        page.set_input_files("#upFile",str(ROOT/"docs/synthetic-20.csv"))
        page.click("#upRun")
        page.wait_for_selector("#upOutput:not([hidden])")
        fit("Upload")
        click("go:archive")
        page.click("[data-open]")
        page.wait_for_selector("#savedDetail:not([hidden])")
        fit("History")
        click("profile")
        click("admin")
        page.wait_for_selector("#admPlot")
        fit("Admin")
        click("logout")
        page.wait_for_selector(".loginPanel")
        page.close()
        if errors:
            raise RuntimeError(str(errors))
        print("PASS | Browser",width)


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp, socket.socket() as sock:
        os.environ["SECOM_REVIEW_DIR"]=tmp
        os.environ["SECOM_BACKEND"]="backend.main:app"
        from backend.quality_console import create_app
        from backend.access import create,Account,location
        app=create_app()
        pw=secrets.token_urlsafe(24)
        create(location(),Account(username="qa",password=pw,role="admin",display="QA"))
        sock.bind(("127.0.0.1",0))
        port=sock.getsockname()[1]
        server=uvicorn.Server(uvicorn.Config(app,log_level="error"))
        worker=threading.Thread(target=server.run,kwargs={"sockets":[sock]},daemon=True)
        worker.start()
        try:
            for _ in range(100):
                if server.started:break
                time.sleep(.1)
            if not server.started:raise RuntimeError("Server startup failed")
            with sync_playwright() as p:
                browser=p.chromium.launch()
                try:
                    exercise(browser,f"http://127.0.0.1:{port}/console/",pw)
                finally:
                    browser.close()
        finally:
            server.should_exit=True
            worker.join(12)
