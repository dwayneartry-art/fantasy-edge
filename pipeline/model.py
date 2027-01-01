"""Interpretable FPL forecasting model. Tuned on 2025/26, tested walk-forward on 2026/27 (see backtest.py).
 team goals   : recency-weighted Poisson attack/defence ratings on a goals/xG blend, pulled towards what FPL's prices say about each squad
 minutes      : logistic models for start, 60+ given start, and coming off the bench
 goals/assists: shrunk npxG90 / xA90 x opponent factor x minutes, plus an explicit penalty term
 clean sheet  : exp(-opponent xG) x P(60+);  DEFCON: negative binomial threshold probability
 bonus, cards, saves, goals-conceded: simple calibrated terms
 recent form  : midfielders and forwards only. Points above or below forecast in the last few matches, newest counting most,
                fading to nothing within four weeks. Its weight is learned from earlier weeks (see factors.py for what was tested and left out)
 betting odds : for matches that have them, expected goals move a quarter of the way to what the odds imply (see odds_test.py)
 the crowd    : defenders and goalkeepers only. Being owned by more managers than others in the position adds a little.
                For midfielders and forwards it added nothing (see signals.py)
"""
import os, json, re, numpy as np, pandas as pd
from scipy.optimize import minimize,least_squares
from scipy.stats import nbinom, poisson
from sklearn.linear_model import LogisticRegression, LinearRegression, PoissonRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
OUT=os.environ.get('FE_OUT','/home/claude/fe/work')
GP={'GKP':10,'DEF':6,'MID':5,'FWD':4}; CSP={'GKP':4,'DEF':4,'MID':1,'FWD':0}; DCT={'DEF':10,'MID':12,'FWD':12}; PEN_XG=.79
CFG=dict(hl_team=20., w_xg=.6, ridge=25., k_sq=(1.,1.4), hl_att=14., k_att=5., hl_dc=30., k_dc=4., season_gap=6)

# ---------------------------------------------------------------- recent form
FORM=dict(hl=2.,k=2.,fade=(1.,.65,.35,.1),lam=300.)
def form_table(q0,t):
    """How far each player has beaten (or missed) his forecast lately. q0: earlier forecasts without form, and what happened."""
    a=q0[(q0.t<t)&(q0.mins>0)].sort_values('t'); a=a.assign(d=a.pts-a.x0); i=a.groupby('code').cumcount(ascending=False); a=a.assign(w=.5**(i/FORM['hl'])); g=a.groupby('code'); return ((a.d*a.w).groupby(a.code).sum()/(g.w.sum()+FORM['k'])).to_dict()
def form_weight(q0,t):
    """Points to add per point of form, learned only from weeks before t."""
    q=q0[(q0.t<t)&(q0.ps>=.6)&q0.pos.isin(['MID','FWD'])&q0.f.notna()]; return float((q.f*(q.pts-q.x0)).sum()/((q.f**2).sum()+FORM['lam'])) if len(q)>400 else 0.

# ---------------------------------------------------------------- the crowd
def crowd_table(P,ps):
    """How much more popular a defender or goalkeeper is than other likely starters in his position (log scale). Uses ownership at the deadline."""
    a=pd.DataFrame(dict(pos=P.pos,l=np.log(P.own.clip(lower=.1)),ps=ps.reindex(P.index).fillna(0))); a=a[a.pos.isin(['GKP','DEF'])]; m=a[a.ps>=.6].groupby('pos').l.mean(); return (a.l-a.pos.map(m)).fillna(0).clip(-2.5,2.5).to_dict()
def crowd_weight(q0,t):
    q=q0[(q0.t<t)&(q0.ps>=.6)&q0.pos.isin(['GKP','DEF'])&q0.cd.notna()]; return max(0.,float((q.cd*(q.pts-q.x0)).sum()/((q.cd**2).sum()+300.))) if len(q)>400 else 0.

