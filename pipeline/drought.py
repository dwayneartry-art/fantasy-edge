from backtest import *
import warnings; warnings.filterwarnings('ignore')
from scipy.stats import norm
b=pd.read_pickle(f'{OUT}/bt26.pkl'); odd=fit_minutes(pm,pre,range(5,39,2)); a=run(range(8,39),lambda t:odd)
q=pd.concat([a,b]); q['gi']=((q.g+q.a)>0)*1; H=pm[pm.mins>=45].sort_values('t'); by={c:g for c,g in H.groupby('code')}
def dr(c,t):
    g=by.get(c); 
    if g is None: return np.nan,np.nan
    h=g[(g.t<t)&(g.t>=(t-t+0))]; h=h[h.t>=(45 if t>44 else 0)]; 
    if len(h)<5: return np.nan,np.nan
    r=((h.g+h.a)>0).values[::-1]; n=int(np.argmax(r)) if r.any() else len(r); l=h.tail(5); return n,float((l.xg+l.xa).sum()-(l.g+l.a).sum())
q=q[(q.ps>=.6)&q.pos.isin(['MID','FWD'])]; v=[dr(c,t) for c,t in zip(q.code,q.t)]; q['drought']=[x[0] for x in v]; q['unlucky']=[x[1] for x in v]; q=q.dropna(subset=['drought'])
q['p']=1-np.exp(-(q.eg+q.ea)); q['logit']=np.log(q.p/(1-q.p))
def logit_fit(X,y):
    X=np.c_[np.ones(len(X)),X]; b=np.zeros(X.shape[1])
    for _ in range(30): p=1/(1+np.exp(-X@b)); W=p*(1-p); H_=X.T@(X*W[:,None]); b+=np.linalg.solve(H_,X.T@(y-p))
    return b,np.sqrt(np.diag(np.linalg.inv(H_)))
for cols in (['drought'],['logit','drought'],['logit','unlucky']):
    B,se=logit_fit(q[cols].values,q.gi.values); print(cols,'coef',B[1:].round(3),'z',(B[1:]/se[1:]).round(2),'n',len(q))
print(q.groupby(pd.cut(q.drought,[-1,0,1,2,4,40])).agg(n=('gi','size'),actual=('gi','mean'),model=('p','mean')).round(3))
