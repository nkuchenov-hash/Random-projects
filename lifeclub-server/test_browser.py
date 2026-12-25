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
            opts={'executable_path':os.environ['CHROMIUM_PATH']} if os.environ.get('CHROMIUM_PATH') else {}
            a=p.chromium.launch(**opts);b=p.chromium.launch(**opts)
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
            def edit(page,key,n,touch=False):
                row=page.locator('[data-row-key="'+key+'"] .tl-title')
                (row.tap if touch else row.click)()
                page.locator('.duration-dialog input').fill(str(n))
                page.locator('.duration-dialog button[type=submit]').click()
            edit(desktop,'sat:act:sno',90)
            synced(desktop)
            mobile.wait_for_function("state.sat[0].dur===90",timeout=25000)
            edit(mobile,'sat:checkin',45,True)
            synced(mobile)
            desktop.wait_for_function("state.durations['sat:checkin']===45",timeout=25000)
            assert desktop.evaluate("plan('sat').rows.find(r=>r.key==='sat:checkin').s===1020 && plan('sat').rows.find(r=>r.key==='sat:checkin').e===1065")
            # Real touch events via CDP: hold, drag, release.
            source=mobile.locator('[data-row-key="sat:act:sno"]')
            dest=mobile.locator('[data-row-key="sat:act:davfood"]')
            mobile.evaluate("document.querySelector('[data-row-key=\\\"sat:act:sno\\\"]').scrollIntoView({block:'center'})")
            source.scroll_into_view_if_needed()
            # Use two visible late-evening cards if the preceding activity is far from the target.
            def center(locator):
                box=locator.bounding_box()
                return {'x':box['x']+35,'y':box['y']+min(25,box['height']/2)}
            # Bring both adjacent evening cards into the viewport.
            source=mobile.locator('[data-row-key="sat:dinner"]')
            dest=mobile.locator('[data-row-key="sat:sauna"]')
            mobile.evaluate("document.querySelector('[data-row-key=\\\"sat:dinner\\\"]').scrollIntoView({block:'center'})")
            mobile.wait_for_timeout(250)
            start=center(source);end=center(dest)
            cdp=mobile.context.new_cdp_session(mobile)
            cdp.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[start]})
            mobile.wait_for_timeout(380)
            assert source.evaluate("e=>e.classList.contains('dragging')")
            for i in range(1,7):
                xy={k:start[k]+(end[k]-start[k])*i/6 for k in ('x','y')}
                cdp.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[xy]})
                mobile.wait_for_timeout(40)
            cdp.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]})
            synced(mobile);desktop.wait_for_function("plan('sat').rows.findIndex(r=>r.key==='sat:sauna')<plan('sat').rows.findIndex(r=>r.key==='sat:dinner')",timeout=25000)
            mobile.locator('[data-remove-row="sat:film"]').tap()
            synced(mobile);desktop.wait_for_function("!plan('sat').rows.some(r=>r.key==='sat:film')",timeout=25000)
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
            edit(mobile,'sat:act:sno',120,True)
            edit(desktop,'sat:act:sno',75)
            synced(desktop);mobile.context.set_offline(False)
            mobile.wait_for_function("document.querySelector('#sync-status').textContent.includes('Конфликт изменений')",timeout=30000)
            assert server()['plan']['sat'][0]['dur']==75
            assert not errors,errors
            print('Two browsers: duration, order, exact lunch, persistence, offline conflict, mobile width and theme OK')
            a.close();b.close()
    finally:
        for proc in processes:proc.terminate()
        for proc in processes:proc.wait(timeout=10)