def load():
    pm=pd.read_csv(f'{OUT}/pm.csv'); pre=pd.read_csv(f'{OUT}/pre.csv',keep_default_na=True); pens=pd.read_csv(f'{OUT}/pens.csv')
    for d in (pm,pre,pens): d['season']=d.season.astype(str)
    p=pens.groupby(['season','gw','code']).taken.sum().rename('ptk'); pm=pm.merge(p,left_on=['season','gw','code'],right_index=True,how='left'); pm['ptk']=pm.ptk.fillna(0)
    # matches whose shot detail is not published yet: assume a first-choice taker with a goal and 0.79+ xG took a penalty, so it is not counted twice
    cov=set(map(tuple,pd.read_csv(f'{OUT}/shotcov.csv',dtype={'season':str}).values)) if os.path.exists(f'{OUT}/shotcov.csv') else None
    if cov is not None:
        first=pre[pre.pen==1].groupby(['season','gw']).code.apply(set).to_dict(); mask=[(s=='26' and (s,g,t) not in cov and gl>=1 and x>=PEN_XG and c in first.get((s,g),())) for s,g,t,gl,x,c in zip(pm.season,pm.gw,pm.team_code,pm.g,pm.xg,pm.code)]; pm.loc[mask,'ptk']=np.maximum(pm.loc[mask,'ptk'],1)
    pm['npxg']=(pm.xg-PEN_XG*pm.ptk).clip(lower=0)
    pm['t']=pm.gw+np.where(pm.season=='26',38+CFG['season_gap'],0); pre['t']=pre.gw+np.where(pre.season=='26',38+CFG['season_gap'],0)
    pm=pm.sort_values(['t','kick']).reset_index(drop=True)
    return pm,pre
def matches(pm):
    x=pm.groupby(['season','gw','t','team_code','opp_code','home','kick']).agg(xg=('xg','sum'),hs=('hs','first'),as_=('as_','first'),dc=('dc','sum')).reset_index()
    x['goals']=np.where(x.home==1,x.hs,x.as_); return x

def squad_prior(pre,t):
    """What the prices FPL sets say about each club's attack and defence, against the average club."""
    A=pre[pre.t==t].drop_duplicates('code'); z=[]
    for ps,n in ((['MID','FWD'],6),(['GKP','DEF'],5)): v=np.log(A[A.pos.isin(ps)].sort_values('cost',ascending=False).groupby('team_code').head(n).groupby('team_code').cost.mean()); z.append((v-v.mean()).to_dict())
    return z
def fit_team(M,t,cfg=CFG,pre=None):
    """log lambda = mu + h*home + att[team] - dfn[opp]; ridge towards the squad's price (without prices: league average, promoted clubs a little lower)."""
    m=M[M.t<t]; w=.5**((t-m.t.values)/cfg['hl_team']); y=cfg['w_xg']*m.xg.values+(1-cfg['w_xg'])*m.goals.values
    T=sorted(set(M.team_code)); ix={c:i for i,c in enumerate(T)}; n=len(T); a=m.team_code.map(ix).values; o=m.opp_code.map(ix).values; h=m.home.values
    old=set(M[M.season=='25'].team_code); pr=np.array([0. if (c in old or t<40) else -.22 for c in T]); pa=pd_=pr
    if pre is not None: sa,sd=squad_prior(pre,t); pa=np.array([cfg['k_sq'][0]*sa.get(c,0.) for c in T]); pd_=np.array([cfg['k_sq'][1]*sd.get(c,0.) for c in T])
    def f(p):
        mu,ho,A,Df=p[0],p[1],p[2:2+n],p[2+n:]; e=mu+ho*h+A[a]-Df[o]; l=np.exp(e); r=w*(l-y)
        gA=np.bincount(a,r,n)+cfg['ridge']*(A-pa); gD=-np.bincount(o,r,n)+cfg['ridge']*(Df-pd_)
        return (w*(l-y*e)).sum()+cfg['ridge']/2*(((A-pa)**2).sum()+((Df-pd_)**2).sum()), np.r_[r.sum(),(r*h).sum(),gA,gD]
    r=minimize(f,np.r_[.3,.15,pa,pd_],jac=True,method='L-BFGS-B').x
    return dict(mu=r[0],home=r[1],att={c:r[2+i] for c,i in ix.items()},dfn={c:r[2+n+i] for c,i in ix.items()})
