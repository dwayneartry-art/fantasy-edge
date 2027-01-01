import sys,time
from playwright.sync_api import sync_playwright
B='http://localhost:8123/'; O='/tmp/shots/'; import os; os.makedirs(O,exist_ok=True)
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome'); c=b.new_context(viewport=dict(width=390,height=844),device_scale_factor=1.5,is_mobile=True,has_touch=True,color_scheme=os.environ.get('CS','light'),timezone_id='Asia/Seoul',locale='en-GB'); c.add_init_script("try{localStorage.setItem('fe-intro','1')}catch{}"); pg=c.new_page(); errs=[]
    pg.on('console',lambda m:m.type=='error' and 'fonts' not in m.text and 'api/status' not in m.text and errs.append(m.text)); pg.on('pageerror',lambda e:errs.append('PAGE '+str(e)))
    t=time.time(); pg.goto(B,wait_until='domcontentloaded'); pg.wait_for_selector('text=Captain options',timeout=20000); print('first data',round(time.time()-t,2)); pg.screenshot(path=O+'home0.png')
    pg.click('text=Try a sample squad'); t=time.time(); pg.wait_for_selector('text=Do these in the FPL app',timeout=30000); print('advice',round(time.time()-t,2)); pg.wait_for_timeout(1800); pg.screenshot(path=O+'home1.png',full_page=True)
    for h,w in [('team','Weak spots'),('discover','players'),('discover-curve','Curveball Picks'),('discover-trends','Running hot'),('discover-mins','90-Minute Club'),('discover-roles','Role changes'),('discover-prices','Likely to rise'),('discover-template','Against the template'),('planner-transfers','Week by week'),('planner-hits','Beats rolling'),('planner-chips','Wildcard now or later'),('planner-wildcard','Save this draft'),('planner-fixtures','Fixture ticker'),('planner-rotation','Pairs that'),('coach','Ask the Coach'),('teams','Clubs'),('matches','matches'),('record','How accurate'),('prefs','Preferences'),('data','Where the numbers'),('install','home screen'),('rival','Compare with a rival'),('compare','Compare players')]:
        pg.evaluate(f"location.hash='{h}'"); 
        try: pg.wait_for_selector(f'main >> text={w}',timeout=30000)
        except Exception as e: print('MISSING',h,w)
        pg.wait_for_timeout(500); pg.screenshot(path=O+h+'.png',full_page=True); ov=pg.evaluate("document.documentElement.scrollWidth-390"); 
        if ov>0: print('OVERFLOW',h,ov,pg.evaluate("[...document.querySelectorAll('main *')].filter(e=>e.getBoundingClientRect().right>391&&!e.closest('.scroll,.scrollx,.seg')).slice(0,4).map(e=>e.className+' '+e.textContent.slice(0,40))"))
    print('errors',errs[:8]); b.close()
