"""Turns the latest FPL snapshot into data.json (projections) and hist.json (match logs) for the app."""
import re, glob, warnings, sys
from datetime import datetime, timezone, timedelta
warnings.filterwarnings('ignore')
from backtest import *
from curveball import score as cbscore, W as CBW
from top import load_top
from past import load_past, SEASONS, read as rcsv, D as PD
APP=os.environ.get('FE_APP','/home/claude/fe/app'); DD=os.environ.get('FE_DATA','/home/claude/data'); os.makedirs(APP,exist_ok=True)
cur=json.load(open(f'{OUT}/current.json')); EL={e['code']:e for e in cur['elements']}; ev={e['id']:e for e in cur['events']}; NX=[e['id'] for e in cur['events'] if e['is_next']][0]; HZ=min(10,39-NX)
snap=pre[pre.season=='26'].sort_values('gw').snap.iloc[-1]; t=off+NX
dl={g:datetime.fromisoformat(ev[g]['deadline_time'].replace('Z','+00:00')) for g in ev}
mm=fit_minutes(pm,pre,list(range(4,39))+list(range(off+3,off+NX))); live=sorted(x['code'] for x in cur['teams']); ctx=context(pm,pre,M,t,mm,pri,misc,live=live); P=ctx['P']
q0f=pd.read_pickle(f'{OUT}/q0.pkl'); ctx['form']=form_table(q0f,t); ctx['form_w']=form_weight(q0f,t); ctx['crowd']=crowd_table(ctx['P'],predict_minutes(mm,ctx['F']).ps); ctx['crowd_w']=crowd_weight(q0f,t)
F=pd.read_csv(f'{OUT}/fix26.csv'); F[['home_team','away_team']]=F[['home_team','away_team']].astype(int)
# betting odds for matches still to come, as long as the date matches (a postponed game's old odds are no use)
OJ=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','odds','matches.json'))) if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','odds','matches.json')) else {}
on=lambda r:(OJ.get('next') or {}).get(f'{r.home_team}-{r.away_team}'); ok_=lambda r:(not r.finished) and bool(on(r)) and abs((pd.Timestamp(on(r)['d'])-pd.Timestamp(str(r.kickoff_time)[:10])).days)<=1
WDL={(r.home_team,r.away_team):on(r)['early'][:3] for r in F.itertuples() if ok_(r)}; ctx['odds']={k:v for k,v in load_odds()['next'].items() if (k[:2] if k[2] else k[1::-1]) in WDL}
ODDS=dict(at=OJ['at'],n=sum((r.home_team,r.away_team) in WDL for r in F[F.gameweek==NX].itertuples()),of=int((F.gameweek==NX).sum())) if WDL else None
MON={m:i+1 for i,m in enumerate('Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split())}
def avail(c,h):
    """Availability in week NX+h from FPL's own flag and news line. Assumptions are stated in the app."""
    e=EL[c]; ch=(e['chance_of_playing_next_round'] if e['chance_of_playing_next_round'] is not None else 100)/100; s=e['status']
    if h==0: return 0. if s in 'un' else ch
    if s=='u': return 0.
    m=re.search(r'(?:back|until) (\d+) (\w{3})',e['news'] or '')
    if m:
        d=datetime(2027 if MON[m[2]]<8 else 2026,MON[m[2]],int(m[1]),tzinfo=timezone.utc); wk=(dl[NX+h]+timedelta(hours=20)-d).days
        if wk<0: return 0.
        return 1. if 'uspended' in e['news'] or 'neligible' in e['news'] else (.8 if wk<7 else .92)
    if ch==0: return [0,0,.1,.2,.35,.45,.55,.6,.65,.7][min(h,9)]
    return 1-(1-ch)*(.5 if h==1 else .15)
Q=[]
for h in range(HZ):
    g=F[F.gameweek==NX+h]; fx=[(a,b,1) for a,b in zip(g.home_team,g.away_team)]+[(b,a,0) for a,b in zip(g.home_team,g.away_team)]
    Q.append(project(ctx,t,fx,h,np.array([avail(c,h) for c in P.index])).assign(h=h))
Q=pd.concat(Q); q0=Q[Q.h==0]; tm=ctx['tm']
# ---- BPS model for simulated bonus: fitted on this season because the bonus system changed in 2026/27
b=pm[(pm.season=='26')&(pm.mins>0)].copy(); BP={}
def bx(q): return np.c_[q.mins/90,(q.mins>=60),q.g,q.a,q.cs,q.gc,q.dc,q.sv]
for p in GP:
    q=b[b.pos==p]; r=LinearRegression(fit_intercept=False).fit(bx(q),q.bps); b.loc[q.index,'br']=q.bps-r.predict(bx(q)); BP[p]=[round(float(v),3) for v in r.coef_]+[round(float((q.bps-r.predict(bx(q))).std()),2)]
bs=(b.br.groupby(b.code).sum()/(b.mins.groupby(b.code).sum()/90+6)).to_dict()
# ---- curveball
av={c:np.mean([lam(tm,c,o,k) for o in live if o!=c for k in(0,1)]) for c in live}
d=P[['pos','cost','own','pen','ck']].copy(); q3=Q[Q.h<3]; d['x3']=q3.groupby('code').x.sum(); z=q0.drop_duplicates('code').set_index('code'); d['ps']=z.ps; d['p60s']=z.p60s; d['fx']=(q3.lf/q3.code.map(P.team_code).map(av)).groupby(q3.code).mean()
H5=pm[(pm.t<t)&(pm.mins>=45)].sort_values('t').groupby('code').tail(5); g5=H5.groupby('code')[['xg','xa','g','a']].sum(); d['xgi5']=(g5.xg+g5.xa).reindex(d.index).fillna(0); d['gap']=((g5.xg+g5.xa)-(g5.g+g5.a)).reindex(d.index).fillna(0); d=d.fillna(0); CB=cbscore(d)
rd=lambda v,k=2:round(float(v),k)
# ---- match logs with shot detail
code26={e['id']:e['code'] for e in cur['elements']}; sh=[]
for gw in range(1,NX):
    x=pd.read_csv(f'{DD}/core/data/2026-2027/By Gameweek/GW{gw}/playermatchstats.csv'); x=x[x.match_id.astype(str).str.contains('prem')]; x['code']=x.player_id.map(code26); x['gw']=gw; sh.append(x)
sh=pd.concat(sh).set_index(['code','gw']); sh=sh[~sh.index.duplicated()]
c26=pm[pm.season=='26'].copy(); tid={x['code']:x['id'] for x in cur['teams']}; hist={}
COV={(int(a),int(b_)) for a,b_ in pd.read_csv(f'{OUT}/shotcov.csv')[['gw','team']].values}
TX=c26.groupby(['gw','team_code']).xg.sum().to_dict(); xg_=lambda v,g,t:(None if (g,t) not in TX else rd(TX[(g,t)])) if pd.isna(v) else rd(v)
xmat={(r.home_team,r.gameweek):(r.home_expected_goals_xg,r.away_expected_goals_xg) for r in F.itertuples()}
for c,g in c26.groupby('code'):
    if c not in P.index: continue
    L=[]
    for r in g.sort_values('gw').itertuples():
        s=sh.loc[(c,r.gw)] if (c,r.gw) in sh.index else None; n=lambda k:(None if (r.gw,r.team_code) not in COV else 0 if s is None or pd.isna(s[k]) else int(s[k]))
        L.append([r.gw,tid[r.opp_code],r.home,int(r.mins),int(r.start),int(r.g),int(r.a),round(r.xg,2),round(r.xa,2),int(r.cs),int(r.gc),int(r.dc),int(r.sv),int(r.bonus),int(r.yc),int(r.pts),n('total_shots'),n('shots_on_target'),n('touches_opposition_box'),n('chances_created'),n('big_chances_missed'),int(r.ptk)])
    hist[EL[c]['id']]=L
LO=(pre[pre.season=='26'].groupby('code').cost.min()*10).round().astype(int).to_dict() # each player's lowest price this season
players=[]; TOP,TM=load_top(NX,{e['id'] for e in cur['elements']})
pn=pm[pm.ptk>0].groupby('code').agg(n=('ptk','sum'),last=('t','max'))
for c in P.index:
    e=EL[c]; z_=z.loc[c]; a=ctx['F'].loc[c]; r=ctx['R'].loc[c]; X=[rd(v) for v in Q[Q.code==c].groupby('h').x.sum().reindex(range(HZ)).fillna(0)]; PSs=[rd(v) for v in Q[Q.code==c].groupby('h').ps.max().reindex(range(HZ)).fillna(0)]
    pt=pn.loc[c] if c in pn.index else None; FA_=[rd(v) for v in Q[Q.code==c].groupby('h').fa.sum().reindex(range(4)).fillna(0)]
    players.append(dict(id=e['id'],c=c,n=e['web_name'],f=e['known_name'] or f"{e['first_name']} {e['second_name']}",t=tid[P.team_code[c]],p=e['element_type'],cost=e['now_cost'],dcost=e['cost_change_event'],c0=e['now_cost']-e['cost_change_start'],lo=int(min(e['now_cost'],e['now_cost']-e['cost_change_start'],LO.get(c,999))),own=float(e['selected_by_percent']),tin=e['transfers_in_event'],tout=e['transfers_out_event'],
      st=e['status'],ch=e['chance_of_playing_next_round'],news=e['news'],pts=e['total_points'],form=float(e['form']),ppg=float(e['points_per_game']),ict=float(e['ict_index']),ep=float(e['ep_next'] or 0),pen=e['penalties_order'],ck=e['corners_and_indirect_freekicks_order'],fk=e['direct_freekicks_order'],pc=float(e.get('price_change_percent') or 0),
      risk=[s['notes'] for s in (e.get('scout_risks') or []) if s.get('notes')][:2],yc=e['yellow_cards'],pk=[int(pt.n),int(pt['last']-off) if pt['last']>off else -1] if pt is not None else None,
      x=X,s=PSs,**(dict(fa=FA_) if any(FA_) else {}),**(dict(tm=TM[e['id']]) if e['id'] in TM else {}),**(dict(cr=rd(z_.cr)) if abs(z_.cr)>=.05 else {}),ps=rd(z_.ps,3),sub=rd(z_['sub'],3),p60=rd(z_.p60,3),p90=rd(z_.p90,3),p60s=rd(z_.p60s,3),xm=rd(z_.xm,1),sm=rd(z_.stmin,1),eg=rd(z_.eg,3),ea=rd(z_.ea,3),xp=rd(z_.xpen,3),pcs=rd(z_.pcs,3),pdc=rd(z_.pdc,3),mudc=rd(z_.mudc,2),sv=rd(z_.sv,2),
      cmp=[rd(z_[k]) for k in ('app','gp','ap','csp','dcp','svp','bon')]+[rd(z_.gcp+z_.card)],yr=rd(r.yc,3),bb=rd(bs.get(c,0)),r=[rd(r.npxg,3),rd(r.xa,3),rd(r.dc,1)],rs=[rd(a.s_fast),rd(a.s_slow)],
      cb=[rd(v,1) for v in CB.loc[c][list(CBW)+['total']]],gap=[rd(d.xgi5[c]),rd(d.gap[c])]))
fx=[]
for r in F.itertuples():
    lh=mixed(ctx,r.home_team,r.away_team,1); la=mixed(ctx,r.away_team,r.home_team,0); w_=WDL.get((r.home_team,r.away_team))
    fx.append([int(r.gameweek),tid[r.home_team],tid[r.away_team],r.kickoff_time,None if not r.finished else int(r.home_score),None if not r.finished else int(r.away_score),rd(lh),rd(la),None if not r.finished else xg_(r.home_expected_goals_xg,r.gameweek,r.home_team),None if not r.finished else xg_(r.away_expected_goals_xg,r.gameweek,r.away_team)]+([[rd(v,3) for v in w_]] if w_ else []))
# ---- Premier League head to head since 2019/20
h2h=[]; now={x['code'] for x in cur['teams']}
PAST=load_past(); pf=PAST[PAST.season<'2019-20'].drop_duplicates(['season','fixture']) # seasons before the fixture files start
for r in pf.itertuples():
    a,b_=(r.team_code,r.opp_code) if r.home else (r.opp_code,r.team_code)
    if a in now and b_ in now: h2h.append([r.season,r.kick[:10],tid[a],tid[b_],int(r.hs),int(r.as_)])
for f in sorted(glob.glob(f'{DD}/h2h/*-fixtures.csv')):
    s=os.path.basename(f)[:7]; T=pd.read_csv(f.replace('fixtures','teams')); cd=dict(zip(T.id,T.code)); x=pd.read_csv(f).dropna(subset=['team_h_score'])
    for r in x.itertuples():
        a,b_=cd.get(r.team_h),cd.get(r.team_a)
        if a in now and b_ in now: h2h.append([s,str(r.kickoff_time)[:10],tid[a],tid[b_],int(r.team_h_score),int(r.team_a_score)])
bt=json.load(open(f'{OUT}/bt.json')); bk=pd.read_pickle(f'{OUT}/bt26.pkl'); wk=bk[bk.ps>=.6].groupby('gw' if 'gw' in bk else 't').apply(lambda g:pd.Series(dict(m=np.sqrt(((g.x-g.pts)**2).mean()),f=np.sqrt(((g.ep-g.pts)**2).mean())))).reset_index()
def cal(c,y):
    k=pd.cut(bk[c],[0,.05,.1,.2,.3,.4,.5,.6,.7,.8,.9,1.01],right=False); g=pd.DataFrame(dict(p=bk[c],y=y*1.)).groupby(k,observed=True).agg(p=('p','mean'),y=('y','mean'),n=('y','size')); return [[rd(a,3),rd(b,3),int(n)] for a,b,n in g.values if n>=40]
bk['pg']=1-np.exp(-bk.eg); bk['pa']=1-np.exp(-bk.ea)
top=[]
for tt,g in bk.reset_index(drop=True).groupby('t'):
    a=g.loc[g.x.idxmax()]; f=g.loc[g.ep.idxmax()]; top.append([int(tt-off),a.web_name,rd(a.x,1),int(a.pts),f.web_name,int(f.pts)])
st=bk[bk.ps>=.6]; rm=lambda d,c:rd(np.sqrt(((d[c]-d.pts)**2).mean()))
bypos=[[p,len(d),rm(d,'x'),rm(d,'ep'),rd((d.x-d.pts).mean())] for p,d in st.groupby('pos')]; byprice=[[lab,len(d),rm(d,'x'),rm(d,'ep'),rd((d.x-d.pts).mean())] for lab,lo,hi in (('Under £5.5m',0,5.45),('£5.5m to £7.9m',5.45,7.95),('£8.0m and over',7.95,99)) for d in [st[(st.cost>lo)&(st.cost<=hi)]]]
br=lambda c,y:[rd(((bk[c]-y)**2).mean(),4),rd(((y.mean()-y)**2).mean(),4)]
brier=dict(start=br('ps',bk.start*1.),full90=br('p90',(bk.mins>=90)*1.),goal=br('pg',(bk.g>0)*1.),assist=br('pa',(bk.a>0)*1.),cleansheet=br('pcs',(bk.cs>0)*1.),defcon=br('pdc',(bk.dc>=bk.pos.map(dict(GKP=999,DEF=10,MID=12,FWD=12)))*1.))
acc=dict(bypos=bypos,byprice=byprice,brier=brier,train=bt['train'],test=bt['test'],weeks=[[int(a-off),rd(m_),rd(f_)] for a,m_,f_ in wk.values],cal=dict(full=cal('p90',bk.mins>=90),start=cal('ps',bk.start),goal=cal('pg',bk.g>0),assist=cal('pa',bk.a>0),cs=cal('pcs',bk.cs>0),dc=cal('pdc',bk.dc>=bk.pos.map(dict(GKP=999,DEF=10,MID=12,FWD=12)))),caps=top)
data=dict(v=1,built=datetime.now(timezone.utc).isoformat(timespec='seconds'),snap=snap,next=NX,hz=HZ,cover=[len(COV),int(F.finished.sum())*2],events=[[e['id'],e['deadline_time'],e['average_entry_score']] for e in cur['events']],chips=[[c['name'],c['start_event'],c['stop_event']] for c in cur['chips']],
  rules=dict(cap=cur['game_settings']['max_extra_free_transfers']+1,club=cur['game_settings']['squad_team_limit'],fee=cur['game_settings']['transfers_sell_on_fee'],scoring={k:v for k,v in cur['game_config']['scoring'].items() if not k.startswith('mng') and v not in (0,)}),
  teams=[dict(id=x['id'],c=x['code'],n=x['name'],s=x['short_name'],att=rd(tm['att'][x['code']],3),dfn=rd(tm['dfn'][x['code']],3),odc=rd(ctx['odc'].get(x['code'],1),3)) for x in cur['teams']],mu=rd(tm['mu'],3),ha=rd(tm['home'],3),nb=misc['nb'],bps=BP,submin=rd(mm['submin'],1),
  players=players,fx=fx,acc=acc,cbw=CBW,**(dict(top=TOP) if TOP else {}),**(dict(odds=ODDS) if ODDS else {}))
json.dump(data,open(f'{APP}/data.json','w'),separators=(',',':'),ensure_ascii=False,default=lambda o:o.item()); json.dump(dict(cols='gw opp home mins start g a xg xa cs gc dc sv bonus yc pts shots sot box kp bcm pk'.split(),p=hist,h2h=h2h),open(f'{APP}/hist.json','w'),separators=(',',':'),default=lambda o:o.item())
# ---- every earlier Premier League appearance of this season's players, for their long-term record
cn={}; mt=rcsv(f'{PD}/master_team_list.csv'); SH={'Swansea':'SWA','Stoke':'STK','West Brom':'WBA','Huddersfield':'HUD','Cardiff':'CAR','Watford':'WAT','Middlesbrough':'MID','Norwich':'NOR','Sheffield Utd':'SHU','Hull':'HUL'}
for s in SEASONS:
    rw=rcsv(f'{PD}/{s}-players_raw.csv'); t2=rw.groupby('team').team_code.agg(lambda x:x.mode()[0]).to_dict(); tf=f'{PD}/{s}-teams.csv'
    if os.path.exists(tf):
        for x in rcsv(tf).itertuples(): cn[int(x.code)]=[x.short_name,x.name]
    else:
        for x in mt[mt.season==s].itertuples():
            if x.team in t2: cn.setdefault(int(t2[x.team]),[SH.get(x.team_name,x.team_name[:3].upper()),x.team_name])
pp=PAST[(PAST.mins>0)&PAST.code.isin(P.index)]; log={}
for c,g in pp.groupby('code'): log[EL[c]['id']]=[[SEASONS.index(r.season),int(r.gw),int(r.opp_code),int(r.home),int(r.mins),int(r.g),int(r.a),int(r.cs),int(r.pts)] for r in g.itertuples()]
used={r[2] for l in log.values() for r in l}; json.dump(dict(cols='season gw opp home mins g a cs pts'.split(),seasons=SEASONS,clubs={k:v for k,v in cn.items() if k in used},p=log),open(f'{APP}/past.json','w'),separators=(',',':'),ensure_ascii=False)
if __name__=='__main__':
    print('past',len(log),'players',sum(map(len,log.values())),'appearances',os.path.getsize(f'{APP}/past.json'),'bytes'); print(len(players),os.path.getsize(f'{APP}/data.json'),os.path.getsize(f'{APP}/hist.json'),'BPS',BP)
    T={x['code']:x['short_name'] for x in cur['teams']}; s=q0.copy(); s['n']=s.code.map(lambda c:EL[c]['web_name']); s['tm']=s.code.map(P.team_code).map(T); s['o']=s.opp.map(T); s['cost']=s.code.map(P.cost); s['own']=s.code.map(P.own); s['ep']=s.code.map(P.ep); s['pos']=s.code.map(P.pos)
    print(s.sort_values('x',ascending=False)[['n','tm','pos','o','home','cost','own','ps','p90','eg','ea','pcs','pdc','bon','x','ep']].head(30).round(2).to_string())
    k=q0.groupby(q0.code.map(P.team_code)).agg(eg=('eg','sum'),lf=('lf','first')); print('team goal coherence (sum of player goals / team goals):',(k.eg/k.lf).describe().round(3).to_dict())
    print(sorted([(rd(tm['att'][c]),rd(tm['dfn'][c]),T[c]) for c in live],reverse=True))
    cc=CB.join(P[['web_name','own','cost','pos']]); print(cc[cc.own<10].sort_values('total',ascending=False).head(12).round(1).to_string())
