"""Disposable HTTP/browser regression and review captures. Requires MongoDB, Playwright and Chrome."""
import json
import os
import subprocess
import sys
import tempfile
from datetime import timedelta
from pathlib import Path
from types import ModuleType
from urllib.parse import parse_qs, urlsplit

os.environ.update(MONGO_DB='va_dashboard_followup_check', VOICE_WARM='0', DEMO_ENABLED='0')
scratch = tempfile.TemporaryDirectory(prefix='reyoz-overview-ui-')
os.environ['DATA_DIR'] = scratch.name
repo = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(repo))
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright, expect
from app.main import app
from app.models import db
from app.services import overview, tenants


artifact_root = repo.parent / 'voice-agent-review-artifacts'
artifact_root.mkdir(parents=True, exist_ok=True)
out = Path(tempfile.mkdtemp(prefix='dashboard-followup-', dir=artifact_root))
print('Review screenshots:', out, flush=True)
old_js = subprocess.check_output(['git','show','265ece1:static/admin/app.js'],cwd=repo)
old_css = subprocess.check_output(['git','show','265ece1:static/admin/app.css'],cwd=repo)
try:
    tenant, token = tenants.new_tenant('Local review', '', [], 'uk', kb_version=1)
    db.tenants.insert_one(tenant)
    now = db.now()
    # Two priority records and three normal records, spanning hours and calendar dates.
    specs = [('waiting-old',48),('active-new',24),('normal-old',336),('normal-21h',21),('normal-20h',20)]
    for key, hours in specs:
        at = now-timedelta(hours=hours)
        db.conversations.insert_one({'_id':key,'tenant_id':tenant['_id'],'channel':'chat',
          'created_at':at,'updated_at':at,'state':{'lead':{'name':key}},
          'messages':[{'role':'user','text':'Question from '+key,'at':at},
                      {'role':'agent','text':'Answer','path':'fallback' if 'old' in key else 'answer','at':at}]})
    client = TestClient(app,base_url='http://localhost:3211')
    headers={'Authorization':'Bearer '+token}
    def server_order():
        r=client.get('/api/admin/conversations',headers=headers)
        assert r.status_code == 200,r.text
        return [c['_id'] for c in r.json()['data']['conversations']]
    assert server_order()==['normal-20h','normal-21h','active-new','waiting-old','normal-old']
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=r'C:\Program Files\Google\Chrome\Application\chrome.exe')
        for phase in ('before','after'):
          for layout,width in (('desktop',1440),('mobile',390)):
            page=browser.new_page(viewport={'width':width,'height':1000},reduced_motion='reduce')
            page.add_init_script(f"localStorage.setItem('va_admin_token',{json.dumps(token)});localStorage.setItem('va_theme','light');")
            def dispatch(route):
                url=urlsplit(route.request.url)
                if url.hostname!='localhost': return route.abort()
                if phase=='before' and url.path in ('/app/app.js','/app/app.css'):
                    return route.fulfill(body=old_js if url.path.endswith('.js') else old_css,content_type='application/javascript' if url.path.endswith('.js') else 'text/css')
                if url.path=='/api/admin/handover':
                    st=parse_qs(url.query).get('status',[''])[0]
                    key='waiting-old' if st=='waiting' else 'active-new'
                    return route.fulfill(json={'success':True,'data':{'items':[{'id':'ho-'+key,'conversation_id':key,'status':st,'waiting_since':now.isoformat(),'customer':{}}]}})
                r=client.request(route.request.method,url.path+('?' + url.query if url.query else ''),headers=headers,follow_redirects=False)
                route.fulfill(status=r.status_code,body=r.content,headers={k:v for k,v in r.headers.items() if k in ('content-type','location')})
            page.route('**/*',dispatch)
            # Inbox behavior is covered by check_conversation_access_ui.py.
            for screen in ('overview','assistant'):
                page.goto('http://localhost:3211/dashboard#/'+screen)
                if screen=='overview':
                    expect(page.locator('#act-h')).to_have_text('Conversations per day')
                    if phase=='after':
                        assert page.locator('.ov-kpis .kpi:visible').count()==4
                        for label in ('Conversations','Bookings'):
                            el=page.locator('.ov-kpis .kpi').filter(has=page.locator('.kpi-top',has_text=label))
                            expect(el).to_have_css('display','none')
                        expect(page.get_by_role('group',name='What the chart shows',include_hidden=True)).to_have_css('display','none')
                        expect(page.get_by_role('button',name='Conversations',exact=True,include_hidden=True)).to_have_css('display','none')
                        page.get_by_role('button',name='Breakdown',exact=True).click()
                        expect(page.get_by_role('group',name='What the chart shows',include_hidden=True)).to_be_visible()
                        page.get_by_role('button',name='Busy times',exact=True).click()
                        expect(page.locator('#act-h')).to_have_text('Busiest hours')
                        page.get_by_role('button',name='Per day',exact=True).click()
                elif screen=='assistant':
                    expect(page.get_by_role('heading',name='Name',exact=True)).to_be_visible()
                    expect(page.get_by_role('heading',name='Identity',exact=True)).to_have_count(1 if phase=='before' else 0)
                    if phase=='after': expect(page.locator('.asst-idn-sec')).to_have_count(0)
                page.evaluate('window.scrollTo(0, 0)')
                page.screenshot(path=out/f'{phase}-{screen}-{layout}.png',full_page=True)
                print('PASS',phase,screen,layout,flush=True)
            page.close()
        browser.close()
finally:
    db._client.drop_database('va_dashboard_followup_check')
    db._client.close()
    scratch.cleanup()

