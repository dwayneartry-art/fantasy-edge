"""Do form, last week's points, past meetings, home/away records or droughts make the forecasts better?
Each factor is tuned on 2025/26 and judged only on 2026/27, week by week, with information known before each deadline."""
import warnings; warnings.filterwarnings('ignore')
from backtest import *
from past import load_past
past=load_past(); past=past[past.season<'2025-26']; past=past[past.mins>0]
odd=fit_minutes(pm,pre,range(5,39,2)); evn=fit_minutes(pm,pre,range(4,39,2)); mm25=fit_minutes(pm,pre,range(4,39))
A=run(range(8,39),lambda t:odd if t%2==0 else evn); B=run(range(off+2,off+LAST+1),lambda t:mm25); A['s']=0; B['s']=1; q=pd.concat([A,B]).reset_index(drop=True)
# what the model would have said about each past match, so form can be measured against expectation
ex={(c,t):x for c,t,x in zip(q.code,q.t,q.x)}
H=pm[pm.mins>0].sort_values('t'); by={c:g for c,g in H.groupby('code')}; pby={c:g for c,g in past.groupby('code')}
# clubs: goals for and against in past league meetings, and home/away strength
M25=M.copy(); tm_goals={}
P0=past.drop_duplicates(['season','fixture','home']); tg=[]
for r in P0.itertuples(): tg.append((r.team_code,r.opp_code,r.home,r.hs if r.home else r.as_,r.as_ if r.home else r.hs,r.season))
TG=pd.DataFrame(tg,columns='team opp home gf ga season'.split())
avgf=TG.groupby(['season','team']).gf.mean().rename('mf'); avga=TG.groupby(['season','team']).ga.mean().rename('ma'); lg=TG.groupby('season').gf.mean().rename('lg')
TG=TG.join(avgf,on=['season','team']).join(avga.rename_axis(['season','opp']).rename('oa'),on=['season','opp']).join(lg,on='season'); TG['exp']=TG.mf*TG.oa/TG.lg*np.where(TG.home==1,1.13,.87); TG['d']=TG.gf-TG.exp
hh=TG.groupby(['team','opp']).d.agg(['sum','count']); hh=(hh['sum']/(hh['count']+4)).to_dict()
mt=M.sort_values('t'); tb={c:g for c,g in mt.groupby('team_code')}
# model's own expected goals per match, to measure club form and home/away leanings against it
lamc={}
for t in sorted(M.t.unique()):
    if t<6: continue
    tmx=fit_team(M,t); 
    for r in M[M.t==t].itertuples():
        if r.team_code in tmx['att'] and r.opp_code in tmx['dfn']: lamc[(r.team_code,t,r.opp_code)]=lam(tmx,r.team_code,r.opp_code,r.home)
def feats(r):
    c,t,o,h=r.code,r.t,r.opp,r.home; f={}; g=by.get(c); g=g[g.t<t] if g is not None else None; z=pby.get(c)
    if g is None or not len(g): return f
    e=lambda l:[y-ex[(c,tt)] for y,tt in zip(l.pts,l.t) if (c,tt) in ex]
    for n in (1,3,5,10):
        v=e(g.tail(n)); f[f'form{n}']=np.mean(v) if v else 0
    l=g.iloc[-1]; f['haul1']=float(l.pts>=10); f['ret1']=float(l.g+l.a>0)
    ret=((g.g+g.a)>0).values[::-1]; f['drought']=float(np.argmax(ret)) if ret.any() else float(len(ret))
    f['finish']=float((g.g-g.xg).sum())/(g.mins.sum()/90+20)
    if z is not None:
        fo=z[z.opp_code==o]; n=len(fo); own=z.groupby('season').pts.mean(); d=(fo.pts-fo.season.map(own)).sum()/(n+5) if n else 0; f['h2hp']=float(d)
        f['hasp']=1.; zz=z[z.season>='2022-23']; f['finlong']=float((zz.g-zz.xg).sum())/(zz.mins.sum()/90+40)
    al=pd.concat([g[['home','pts','mins']],z[['home','pts','mins']]]) if z is not None else g[['home','pts','mins']]; al=al[al.mins>=60]
    hp,ap=al[al.home==1].pts,al[al.home==0].pts; f['venue']=((hp.sum()+2)/(len(hp)+.5)-(ap.sum()+2)/(len(ap)+.5))*(1 if h else -1)*min(len(al),60)/60/2
    f['h2ht']=hh.get((r.team_code,o),0.)*{'GKP':0,'DEF':.3,'MID':1,'FWD':1}[r.pos]; f['h2hd']=hh.get((o,r.team_code),0.)*{'GKP':1,'DEF':1,'MID':.2,'FWD':0}[r.pos]
    q_=tb[r.team_code]; q_=q_[(q_.t<t)&(q_.t>=(off if t>off else 0))]; q5=q_.tail(5); k=[(a-lamc[(r.team_code,tt,oo)],hh_) for a,tt,oo,hh_ in zip(q5.goals,q5.t,q5.opp_code,q5.home) if (r.team_code,tt,oo) in lamc]; f['teamform']=np.mean([x for x,_ in k]) if k else 0
    k=[(a-lamc[(r.team_code,tt,oo)]) for a,tt,oo,hh_ in zip(q_.goals,q_.t,q_.opp_code,q_.home) if hh_==h and (r.team_code,tt,oo) in lamc]; f['teamvenue']=sum(k)/(len(k)+4) if k else 0
    return f
q['team_code']=q.code.map(0) if False else [by[c][by[c].t==t].team_code.iloc[0] if c in by and (by[c].t==t).any() else np.nan for c,t in zip(q.code,q.t)]
d=q[(q.ps>=.6)].copy(); tc=pm.drop_duplicates(['code','t']).set_index(['code','t']).team_code; d['team_code']=[tc.get((c,t)) for c,t in zip(d.code,d.t)]; F_=pd.DataFrame([feats(r) for r in d.itertuples()],index=d.index).fillna(0); d=pd.concat([d,F_],axis=1); d['y']=d.pts-d.x
d.to_pickle(f'{OUT}/factors.pkl')
tr,te=d[d.s==0],d[d.s==1]; rm=lambda e:float(np.sqrt((e**2).mean())); print('rows',len(tr),len(te),'baseline RMSE on 2026/27',round(rm(te.y),4))
NAMES=dict(form1='Last match, against expectation',form3='Last 3',form5='Last 5',form10='Last 10',haul1='10+ points last time',ret1='Goal or assist last time',drought='Length of blank run',finish='Scoring more than chances (2 seasons)',finlong='Scoring more than chances (since 2022)',h2hp='His own record v this opponent',h2ht="Club's goals v this opponent",h2hd="Opponent's goals v this club",venue='His home/away record',teamform="Club's last 5, goals against expectation",teamvenue="Club's own home/away record")
rows=[]
for k,nm in NAMES.items():
    x=tr[k]-tr[k].mean(); b=(x*tr.y).sum()/((x**2).sum()+1e-9); se=tr.y.std()/np.sqrt((x**2).sum()+1e-9); xt=te[k]-tr[k].mean(); b2=(xt*te.y).sum()/((xt**2).sum()+1e-9); se2=te.y.std()/np.sqrt((xt**2).sum()+1e-9); rows.append((nm,round(b,3),round(b/se,1),round(b2,3),round(b2/se2,1),round(rm(te.y-b*xt)-rm(te.y),4)))
print(pd.DataFrame(rows,columns=['factor','25/26 effect','z','26/27 effect','z2','change in RMSE']).to_string(index=False))