def lam(tm,c,o,h): return float(np.exp(tm['mu']+tm['home']*h+tm['att'][c]-tm['dfn'][o]))

# ---------------------------------------------------------------- betting odds
ODDS_W=.25 # how far the next match's forecast moves from our own goals to the ones the odds imply. Chosen with odds_test.py: more than this made the top picks worse
RHO=-.06  # low scores are a little more often level than independent goals suggest (Dixon and Coles)
_T=np.add.outer(np.arange(11),np.arange(11))
def outcome(lh,la):
    """Chances of a home win, draw, away win and more than 2.5 goals."""
    i=np.arange(11); G=np.outer(poisson.pmf(i,lh),poisson.pmf(i,la)); G[0,0]*=1-lh*la*RHO; G[0,1]*=1+lh*RHO; G[1,0]*=1+la*RHO; G[1,1]*=1-RHO; G/=G.sum(); return np.array([np.tril(G,-1).sum(),np.trace(G),np.triu(G,1).sum(),G[_T>2].sum()])
def implied(q):
    """The goals each side must be expected to score for the odds to make sense: (home, away), or None if they don't fit."""
    r=least_squares(lambda p:outcome(*np.exp(p))-q,[.4,.1]); l=np.exp(r.x); return (float(l[0]),float(l[1])) if np.sqrt((r.fun**2).mean())<.03 and .15<l.min() and l.max()<5 else None
def load_odds():
    """{season: {(club, opponent, home): expected goals}} from prices taken before kick-off. 'next' holds matches still to come."""
    f=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','odds','matches.json'); out={'25':{},'26':{},'next':{}}
    try: J=json.load(open(f))
    except Exception as e: print('odds: not used:',type(e).__name__,e); return out
    for s,z in (('25',J['seasons'].get('2025-26',{})),('26',J['seasons'].get('2026-27',{})),('next',J.get('next',{}))):
        for k,v in z.items():
            l=implied(np.array(v['early'])) if v.get('early') else None
            if l: h,a=map(int,k.split('-')); out[s][(h,a,1)],out[s][(a,h,0)]=l
    return out
def mixed(ctx,c,o,h):
    """Expected goals of c against o: our ratings, moved towards the odds when this match has them."""
    l=lam(ctx['tm'],c,o,h); e=(ctx.get('odds') or {}).get((c,o,h)); return l if not e else float(np.exp((1-ODDS_W)*np.log(l)+ODDS_W*np.log(e)))

