# Reads FPL screenshots in test/screens (kept out of the repository) with the on-phone reader in Chrome and compares with the known squads in cases.json.
import json,sys,time,subprocess,os
from playwright.sync_api import sync_playwright
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); T=R+'/test/screens'; cases=json.load(open(T+'/cases.json')) if os.path.exists(T+'/cases.json') else sys.exit('Add screenshots and cases.json to test/screens first'); only=sys.argv[1:]
srv=subprocess.Popen(['python3','-m','http.server','8301','-d',R+'/app'],stdout=-3,stderr=-3); time.sleep(1); bad=0
try:
  with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome'); x=b.new_context(viewport=dict(width=390,height=844),is_mobile=True,has_touch=True,service_workers='block'); x.add_init_script("try{localStorage.setItem('fe-intro','1')}catch{}"); pg=x.new_page(); er=[]; pg.on('pageerror',lambda e:er.append(str(e))); pg.goto('http://localhost:8301/'); pg.wait_for_selector('text=Captain options')
    if os.environ.get('SLOW'): x.new_cdp_session(pg).send('Emulation.setCPUThrottlingRate',{'rate':float(os.environ['SLOW'])})
    for c in cases:
        if only and not any(o in c['files'][0] for o in only): continue
        pg.evaluate("importer('sq')"); t=time.time(); pg.set_input_files('#shots',[T+'/'+f for f in c['files']])
        try: pg.wait_for_selector('.panel h2:has-text("Check your squad"), #imst .warn',timeout=120000)
        except Exception: pass
        s=time.time()-t; g=pg.evaluate("({ids:IM.ids.filter(Boolean).map(i=>P(i).n+'/'+T(P(i).t).s),unsure:Object.values(IM.unsure),miss:IM.miss||[],bank:IM.bank??null,ft:IM.ft??null,buy:Object.fromEntries(Object.entries(IM.buy||{}).map(([i,v])=>[P(i).n,v])),L:IM.L&&{xi:IM.L.xi.map(i=>P(i).n),bench:IM.L.bench.map(i=>P(i).n),cap:P(IM.L.cap).n,vc:P(IM.L.vc).n}})")
        want=set(c['squad']); got=set(g['ids']); ok=got==want and all(k not in c or (g['L'] or {}).get(k)==c[k] for k in('bench','cap','vc')) and all(k not in c or g[k]==c[k] for k in('bank','ft','buy')); bad+=not ok
        print('PASS' if ok else 'FAIL',c['files'],f"{len(got&want)}/{len(want)} in {s:.1f}s",'' if ok else dict(missing=sorted(want-got),wrong=sorted(got-want),L=g['L'],bank=g['bank'],ft=g['ft'],buy=g['buy']),'unsure',g['unsure'],'missed',g['miss'])
    print('page errors',er); b.close()
finally: srv.terminate()
sys.exit(bad>0)
