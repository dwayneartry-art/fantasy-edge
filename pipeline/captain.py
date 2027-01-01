"""When should the app's captain differ from the one most managers chose? Tries 'follow the crowd unless our forecast is ahead by X'."""
import warnings; warnings.filterwarnings('ignore')
from backtest import *
if __name__=='__main__':
    from ingest import load as ld,S
    from datetime import datetime,timezone
    mc={}
    def crowd(j,s,add):
        code={e['id']:e['code'] for e in j['elements']}
        for e in j['events']:
            if e.get('most_captained'): mc[(s,e['id']+add)]=code.get(e['most_captained'])
    crowd(json.load(open(f'{OUT}/current.json')),26,off); crowd(ld([s for s in S if s[0]<datetime(2026,6,1,tzinfo=timezone.utc)][-1][1]),25,0); q0=pd.read_pickle(f'{OUT}/q0.pkl')
    odd=fit_minutes(pm,pre,range(5,39,2)); evn=fit_minutes(pm,pre,range(4,39,2)); mm25=fit_minutes(pm,pre,range(4,39))
    q=pd.concat([run(range(8,39),lambda t:odd if t%2==0 else evn,q0=q0),run(range(off+2,off+LAST+1),lambda t:mm25,q0=q0)]).reset_index(drop=True); q.to_pickle(f'{OUT}/q1.pkl')
    w=q.groupby(['t','code']).agg(x=('x','sum'),pts=('pts','sum'),name=('web_name','first'),ps=('ps','max')); R=[]
    for t in sorted(q.t.unique()):
        g=w.loc[t]; a=g.x.idxmax(); c=mc.get((26 if t>off else 25,t))
        if c not in g.index: continue
        R.append((26 if t>off else 25,t,g.x[a]-g.x[c],g.pts[a],g.pts[c],g.name[a],g.name[c]))
    R=pd.DataFrame(R,columns='s t edge ours crowd a c'.split()); print('weeks',len(R),'crowd captains',R.c.value_counts().head(5).to_dict())
    for d in (0,.25,.5,.75,1,1.25,1.5,2,9): p=np.where(R.edge>=d+1e-9 if d else True,R.ours,R.crowd); n=(R.edge>max(d,1e-9)).sum(); print(f'differ if ahead by {d:<5} differs {n:2d} weeks  points {p.mean():.2f}  (25/26 {p[R.s==25].mean():.2f}, 26/27 {p[R.s==26].mean():.2f})  gain over crowd {(p-R.crowd).mean():+.2f} ± {(p-R.crowd).std()/np.sqrt(len(R)):.2f}  worst week {(p-R.crowd).min():+.0f}')
    k=R[R.edge>1e-9]; print(k.groupby(pd.cut(k.edge,[0,.5,1,1.5,4])).apply(lambda z:pd.Series(dict(n=len(z),forecast_edge=z.edge.mean(),real_edge=(z.ours-z.crowd).mean(),won=(z.ours>z.crowd).sum(),lost=(z.ours<z.crowd).sum()))).round(2))