# ---------------------------------------------------------------- minutes
MF=['s_fast','s_slow','last','last2','mshare','avail_n','chance','out_prev','full','sub_rate','price_z','new']
def minute_feats(pm,pre,t):
    """Uses only matches before t and the snapshot published before the deadline of t."""
    P=pre[pre.t==t].drop_duplicates('code').set_index('code'); H=pm[(pm.t<t)&(pm.t>=t-26)&(pm.code.isin(P.index))]
    av=pre[(pre.t<t)&(pre.t>=t-26)][['code','t','chance']].rename(columns={'chance':'ch0'}); H=H.merge(av,on=['code','t'],how='left'); H['ch0']=H.ch0.fillna(100)
    H=H[(H.ch0>=50)|(H.mins>0)]; age=t-H.t; H=H.assign(wf=.5**(age/2.5),ws=.5**(age/8.),full=(H.mins>=85)*1.,sub=((H.start==0)&(H.mins>0))*1.)
    g=H.groupby('code'); sw=lambda c,w:(H[c]*H[w]).groupby(H.code).sum()
    F=pd.DataFrame(index=P.index); wf=g.wf.sum(); ws=g.ws.sum()
    F['s_fast']=(sw('start','wf')+.3*.5)/(wf+.5); F['s_slow']=(sw('start','ws')+.3)/(ws+1.)
    Hs=H.sort_values('t'); F['last']=Hs.groupby('code').start.last(); F['last2']=Hs.groupby('code').start.apply(lambda s:s.tail(2).mean())
    F['mshare']=sw('mins','ws')/(90*ws); st=H[H.start==1]; F['full']=((st.full*st.ws).groupby(st.code).sum()+.6*1.5)/(st.groupby('code').ws.sum()+1.5)
    F['stmin']=((st.mins*st.ws).groupby(st.code).sum()+80*2)/(st.groupby('code').ws.sum()+2)
    ns=H[H.start==0]; F['sub_rate']=((ns['sub']*ns.ws).groupby(ns.code).sum()+.3)/(ns.groupby('code').ws.sum()+1.)
    F['avail_n']=np.log1p(ws); lastm=pm[pm.t<t].t.max(); pv=pre[pre.t==lastm].drop_duplicates('code').set_index('code').chance; F['out_prev']=(pv.reindex(F.index).fillna(100)<50)*1.
    F['chance']=P.chance/100; F['price_z']=P.groupby('pos').cost.transform(lambda s:(s-s.mean())/s.std()); F['new']=(~F.index.isin(H.code))*1.
    F=F.fillna(dict(s_fast=.3,s_slow=.3,last=0,last2=0,mshare=.1,full=.6,sub_rate=.3,avail_n=0,stmin=80)); F['pos']=P.pos; F['team_code']=P.team_code
    return F
def fit_minutes(pm,pre,ts):
    X=[]
    for t in ts:
        F=minute_feats(pm,pre,t); y=pm[pm.t==t].groupby('code').agg(mins=('mins','first'),start=('start','first')); X.append(F.join(y,how='inner'))
    X=pd.concat(X); X=X[X.chance>0]; mk=lambda:make_pipeline(StandardScaler(),LogisticRegression(C=.5,max_iter=500))
    s=X[X.start==1]; b=X[(X.start==0)]
    return dict(start=mk().fit(Z(X),X.start),p60=mk().fit(Z(s),s.mins>=60),p90=mk().fit(Z(s),s.mins>=90),sub=mk().fit(Z(b),b.mins>0),submin=float(b[b.mins>0].mins.mean()))
def Z(F):
    d=F[MF].copy(); d['c0']=(F.chance<1)*1.; d['inter']=F.s_fast*F.chance; d['sf2']=F.s_fast**2; d['gk']=(F.pos=='GKP')*1.; d['df']=(F.pos=='DEF')*1.; d['fw']=(F.pos=='FWD')*1.; return d
def predict_minutes(mm,F,chance=None):
    G=F.copy(); 
    if chance is not None: G['chance']=chance
    z=Z(G); ps=mm['start'].predict_proba(z)[:,1]; p60=mm['p60'].predict_proba(z)[:,1]; p90=mm['p90'].predict_proba(z)[:,1]; sb=mm['sub'].predict_proba(z)[:,1]
    dead=(G.chance<=0).values; ps=np.where(dead,0,ps); sb=np.where(dead,0,sb)
    R=pd.DataFrame(dict(ps=ps,p60s=p60,p90s=np.minimum(p90,p60),sub=(1-ps)*sb),index=F.index); R['stmin']=F.stmin.clip(60,90); R['xm']=R.ps*R.stmin+R['sub']*mm['submin']; R['p60']=R.ps*R.p60s; R['p90']=R.ps*R.p90s; R['pany']=R.ps+R['sub']; return R

