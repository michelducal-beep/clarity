"""Run after npm run build, with Playwright and Chromium installed."""
import http.server, threading, functools, os
from pathlib import Path
from playwright.sync_api import sync_playwright
server=http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(http.server.SimpleHTTPRequestHandler,directory="dist"))
threading.Thread(target=server.serve_forever,daemon=True).start()
out=Path(os.getenv("SHOTS","shots"))
out.mkdir(exist_ok=True)
with sync_playwright() as p:
 b=p.webkit.launch(executable_path=os.getenv('WK')) if os.getenv('WK') else p.chromium.launch(executable_path=os.getenv('CHROMIUM'))
 errors=[]
 for width in map(int,os.getenv("WIDTHS","390,1440,320,375,430,768").split(",")):
  t=b.new_page(viewport=dict(width=width,height=844 if width<1000 else 950),service_workers="block")
  t.set_default_timeout(10000)
  t.on('pageerror',lambda e: errors.append(str(e)))
  def snap(n):
   if width in [390,1440]:t.screenshot(animations="disabled",path=out/(str(width)+'-'+n+'.png'))
   assert t.evaluate('document.documentElement.scrollWidth<=innerWidth'),(width,n)
  for n in 'home portfolio positions analysis breakdown risk correlations stress metrics events impact event0 search sim ai'.split():
   t.goto('http://127.0.0.1:'+str(server.server_port)+'/#'+n)
   t.wait_for_selector('[data-page="'+n+'"]')
   snap(n)
   if not os.getenv("BASELINE") and n in ("home","event0"):
    trigger=t.locator(".tileInfo" if n=="home" else ".exFull").first
    trigger.focus()
    trigger.press("Enter")
    dialog=t.locator("dialog.explain[open]")
    dialog.wait_for()
    snap("explain" if n=="home" else "exposure")
    if n=="event0":
     assert dialog.locator(".linkedAsset").count()==3
    else:
     dialog.locator("summary").click()
     snap("method")
     assert dialog.locator("details").get_attribute("open") is not None
    t.keyboard.press("Escape")
    dialog.wait_for(state="hidden")
    assert trigger.evaluate("el=>el===document.activeElement")
    if n=="home":
     for i in [1,2]:
      t.locator(".tileInfo").nth(i).click()
      dialog.locator("header button").click()
      dialog.wait_for(state="hidden")
   if n=='search':
    t.get_by_label('Ilość jednostek').fill('2');t.get_by_label('Ilość jednostek').evaluate('(node)=>node.scrollIntoView({block:"center"})');snap('transaction')
   if n=='sim':
    if os.getenv("BASELINE"):continue
    t.locator('.assetSelect').first.click();snap('finder');t.locator('dialog .assetSelect').filter(has_text='Bitcoin').click()
    t.get_by_text('Zmiana alokacji',exact=True).click();snap('rebalance')
    t.get_by_text('Future Lab',exact=True).first.click();snap('future')
   if n=='ai' and not os.getenv("BASELINE"):
    t.locator('.ideas button').first.click();snap('chart')
    t.locator('#prompt').fill('Co wpływa na moje inwestycje?');t.locator('#prompt').press('Enter');snap('conversation')
  t.close()
 assert not errors,errors
