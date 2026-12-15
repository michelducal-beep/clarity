"""Optional screenshot sweep of all main views against an isolated demo."""
from pathlib import Path
import os, socket, threading, time, sys, tempfile
import uvicorn
from playwright.sync_api import sync_playwright
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"backend"))
scratch=tempfile.TemporaryDirectory()
os.environ.update(CLARITY_DB=str(Path(scratch.name)/"test.db"),DATABASE_URL="",NEWS_INTERVAL_MINUTES="0")
from main import app
folder=Path(os.environ["CLARITY_GALLERY"])
folder.mkdir(parents=True,exist_ok=True)
sock=socket.socket()
sock.bind(("127.0.0.1",0))
server=uvicorn.Server(uvicorn.Config(app,log_level="error"))
thread=threading.Thread(target=server.run,kwargs={"sockets":[sock]},daemon=True)
thread.start()
for _ in range(100):
    if server.started: break
    time.sleep(.05)
issues=[]
with sync_playwright() as pw:
    for name in os.getenv("ENGINES","chromium,webkit").split(","):
        browser=getattr(pw,name).launch(executable_path=os.getenv("CHROME") if name=="chromium" else None)
        page=browser.new_page(reduced_motion="reduce")
        page.on("pageerror",lambda e: issues.append(str(e)))
        page.goto(f"http://127.0.0.1:{sock.getsockname()[1]}/#home")
        for width in (390,320,430,1440):
            page.set_viewport_size({"width":width,"height":920 if width==1440 else 844})
            for route in ["home","ai","analysis","search","sim","impact","event0","stress","portfolio","research","notifications","knowledge","info"]:
                page.evaluate("(r)=>location.hash=r",route)
                page.locator(f'section[data-page="{route}"]').wait_for(timeout=4000)
                page.evaluate("window.scrollTo(0,0)")
                if page.evaluate("document.documentElement.scrollWidth>innerWidth"):issues.append((name,width,route))
                page.screenshot(path=str(folder/f"{name}-{width}-{route}.png"))
        browser.close()
server.should_exit=True
thread.join(5)
assert not issues, issues