# ---------------------------------------------------------------- player rates
def wrate(H,col,t,hl): w=.5**((t-H.t)/hl); return (H[col]*w).groupby(H.code).sum(), (H.mins/90*w).groupby(H.code).sum()
def priors(pm,pre):
    """npxG90, xA90, dc90, bonus90 as log-linear functions of price by position. Learned on 2025/26 only."""
    a=pm[(pm.season=='25')&(pm.gw>=6)&(pm.mins>0)]; c=pre[pre.season=='25'].groupby('code').agg(cost=('cost','mean')); g=a.groupby(['code','pos']).agg(n=('mins','sum'),npxg=('npxg','sum'),xa=('xa','sum'),dc=('dc','sum'),yc=('yc','sum'),sv=('sv','sum')).reset_index().join(c,on='code').dropna(); g['n']/=90; g=g[g.n>3]; out={}
    for p in GP:
        q=g[g.pos==p]; out[p]={}
        for k in ('npxg','xa','dc'):
            r=PoissonRegressor(alpha=1e-3).fit(q[['cost']],q[k]/q.n,sample_weight=q.n); out[p][k]=(float(r.intercept_),float(r.coef_[0]))
        for k in ('yc','sv'): out[p][k]=float(q[k].sum()/q.n.sum())
    return out
def rates(pm,pre,t,pri,cfg=CFG):
    P=pre[pre.t==t].drop_duplicates('code').set_index('code'); H=pm[(pm.t<t)&(pm.mins>0)&pm.code.isin(P.index)]; R=pd.DataFrame(index=P.index)
    for k,hl,kk in (('npxg',cfg['hl_att'],cfg['k_att']),('xa',cfg['hl_att'],cfg['k_att']),('dc',cfg['hl_dc'],cfg['k_dc'])):
        s,n=wrate(H,k,t,hl); pr=np.array([np.exp(pri[p][k][0]+pri[p][k][1]*c) for p,c in zip(P.pos,P.cost)])
        R[k]=(s.reindex(P.index).fillna(0)+kk*pr)/(n.reindex(P.index).fillna(0)+kk)
    for k,kk in (('yc',12.),('sv',6.)):
        s,n=wrate(H,k,t,30.); R[k]=(s.reindex(P.index).fillna(0)+kk*np.array([pri[p][k] for p in P.pos]))/(n.reindex(P.index).fillna(0)+kk)
    s,n=wrate(H,'bres',t,30.) if 'bres' in H else (pd.Series(dtype=float),pd.Series(dtype=float)); R['bres']=s.reindex(P.index).fillna(0)/(n.reindex(P.index).fillna(0)+12.)
    R['n90']=n.reindex(P.index).fillna(0) if len(n) else 0
    return R

# ---------------------------------------------------------------- bonus and scale constants, learned on 2025/26
def fit_misc(pm):
    a=pm[(pm.season=='25')&(pm.mins>0)].copy(); C={}
    for p in GP:
        q=a[a.pos==p]; X=np.c_[(q.mins>=60),q.g.clip(upper=2),q.a.clip(upper=2),q.cs,q.dc.clip(upper=16)/10 if p!='GKP' else q.sv/3]; r=LinearRegression(fit_intercept=False).fit(X,q.bonus); C[p]=[float(v) for v in r.coef_]
    pm['bres']=0.
    for p in GP:
        i=(pm.pos==p)&(pm.mins>0); q=pm[i]; X=np.c_[(q.mins>=60),q.g.clip(upper=2),q.a.clip(upper=2),q.cs,q.dc.clip(upper=16)/10 if p!='GKP' else q.sv/3]; pm.loc[i,'bres']=q.bonus-X@np.array(C[p])
    ab=1.2; n90=lambda p:a[a.pos==p].mins.sum()/90
    out=dict(a_beta=ab,a_alpha={p:(0. if p=='GKP' else float((a[a.pos==p].a.sum()-ab*a[a.pos==p].xa.sum())/n90(p))) for p in GP},cs_mult=.97,bonus=C, a_scale={p:(1. if p=='GKP' else float(a[a.pos==p].a.sum()/a[a.pos==p].xa.sum())) for p in GP}, g_scale=float(a.g.sum()/a.xg.sum()))
    d=a[(a.mins>=60)&(a.pos!='GKP')]; out['nb']={}
    for p in DCT:
        q=d[d.pos==p]; mu=q.groupby('code').dc.transform('mean'); k=q.groupby('code').dc.transform('count'); q=q[k>=10]; mu=mu[k>=10]; v=((q.dc-mu)**2).mean()*1.07; m=mu.mean(); out['nb'][p]=float(m*m/max(v-m,1e-6))
    return out
