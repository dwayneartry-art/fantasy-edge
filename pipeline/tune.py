from backtest import *
odd=fit_minutes(pm,pre,range(5,39,2)); ts=range(8,39,2)
def ev(cfg): 
    q=run(ts,lambda t:odd,cfg); d=q[q.ps>=.3]; return q,round(float(np.sqrt(((q.x-q.pts)**2).mean())),4),round(float(np.sqrt(((d.x-d.pts)**2).mean())),4)
for c in (.97,):
    misc['cs_mult']=c; q,r1,r2=ev(CFG); print('cs_mult',c,r1,r2,'pcs',round(q.pcs.sum()),'cs',q.cs.sum(), 'brier',round(float(((q.pcs-q.cs)**2).mean()),5))
