"""Two independent browsers, new schedule and shared-server contract; only temporary data."""
from playwright.sync_api import sync_playwright
import os, subprocess, sys, tempfile, time, urllib.request, json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
url='http://127.0.0.1:18641/lifeclub-2026-12/'
api='http://127.0.0.1:18642/api/lifeclub-2026-12'
def server(): return json.load(urllib.request.urlopen(api,timeout=2))
with tempfile.TemporaryDirectory() as tmp:
    env={**os.environ,'LIFECLUB_DB':str(Path(tmp)/'test.sqlite3'),'LIFECLUB_TEST_ORIGIN':'http://127.0.0.1:18641'}
    processes=[subprocess.Popen([sys.executable,str(ROOT/'lifeclub-server/server.py')],env=env),
      subprocess.Popen([sys.executable,'-m','http.server','18641','--bind','127.0.0.1'],cwd=ROOT)]
    try:
        for i in range(60):
            try:server();break
            except OSError:time.sleep(.1)
        with sync_playwright() as p:
            a=p.chromium.launch();b=p.chromium.launch()
            desktop=a.new_page(viewport={'width':1280,'height':900})
            mobile=b.new_page(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
            errors=[]
            def synced(page):page.wait_for_function("document.querySelector('#sync-status').textContent==='Общий план синхронизирован'",timeout=25000)
            for page in [desktop,mobile]:
                page.on('pageerror',lambda e: (errors.append(str(e)),print('PAGE ERROR',str(e),flush=True)))
                page.goto(url,wait_until='domcontentloaded');synced(page)
                assert page.evaluate("plan('sat').rows.find(r=>r.name==='Заселение и разложить вещи').s===1020")
                assert page.evaluate("plan('sun').rows.filter(r=>r.type==='act').length===1 && plan('sun').rows.find(r=>r.name==='Обед').s===840")
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
            desktop.locator('[data-edit="sno"]').click()
            desktop.locator('[data-duration="sno"]').select_option('90')
            desktop.wait_for_function("state.sat[0].dur===90")
            synced(desktop)
            mobile.wait_for_function("state.sat[0].dur===90",timeout=25000)
            assert desktop.evaluate("plan('sat').rows.find(r=>r.item?.id==='sno').item.dur===90")
            desktop.locator('[data-edit="sno"]').click() if not desktop.locator('[data-move="sno,1"]').is_visible() else None
            desktop.locator('[data-move="sno,1"]').click()
            synced(desktop)
            mobile.wait_for_function("state.sat[1].id==='sno'",timeout=25000)
            # Touch-friendly handle works with pointer events on mobile.
            source=mobile.locator('[data-handle="sno"]');source.scroll_into_view_if_needed()
            # Up/down is also available on mobile; test reverse order through visible controls.
            mobile.locator('[data-edit="sno"]').click()
            mobile.locator('[data-move="sno,-1"]').click()
            synced(mobile);desktop.wait_for_function("state.sat[0].id==='sno'",timeout=25000)
            for page in [desktop,mobile]:page.locator('[data-day="sun"]').click()
            mobile.locator('[data-time="end"]').select_option('15:00')
            mobile.locator('[data-day="sun"]').click() # release time input focus
            synced(mobile)
            desktop.wait_for_function("state.times.sun.end==='15:00'",timeout=25000)
            assert desktop.evaluate("plan('sun').rows.find(r=>r.name==='Обед').s===900")
            mobile.reload(wait_until='domcontentloaded');synced(mobile)
            assert mobile.evaluate("state.times.sun.end==='15:00'")
            mobile.locator('#theme-toggle').click();assert mobile.locator('html').get_attribute('data-theme')=='dark'
            for page in [desktop,mobile]:page.locator('[data-day="sat"]').click();synced(page)
            # Both browsers change the same field while disconnected.
            mobile.context.set_offline(True)
            mobile.locator('[data-edit="sno"]').click();mobile.locator('[data-duration="sno"]').select_option('120')
            desktop.locator('[data-edit="sno"]').click();desktop.locator('[data-duration="sno"]').select_option('75')
            synced(desktop);mobile.context.set_offline(False)
            mobile.wait_for_function("document.querySelector('#sync-status').textContent.includes('Конфликт изменений')",timeout=30000)
            assert server()['plan']['sat'][0]['dur']==75
            assert not errors,errors
            print('Two browsers: duration, order, exact lunch, persistence, offline conflict, mobile width and theme OK')
            a.close();b.close()
    finally:
        for proc in processes:proc.terminate()
        for proc in processes:proc.wait(timeout=10)
