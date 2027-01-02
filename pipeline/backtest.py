import sys,json,numpy as np,pandas as pd,time
from model import *
import model
pm,pre=load(); misc=fit_misc(pm); M=matches(pm); pri=priors(pm,pre); off=38+CFG['season_gap']; LAST=int(pm[pm.season=='26'].gw.max())
# only finished gameweeks count towards the record: a half-played one would be scored on half the players
try: LAST=min(LAST,max(e['id'] for e in json.load(open(f'{OUT}/current.json'))['events'] if e['finished']))
except (OSError,ValueError): pass
if __name__=='__main__':
    print(json.dumps(misc)); print(json.dumps(pri))
    # team model: tune on 2025/26, report on 2026/27
    def tl(cfg,ts):
        s=[];b=[]
        for t in ts:
            tm=fit_team(M,t,cfg,pre); m=M[M.t==t]; l=np.array([lam(tm,a,o,h) for a,o,h in zip(m.team_code,m.opp_code,m.home)]); s+=list(l-m.goals*np.log(l)); b+=list(1.4-m.goals*np.log(1.4))
        return np.mean(s),np.mean(b)
    best=None
    for hl in (10,20,40):
        for rd in (12,25,50):
            for wx in (.6,.8):
                c=dict(CFG,hl_team=hl,ridge=rd,w_xg=wx); v=tl(c,range(9,39,2))[0]
                if best is None or v<best[0]: best=(v,hl,rd,wx)
    print('team tune (25/26)',best); c=dict(CFG,hl_team=best[1],ridge=best[2],w_xg=best[3]); print('team test 26/27 loss, constant baseline',tl(c,range(off+1,off+LAST+1)))
def run(ts,trainfn,cfg=CFG,verbose=False,q0=None,odds=None):
    out=[]
    for t in ts:
        mm=trainfn(t); live=sorted(set(M[M.t==t].team_code)); ctx=context(pm,pre,M,t,mm,pri,misc,cfg,live=sorted(set(M[(M.season==('26' if t>off else '25'))].team_code)))
        cd=crowd_table(ctx['P'],predict_minutes(mm,ctx['F']).ps)
        if q0 is not None: ctx['form']=form_table(q0,t); ctx['form_w']=form_weight(q0,t); ctx['crowd']=cd; ctx['crowd_w']=crowd_weight(q0,t)
        if odds is not None: ctx['odds']=odds['26' if t>off else '25']
        fx=[(a,o,h) for a,o,h in M[M.t==t][['team_code','opp_code','home']].drop_duplicates().itertuples(index=False)]
        q=project(ctx,t,fx); q=q.merge(pm[pm.t==t][['code','opp_code','mins','start','pts','g','a','cs','dc','bonus']],left_on=['code','opp'],right_on=['code','opp_code'],how='inner')
        z=pre[pre.t==t].drop_duplicates('code').set_index('code'); q['t']=t; q['cd']=q.code.map(cd)
        for k in ('ep','own','cost','pos','web_name','chance'): q[k]=q.code.map(z[k])
        n=q.groupby('code').code.transform('size'); q['ep']=q.ep/n  # split FPL's weekly figure across a double
        H=pm[(pm.t<t)&(pm.t>=(off if t>off else 0))]; pg=H.groupby('code').agg(s=('pts','sum'),n=('pts','size')); q['ppg']=q.code.map(pg.s/pg.n).fillna(0); out.append(q)
    return pd.concat(out).reset_index(drop=True) # a clean index: picking "the best row of each week" needs one
def base_run(mm25=None):
    """Forecasts without form for both seasons, each week using only what was known before it."""
    odd=fit_minutes(pm,pre,range(5,39,2)); evn=fit_minutes(pm,pre,range(4,39,2)); mm25=mm25 or fit_minutes(pm,pre,range(4,39))
    q=pd.concat([run(range(8,39),lambda t:odd if t%2==0 else evn),run(range(off+2,off+LAST+1),lambda t:mm25)]).reset_index(drop=True); q['x0']=q.x; q['f']=np.nan
    for t in sorted(q.t.unique()): z=form_table(q,t); i=q.t==t; q.loc[i,'f']=q.code[i].map(z).fillna(0)
    return q
