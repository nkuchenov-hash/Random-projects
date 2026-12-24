"""Run against the isolated local server, never the production shared plan."""
from playwright.sync_api import sync_playwright
import os, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
url='http://127.0.0.1:18641/lifeclub-2026-12/'
api='http://127.0.0.1:18642/api/lifeclub-2026-12'
with tempfile.TemporaryDirectory() as tmp:
    env={**os.environ,'LIFECLUB_DB':str(Path(tmp)/'test.sqlite3'),'LIFECLUB_TEST_ORIGIN':'http://127.0.0.1:18641'}
    processes=[subprocess.Popen([sys.executable,str(ROOT/'lifeclub-server/server.py')],env=env),
      subprocess.Popen([sys.executable,'-m','http.server','18641','--bind','127.0.0.1'],cwd=ROOT)]
    try:
        for i in range(50):
            try: urllib.request.urlopen(api,timeout=.2);break
            except OSError:time.sleep(.1)
        with sync_playwright() as p:
            a=p.chromium.launch(); b=p.chromium.launch()
            desktop=a.new_page(viewport={'width':1280,'height':900})
            mobile=b.new_page(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
            errors=[]
            for page in [desktop,mobile]:
                page.on('pageerror',lambda e: (errors.append(str(e)),print('PAGE ERROR',str(e),flush=True)))
                page.on('console',lambda msg: print('CONSOLE',msg.text,flush=True) if msg.type=='error' else None)
                page.goto(url)
                page.wait_for_function("document.querySelector('#sync-status').textContent==='Общий план синхронизирован'")
            desktop.locator('[data-add="curl"]').click()
            print('Desktop after click',desktop.evaluate("({status:document.querySelector('#sync-status').textContent, plan:state.sat, cache:localStorage.getItem('lifeclub-shared-sync-v1')})"),flush=True)
            desktop.wait_for_function("document.querySelector('#sync-status').textContent==='Общий план синхронизирован'")
            print('Server:',urllib.request.urlopen(api).read().decode(),flush=True)
            print('Mobile:',mobile.evaluate("({status:document.querySelector('#sync-status').textContent, plan:state.sat, active:document.activeElement.outerHTML.slice(0,200), cache:localStorage.getItem('lifeclub-shared-sync-v1')})"),flush=True)
            mobile.wait_for_function("document.querySelector('[data-add=\"curl\"]').textContent.includes('В плане')")
            print('Chromium A -> Chromium B: OK')
            mobile.locator('[data-day="sun"]').click()
            mobile.locator('[data-add="bowl"]').click()
            desktop.locator('[data-day="sun"]').click()
            desktop.wait_for_function("document.querySelector('[data-add=\"bowl\"]').textContent.includes('В плане')")
            print('Chromium B -> Chromium A: OK')
            mobile.reload()
            mobile.wait_for_function("document.querySelector('[data-add=\"bowl\"]').textContent.includes('В плане')")
            mobile.locator('#theme-toggle').click()
            assert mobile.locator('html').get_attribute('data-theme')=='dark'
            for page in [desktop,mobile]:
                assert page.locator('.tl-row[data-category="food"] .cat-icon').count()>0
                assert page.evaluate("document.fonts.check('16px LifeclubIcons')")
            # Two offline edits to a common duration, then reconnect.
            desktop.locator('[data-day="sat"]').click()
            mobile.locator('[data-day="sat"]').click()
            for page in [desktop,mobile]:page.wait_for_function("document.querySelector('#sync-status').textContent==='Общий план синхронизирован'")
            mobile.context.set_offline(True)
            mobile.locator('[data-adjust="curl,15"]').click()
            desktop.locator('[data-adjust="curl,-15"]').click()
            desktop.wait_for_function("document.querySelector('#sync-status').textContent==='Общий план синхронизирован'")
            mobile.context.set_offline(False)
            mobile.wait_for_function("document.querySelector('#sync-status').textContent.includes('Конфликт изменений')")
            assert 'Конфликт' in mobile.locator('#sync-status').inner_text()
            assert not errors,errors
            print('Reload, both themes, and concurrent conflicting edit: OK')
            a.close();b.close()
    finally:
        for proc in processes:proc.terminate()
        for proc in processes:proc.wait(timeout=10)
