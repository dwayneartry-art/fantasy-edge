from backtest import *
from curveball import score
import warnings; warnings.filterwarnings('ignore')
odd=fit_minutes(pm,pre,range(5,39,2)); mm25=fit_minutes(pm,pre,range(4,39)); res=[]
for t in list(range(9,36))+list(range(off+5,off+17)):
    live=sorted(set(M[(M.season==('26' if t>off else '25'))].team_code)); ctx=context(pm,pre,M,t,mm25 if t>off else odd,pri,misc,live=live); q=[]
    for h in range(3):
        fx=[(a,o,k) for a,o,k in M[M.t==t+h][['team_code','opp_code','home']].drop_duplicates().itertuples(index=False)]; q.append(project(ctx,t,fx,h).assign(h=h))
    q=pd.concat(q); P=ctx['P']; d=P[['pos','cost','own','pen','ck','ep','web_name','team_code']].copy(); d['x3']=q.groupby('code').x.sum(); z=q[q.h==0].drop_duplicates('code').set_index('code'); d['ps']=z.ps; d['p60s']=z.p60s
    tm=ctx['tm']; av={c:np.mean([lam(tm,c,o,k) for o in live if o!=c for k in(0,1)]) for c in live}; f3=(q.lf/q.code.map(P.team_code).map(av)).groupby(q.code).mean(); d['fx']=f3
    H=pm[(pm.t<t)&(pm.mins>=45)].sort_values('t').groupby('code').tail(5); g=H.groupby('code')[['xg','xa','g','a']].sum(); d['xgi5']=(g.xg+g.xa).reindex(d.index).fillna(0); d['gap']=((g.xg+g.xa)-(g.g+g.a)).reindex(d.index).fillna(0)
    d=d.dropna(subset=['x3','ps']); c=score(d); d['cb']=c.total; act=pm[(pm.t>=t)&(pm.t<t+3)].groupby('code').pts.sum(); d['act']=act.reindex(d.index).fillna(0); d['t']=t
    k=d[(d.own<10)&(d.ps>=.7)]; res.append(k)
r=pd.concat(res); 
def top(c,n=5): return r.sort_values(c,ascending=False).groupby('t').head(n)
for lab,s in (('2025/26',r[r.t<44]),('2026/27',r[r.t>44])):
    base=s.act.mean(); 
    cb=s.sort_values('cb',ascending=False).groupby('t').head(5); ep=s.sort_values('ep',ascending=False).groupby('t').head(5); x=s.sort_values('x3',ascending=False).groupby('t').head(5)
    # same-price comparison: other low-owned likely starters within £0.5m in the same position and week
    m=[]; 
    for i,a in cb.iterrows(): z=s[(s.t==a.t)&(s.pos==a.pos)&((s.cost-a.cost).abs()<=.5)&(s.index!=i)]; m.append(z.act.mean() if len(z) else np.nan)
    print(lab,'weeks',s.t.nunique(),'| 3-GW points: curveball top5',round(cb.act.mean(),2),'same price/position low-owned',round(np.nanmean(m),2),'FPL ep top5',round(ep.act.mean(),2),'pure projection top5',round(x.act.mean(),2),'all low-owned starters',round(base,2),'avg cost',round(cb.cost.mean(),2),round(x.cost.mean(),2))
print(r.groupby(pd.cut(r.cb,[0,30,40,50,60,70,100])).agg(n=('act','size'),act=('act','mean'),cost=('cost','mean')).round(2))