def score(q,name):
    r={}
    for lab,d in (('all',q),('likely starters',q[q.ps>=.6]),('top 100 by either model',q[(q.groupby('t').x.rank(ascending=False)<=100)|(q.groupby('t').ep.rank(ascending=False)<=100)])):
        r[lab]={k:dict(rmse=round(float(np.sqrt(((d[c]-d.pts)**2).mean())),3),mae=round(float((d[c]-d.pts).abs().mean()),3),rank=round(float(d.groupby('t').apply(lambda g:g[c].corr(g.pts,method='spearman')).mean()),3)) for k,c in (('model','x'),('fpl_ep','ep'),('season_avg','ppg'))}; r[lab]['n']=len(d); r[lab]['bias']=round(float((d.x-d.pts).mean()),3)
    cap={k:round(float(q.loc[q.groupby('t')[c].idxmax()].pts.mean()),2) for k,c in (('model','x'),('fpl_ep','ep'))}
    t11={k:round(float(q.sort_values(c,ascending=False).groupby('t').head(20).groupby('t').pts.mean().mean()),2) for k,c in (('model','x'),('fpl_ep','ep'),('ppg','ppg'))}
    print('==',name); print(json.dumps(r,indent=0)); print('captain',cap,'top20 mean',t11); return dict(r=r,captain=cap,top20=t11)
def calib(q,c,y,bins=(0,.05,.1,.2,.3,.4,.5,.6,.7,.8,.9,.95,1.01)):
    b=pd.cut(q[c],bins,right=False); g=pd.DataFrame(dict(p=q[c],y=y)).groupby(b,observed=True).agg(p=('p','mean'),y=('y','mean'),n=('y','size')); return g.round(3)
if __name__=='__main__':
    t0=time.time(); mm25=fit_minutes(pm,pre,range(4,39)); 
    # tuning season: cross-fit minutes on odd/even weeks so that it never sees the week it predicts
    odd=fit_minutes(pm,pre,range(5,39,2)); evn=fit_minutes(pm,pre,range(4,39,2))
    q0=base_run(mm25); q0.to_pickle(f'{OUT}/q0.pkl'); OD=load_odds()
    a=run(range(8,39,2),lambda t:odd,q0=q0,odds=OD); sa=score(a,'2025/26 (tuning season)'); score(q0[q0.t>off],'without form, for comparison')
    b=run(range(off+2,off+LAST+1),lambda t:mm25,q0=q0,odds=OD); sb=score(b,f'2026/27 GW2-{LAST} (never seen)'); print('form weight now',round(form_weight(q0,off+LAST+1),3),'crowd weight now',round(crowd_weight(q0,off+LAST+1),3),time.time()-t0)
    # does the captain our forecast prefers beat the one most managers chose?
    try:
        cur=json.load(open(f'{OUT}/current.json')); cd_={e['id']:e['code'] for e in cur['elements']}; w=b.groupby(['t','code'])[['x','pts']].sum(); z=[(w.loc[t].x.idxmax(),cd_[e['most_captained']],t) for e in cur['events'] for t in [e['id']+off] if e.get('most_captained') and t in w.index.levels[0] and t in set(b.t)]
        dif=[(w.loc[(t,a)].x-(w.loc[(t,c)].x if (t,c) in w.index else 0),w.loc[(t,a)].pts-(w.loc[(t,c)].pts if (t,c) in w.index else 0)) for a,c,t in z if a!=c]; print('captain, weeks we differ from the crowd:',len(dif),'of',len(z),'mean forecast edge',np.round(np.mean([x for x,_ in dif]),2),'mean real edge',np.round(np.mean([y for _,y in dif]),2),'better in',sum(y>0 for _,y in dif))
    except Exception as e: print('captain check skipped',e)
    for c,y in (('ps',b.start),('p60',b.mins>=60),('p90',b.mins>=90),('pcs',b.cs>0),('pdc',(b.dc>=b.pos.map(dict(GKP=999,DEF=10,MID=12,FWD=12))))): print(c); print(calib(b,c,y*1.).to_string())
    b['pg']=1-np.exp(-b.eg); b['pa']=1-np.exp(-b.ea); print(calib(b,'pg',(b.g>0)*1.).to_string()); print(calib(b,'pa',(b.a>0)*1.).to_string())
    print('sum check', b[['eg','g','ea','a','bon','bonus','pcs','cs','x','pts']].sum().round(1).to_dict()); print(b.groupby('pos')[['x','pts']].mean())
    b.to_pickle(f'{OUT}/bt26.pkl'); json.dump(dict(train=sa,test=sb),open(f'{OUT}/bt.json','w'))
