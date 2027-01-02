"""What top managers own, captain, buy and sell, and what well-known creators say they will do next.
Source: the open `data` branch of github.com/alihaidar2/fantasyplstats (MIT licence). Counts only: it names no ordinary manager, and nor do we.
Teams are public only after a deadline, so the counts are always from the last finished deadline. Creators' plans come from their podcasts and can change."""
import json, glob, os, re
D=os.environ.get('FE_DATA','/home/claude/data')
WHO={'fpl-general':'FPL General','tom-freeman':'Tom Freeman','fpl-harry':'FPL Harry','fpl-chai':'FPL Chai','pras':'Pras','lateriser':'Lateriser','zophar':'Zophar',"ltfpl-andy":"Let's Talk FPL (Andy)",'fpl-focal':'FPL Focal','fpl-raptor':'FPL Raptor'}
def newest(pattern,upto):
    r=[(int(m[1]),f) for f in glob.glob(f'{D}/fplstats/{pattern}') for m in [re.search(r'gw(\d+)\.json$',f)] if m and int(m[1])<=upto]; return max(r) if r else (None,None)
def load_top(next_gw,ids,season='2026-27'):
    """Returns (summary for the app, {player id: [owned, captained] x three groups, bought, sold, points multiplier averaged over the top 1,000 (100 = all start him)}) or (None, {}) if the source is missing, old or looks wrong."""
    try:
        gw,f=newest(f'top-managers/{season}/gw*.json',next_gw-1)
        if gw is None or gw<next_gw-3: return None,{}
        z=json.load(open(f)); ix={k:n for n,k in enumerate(z['fields'])}; G={g['id']:g for g in z['groups']}; a,b=G['top1000'],G['proven']
        if a['teams']<500 or b['teams']<80: return None,{}
        pct=lambda v,n:round(100*(v or 0)/n,1) if n else 0
        R={}
        def put(i,k,v):
            if i in ids: R.setdefault(i,[0]*9)[k]=v
        for k,g in ((0,a),(2,b)):
            for r in g['players']: put(r[ix['id']],k,pct(r[ix['owned']],g['teams'])); put(r[ix['id']],k+1,pct(r[ix['captained']],g['teams']))
        for r in a['players']: put(r[ix['id']],6,pct(r[ix['bought']],a.get('movers') or a['teams'])); put(r[ix['id']],7,pct(r[ix['sold']],a.get('movers') or a['teams']))
        if {'started','tripled'}<=set(ix):
            for r in a['players']: put(r[ix['id']],8,pct((r[ix['started']] or 0)+(r[ix['captained']] or 0)+(r[ix['tripled']] or 0),a['teams']))
        tot=sum(v[0] for v in R.values()); cap=sum(v[1] for v in R.values())
        if not(1350<=tot<=1510 and 85<=cap<=101): print('top managers: totals look wrong',tot,cap); return None,{}
        S=dict(gw=gw,at=z['capturedAt'],n=[a['teams'],b['teams'],0],chips={k:pct(v,a['teams']) for k,v in a['chips'].items()}); calls=[]
        # creators and other well-known managers, whose squads are public
        kg,kf=newest(f'deadlines/{season}/gw*.json',next_gw)
        if kf:
            m=(json.load(open(kf)).get('managers') or {})
            if m.get('gameweek')==gw and (m.get('managers') or 0)>=15:
                q={k:n for n,k in enumerate(m['fields'])}; S['n'][2]=m['managers']
                for r in m['rows']: put(r[q['id']],4,pct(r[q['owned']],m['managers'])); put(r[q['id']],5,pct(r[q['captained']],m['managers']))
        cg,cf=newest(f'creator-calls/{season}/gw*.json',next_gw)
        if cg==next_gw:
            for c in json.load(open(cf))['calls']:
                n=WHO.get(c['creatorId']); g=lambda l:[x['id'] for x in l or [] if x.get('id') in ids]; one=lambda x:x['id'] if x and x.get('id') in ids else None
                if n and (c.get('transfersOut') or c.get('transfersIn') or c.get('captain') or c.get('chip') not in (None,'none')): calls.append(dict(who=n,at=c['episode']['published'],final=c['status']=='final',out=g(c['transfersOut']),**{'in':g(c['transfersIn'])},cap=one(c.get('captain')),chip=None if c.get('chip') in (None,'none') else c['chip']))
        S['calls']=calls; return S,R
    except Exception as e: print('top managers: not used:',type(e).__name__,e); return None,{}
if __name__=='__main__':
    cur=json.load(open(f"{os.environ.get('FE_OUT','/home/claude/work')}/current.json")); N={e['id']:e['web_name'] for e in cur['elements']}; nx=[e['id'] for e in cur['events'] if e['is_next']][0]; S,R=load_top(nx,set(N)); print(json.dumps(S,ensure_ascii=False)[:900]); print([(N[i],v) for i,v in sorted(R.items(),key=lambda t:-t[1][0])[:10]])
