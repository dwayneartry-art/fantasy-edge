"""Do betting odds improve the forecasts? Each past week uses only what was known before it, and the early prices, never the closing ones.
How far to lean on the odds (0: not at all, 1: completely) is judged on goals, clean sheets and, above all, player points."""
from backtest import *
def paired(a,b,i):
    """How much smaller b's squared errors are than a's, with its standard error, counting whole weeks."""
    d=((a.x-a.pts)**2-(b.x-b.pts)**2)[i].groupby(a.t[i]).agg(['sum','size']); m=d['sum'].sum()/d['size'].sum(); e=(d['sum']-m*d['size']); return m,np.sqrt((e**2).sum())/d['size'].sum()
if __name__=='__main__':
    O=load_odds(); print('matches with odds',{k:len(v)//2 for k,v in O.items()}); q0=pd.read_pickle(f'{OUT}/q0.pkl'); mm25=fit_minutes(pm,pre,range(4,39)); odd=fit_minutes(pm,pre,range(5,39,2)); evn=fit_minutes(pm,pre,range(4,39,2)); B={}
    print('\nlean  season   goals loss  clean sheets  | starters: RMSE  rank | all: RMSE | top 20  captain | gain in squared error over no odds')
    for w in (0,.25,.5,.75,1):
        model.ODDS_W=w
        for s,ts,mmf in (('25/26',range(8,39),lambda t:odd if t%2==0 else evn),('26/27',range(off+2,off+LAST+1),lambda t:mm25)):
            q=run(ts,mmf,q0=q0,odds=O); m=q.drop_duplicates(['t','code','opp']).groupby(['t','opp','home']).agg(la=('la','first'),lf=('lf','first')).reset_index(); tc=M.set_index(['t','opp_code','home']).goals; g=[tc.get((r.t,r.opp,r.home),np.nan) for r in m.itertuples()]; m['g']=[float(np.mean(v)) for v in g]
            i=q.ps>=.6; d=q[i]; r=lambda z:np.sqrt(((z.x-z.pts)**2).mean()); cs=d[(d.mins>=60)&d.pos.isin(['GKP','DEF'])]; p=(cs.pcs/cs.p60).clip(.01,.99); y=cs.cs>0; B[(w,s)]=q; gain=paired(B[(0,s)],q,i)
            print(f"{w:<5} {s}    {(m.lf-m.g*np.log(m.lf)).mean():.4f}      {-(np.log(p)*y+np.log(1-p)*~y).mean():.4f}       |          {r(d):.4f}  {d.groupby('t').apply(lambda g:g.x.corr(g.pts,method='spearman')).mean():.4f} |   {r(q):.4f}  | {q.sort_values('x',ascending=False).groupby('t').head(20).groupby('t').pts.mean().mean():.2f}   {q.loc[q.groupby('t').x.idxmax()].pts.mean():.2f}  | {gain[0]:+.4f} +- {gain[1]:.4f}")
