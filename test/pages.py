# Runs the app the way GitHub Pages serves it: static files under /fantasy-edge/, no server functions.
import os,shutil,json,re,subprocess,time
from playwright.sync_api import sync_playwright
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); W='/tmp/pages'; S=W+'/fantasy-edge'; shutil.rmtree(W,ignore_errors=True); shutil.copytree(R+'/app',S,ignore=shutil.ignore_patterns('_headers'))
def stamp(v): t=open(R+'/app/sw.js').read(); assert "'fe-dev'" in t; open(S+'/sw.js','w').write(t.replace("'fe-dev'",f"'fe-{v}'"))
stamp('aaa'); D=json.load(open(S+'/data.json')); own=sorted(D['players'],key=lambda p:-p['own']); c=[0]*5; t={}; pk=[]
for p in own:
    if c[p['p']]<[0,2,5,5,3][p['p']] and t.get(p['t'],0)<3: pk.append(p); c[p['p']]+=1; t[p['t']]=t.get(p['t'],0)+1
g=lambda k:[p for p in pk if p['p']==k]; o=[g(1)[0]]+g(2)[:4]+g(3)[:4]+g(4)[:2]+[g(1)[1],g(2)[4],g(3)[4],g(4)[2]]
json.dump(dict(gw=18,picks=[dict(element=p['id'],position=i+1,is_captain=i==10,is_vice_captain=i==9) for i,p in enumerate(o)],entry_history=dict(bank=4),current=[dict(event=e,event_transfers=1) for e in range(1,19)],chips=[dict(name='freehit',event=6)]),open(S+'/my-team.json','w'))
srv=subprocess.Popen(['python3','-m','http.server','8300','-d',W],stdout=-3,stderr=-3); time.sleep(1)
try:
  with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome'); x=b.new_context(viewport=dict(width=390,height=844),is_mobile=True,has_touch=True,timezone_id='Asia/Seoul',color_scheme='light'); sent=[]
    def claude(r):
        q=r.request; body=json.loads(q.post_data or '{}'); sent.append((q.headers.get('x-api-key'),q.headers.get('anthropic-dangerous-direct-browser-access'),body.get('model'))); h={'access-control-allow-origin':'*','access-control-allow-headers':'*'}
        if q.method=='OPTIONS': return r.fulfill(status=204,headers=h)
        l=body['messages'][-1]; done=isinstance(l['content'],list) and l['content'][0]['type']=='tool_result'
        r.fulfill(status=200,headers=h,content_type='application/json',body=json.dumps(dict(content=[dict(type='text',text='Tool said '+str(json.loads(l['content'][0]['content'])['projected']))] if done else [dict(type='tool_use',id='t',name='getUserSquad',input={})])))
    x.route('https://api.anthropic.com/**',claude); x.add_init_script("try{localStorage.setItem('fe-intro','1')}catch{}"); pg=x.new_page(); er=[]; pg.on('pageerror',lambda e:er.append(str(e)))
    U='http://localhost:8300/fantasy-edge/'; pg.goto(U); pg.wait_for_selector('text=Captain options'); pg.wait_for_function('!!CFG.team'); pg.click('text=Add my team'); pg.click('text=Use my FPL team'); pg.wait_for_selector('text=Your team as it was at the GW18 deadline'); print('team import: bank',pg.input_value('#ibank'),'free transfers',pg.input_value('#ift')); pg.click('[data-a=savesq]'); pg.wait_for_selector('text=Do these in the FPL app',timeout=20000); print('advice:',pg.inner_text('.hero h1'))
    pg.evaluate("location.hash='coach'"); pg.fill('#askq','asdf qwerty'); pg.click('.ask .btn'); pg.wait_for_selector('text=not sure what you'); pg.fill('#askq','Best midfielder under 7m'); pg.click('.ask .btn'); pg.wait_for_selector('text=Best midfielders up to £7.0m'); print('no key: answers, and says when it does not understand')
    pg.evaluate("location.hash='prefs'"); pg.wait_for_selector('#ckey'); pg.fill('#ckey','hello'); pg.click('form[data-f=key] .btn'); pg.wait_for_selector('text=look like a Claude key'); pg.fill('#ckey','sk-ant-test-0000000000000000000000'); pg.click('form[data-f=key] .btn'); pg.wait_for_selector('text=Remove key'); pg.evaluate("location.hash='coach'"); pg.fill('#askq','Points?'); pg.click('.ask .btn'); pg.wait_for_selector('text=Tool said',timeout=9000); print('coach with key:',pg.evaluate('UI.chat.at(-1).content'),sent[-1]); print('key left out of export:', 'sk-ant' not in pg.evaluate("JSON.stringify({s:S})"))
    m=pg.evaluate("(async()=>{const l=document.querySelector('link[rel=manifest]').href,m=await(await fetch(l)).json(),i=await Promise.all(m.icons.map(async k=>(await fetch(new URL(k.src,l))).status));return[new URL(m.start_url,l).pathname,m.display,i,(await navigator.serviceWorker.ready).scope]})()"); print('install data:',m)
    pg.goto(U+'#home'); pg.reload(); pg.wait_for_selector('text=Do these in the FPL app',timeout=20000); pg.wait_for_timeout(800); x.set_offline(True); pg.reload(); pg.wait_for_selector('text=Do these in the FPL app',timeout=20000); print('offline: works'); x.set_offline(False)
    s=open(S+'/index.html').read(); open(S+'/index.html','w').write(s.replace('>Fantasy Edge</a>','>Fantasy Edge v2</a>')); stamp('bbb'); pg.evaluate("navigator.serviceWorker.getRegistration().then(r=>r.update())"); pg.wait_for_selector('text=Fantasy Edge v2',timeout=20000); pg.wait_for_selector('text=Do these in the FPL app',timeout=20000); print('update: new version appeared by itself; squad kept:',pg.evaluate('!!S.sq&&!S.sq.demo'),'; old caches left:',[k for k in pg.evaluate('caches.keys()') if 'aaa' in k])
    print('errors',er); b.close()
finally: srv.terminate()