def team_dc(M,t):
    """How many defensive actions a side makes against a given opponent, relative to average (shrunk)."""
    m=M[(M.t<t)&(M.dc>0)]; w=.5**((t-m.t)/18.); avg=(m.dc*w).sum()/w.sum(); s=(m.dc*w).groupby(m.opp_code).sum(); n=w.groupby(m.opp_code).sum(); return ((s+6*avg)/(n+6)/avg).to_dict()
def pen_table(pm,t):
    m=pm[pm.t<t]; w=.5**((t-m.t)/30.); g=m.groupby(['t','team_code']).ptk.sum(); tt=g.index.get_level_values(0); wt=.5**((t-tt)/30.); n=pd.Series(wt,index=g.index).groupby('team_code').sum(); s=(g*wt).groupby('team_code').sum(); base=float(g.mean()); return ((s+25*base)/(n+25)).to_dict(),base
def efloor(l,k,mx=14): i=np.arange(mx); return float((poisson.pmf(i,l)*(i//k)).sum())

def project(ctx,t,fixtures,h=0,chance=None):
    """fixtures: list of (team_code, opp_code, home) in the target week. Returns one row per player-fixture."""
    P,F,R,mm,tm,misc,odc,penr=ctx['P'],ctx['F'],ctx['R'],ctx['mm'],ctx['tm'],ctx['misc'],ctx['odc'],ctx['pen']
    if h==0: mn=predict_minutes(mm,F,chance)
    else: # later weeks: start from the fully fit forecast, drift towards the longer-run rate, then apply that week's availability
        ch=np.ones(len(F)) if chance is None else np.asarray(chance,float); mn=predict_minutes(mm,F,np.ones(len(F)))
        w=.93**h; lr=(.5*F.s_slow+.5*F.mshare.clip(0,1)).clip(0,1); ps=(mn.ps*w+(1-w)*lr)*ch; mn['ps']=ps; mn['sub']=np.minimum(mn['sub']*ch,1-ps); mn['p60']=ps*mn.p60s; mn['p90']=ps*mn.p90s; mn['xm']=ps*mn.stmin+mn['sub']*mm['submin']; mn['pany']=ps+mn['sub']
    # penalty share: listed order, discounted by each taker's chance of being on the pitch
    pen={}
    for tc,g in P[P.pen.notna()].groupby('team_code'):
        left=1.
        for c in g.sort_values('pen').index:
            on=float(mn.xm.get(c,0)/90); pen[c]=left*on; left*=1-on
    rows=[]
    avgl={c:np.mean([lam(tm,c,o,h_) for o in ctx['live'] if o!=c for h_ in (0,1)]) for c in ctx['live']}
    for tc,oc,ho in fixtures:
        lf=mixed(ctx,tc,oc,ho); la=mixed(ctx,oc,tc,1-ho); fac=lf/avgl[tc]
        for c in P.index[P.team_code==tc]:
            p=P.pos[c]; m=mn.loc[c]; r=R.loc[c]; mf=m.xm/90
            pg=pen.get(c,0)*penr[0].get(tc,penr[1])*fac**.5; xpen=pg*PEN_XG
            eg=(r.npxg*mf*fac+xpen)*(.5+.5*misc['g_scale']); ea=(r.xa*misc['a_beta']+misc['a_alpha'][p])*mf*fac
            onp=m.stmin/90 if m.ps>0 else .3
            pcs=m.p60*np.exp(-la*misc['cs_mult']*(.5+.5*min(1,m.stmin/90)))
            fa=0.
            if p in('MID','FWD') and ctx.get('form') and h<len(FORM['fade']): # recent form moves his open-play goals and assists, not his penalties
                b_=misc['bonus'][p]; en=(r.npxg*mf*fac)*(.5+.5*misc['g_scale']); bs_=en*(GP[p]+b_[1])+ea*(3+b_[2]); want=ctx['form_w']*ctx['form'].get(c,0.)*FORM['fade'][h]*m.ps; k_=float(np.clip(1+want/max(bs_,.05),.6,1.75)); eg+=en*(k_-1); ea*=k_; fa=bs_*(k_-1)
            cr=ctx.get('crowd_w',0.)*ctx.get('crowd',{}).get(c,0.)*(m.ps if p in('GKP','DEF') else 0.)
            e=dict(code=c,opp=oc,home=ho,fa=fa,cr=cr,lf=lf,la=la,ps=m.ps,sub=m['sub'],p60=m.p60,p90=m.p90,xm=m.xm,eg=eg,ea=ea,xpen=xpen,pcs=pcs)
            app=m.p60*2+(m.pany-m.p60); gpt=eg*GP[p]; apt=ea*3; cspt=pcs*CSP[p]
            if p in('GKP','DEF'): gcp=-(m.p60*efloor(la*m.stmin/90,2))
            else: gcp=0
            dcp=0; pdc=0
            if p in DCT:
                mu=max(.05,r.dc*odc.get(oc,1)*m.stmin/90); k=misc['nb'][p]; tail=lambda x:float(nbinom.sf(DCT[p]-1,k,k/(k+x))); pdc=m.p60*tail(mu)+(m.ps-m.p60)*tail(mu*.5); dcp=2*pdc
            svp=0; esv=0
            if p=='GKP':
                esv=r.sv*mf*(la/ctx['avgla'][tc]); svp=m.ps*efloor(esv/max(m.ps,1e-6),3) if m.ps>.02 else 0; svp+=m.ps*penr[1]*.2*5*.9
            b=misc['bonus'][p]; bon=b[0]*m.p60+b[1]*eg+b[2]*ea+b[3]*pcs+b[4]*((min(16,r.dc)*mf)/10 if p!='GKP' else esv/3)+r.bres*mf
            card=-(r.yc*mf)-.004*3*mf-.03*2*xpen*0-.21*2*pg
            e.update(pdc=pdc,sv=esv,bon=max(0,bon),app=app,x=app+gpt+apt+cspt+gcp+dcp+svp+max(0,bon)+card+cr,gcp=gcp,svp=svp,card=card); e.update(gp=gpt,ap=apt,csp=cspt,dcp=dcp,mudc=(r.dc*odc.get(oc,1)) if p in DCT else 0,stmin=m.stmin,p60s=m.p60s); rows.append(e)
    return pd.DataFrame(rows)

def context(pm,pre,M,t,mm,pri,misc,cfg=CFG,live=None):
    P=pre[pre.t==t].drop_duplicates('code').set_index('code'); tm=fit_team(M,t,cfg,pre); live=live or sorted(set(P.team_code)); live=[c for c in live if c in tm['att']]
    P=P[P.team_code.isin(live)]; F=minute_feats(pm,pre,t).loc[P.index]; R=rates(pm,pre,t,pri,cfg)
    avgla={c:np.mean([lam(tm,o,c,h) for o in live if o!=c for h in(0,1)]) for c in live}
    return dict(P=P,F=F,R=R.loc[P.index],mm=mm,tm=tm,misc=misc,odc=team_dc(M,t),pen=pen_table(pm,t),live=live,avgla=avgla)
