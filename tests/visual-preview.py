"""Run after npm run build, with Playwright and Chromium installed."""
import http.server, threading, functools, os
from pathlib import Path
from playwright.sync_api import sync_playwright
server=http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(http.server.SimpleHTTPRequestHandler,directory="dist"))
threading.Thread(target=server.serve_forever,daemon=True).start()
out=Path(os.getenv("SHOTS","shots"))
out.mkdir(exist_ok=True)
with sync_playwright() as p:
 b=p.chromium.launch(executable_path=os.getenv("CHROMIUM"))
 t=b.new_page(viewport=dict(width=390,height=844),service_workers="block")
 errors=[]
 t.on("pageerror",lambda e: errors.append(str(e)))
 t.goto('http://127.0.0.1:'+str(server.server_port)+'/')
 t.set_default_timeout(4000)
 for width in [320,375,390,430,768,1440]:
  t.set_viewport_size(dict(width=width,height=844))
  for route in ['home','portfolio','analysis','impact','sim','ai']:
   t.goto(t.url.split('#')[0]+'#'+route)
   t.wait_for_selector('[data-page="'+route+'"]')
   t.evaluate('document.fonts.ready')
   assert t.evaluate('document.documentElement.scrollWidth<=innerWidth'),(width,route)
   if width==390:
    t.screenshot(animations='disabled',path=out/(route+'.png'))
    for el in t.locator('.horizon,.compact,.three,.story,.mix,.rating,.eventCover,.allocation,.cdock').all():
     box=el.bounding_box()
     if box:print(route,el.get_attribute('class'),*[round(x) for x in box.values()])
 if os.getenv("BASELINE"):exit()
 t.set_viewport_size(dict(width=390,height=844))
 t.get_by_text('Największa pozycja',exact=True).click()
 assert 'SPY' in t.locator('.conversation article').inner_text()
 t.get_by_text('Symulator',exact=True).last.click()
 t.locator('input[type=number]').first.fill('10000')
 t.locator('input[type=number]').first.blur()
 assert '10,000' in t.locator('.surface').inner_text()
 t.get_by_text('Wpływ',exact=True).last.click()
 t.get_by_text('Omów wydarzenie w Clarity AI').click()
 assert 'Fed' in t.locator('#prompt').input_value()
 t.locator('#prompt').press('Enter')
 assert 'Fed' in t.locator('.conversation article').inner_text()
 print('OK')
 assert not errors,errors
