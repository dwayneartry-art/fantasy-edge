"""Second round of factor tests (first round: factors.py). Do deeper match stats, tiredness, absences, match-ups or the crowd explain
what the forecast got wrong? Learnt on 2025/26, judged on 2026/27, using only what was known before each deadline."""
import warnings; warnings.filterwarnings('ignore')
from backtest import *
import glob
C=f"{os.environ.get('FE_DATA','/home/claude/data')}/core/data"
def opta():
    """One row per player-match in every competition, with shots, box touches and chances created."""
    r=[];fx=[]
    for s,y in (('25','2025-2026'),('26','2026-2027')):
        for gw in range(1,39):
            p=f'{C}/{y}/By Gameweek/GW{gw}'
            if not os.path.exists(p+'/fixtures.csv'): continue
            f=pd.read_csv(p+'/fixtures.csv'); f['season']=s; f['gw']=gw; fx.append(f[['season','gw','match_id','kickoff_time','home_team','away_team','finished','tournament']])
            if not os.path.exists(p+'/playermatchstats.csv'): continue
            q=pd.read_csv(p+'/playermatchstats.csv')
            if not len(q): continue
            pl=pd.read_csv(p+'/players.csv').drop_duplicates('player_id').set_index('player_id'); q['code']=q.player_id.map(pl.player_code); q['team_code']=q.player_id.map(pl.team_code); q['season']=s; q['gw']=gw
            r.append(q[['season','gw','match_id','code','team_code','minutes_played','total_shots','shots_on_target','touches_opposition_box','chances_created','xgot','xg']])
    q=pd.concat(r); q=q[q.code.notna()&(q.minutes_played>0)]; q.iloc[:,6:]=q.iloc[:,6:].fillna(0); f=pd.concat(fx).drop_duplicates('match_id'); f['kick']=pd.to_datetime(f.kickoff_time,utc=True,errors='coerce',format='mixed'); return q.merge(f[['match_id','kick','tournament']],on='match_id',how='left'),f
def build(q):
    O,FX=opta(); O['t']=O.gw.astype(int)+np.where(O.season=='26',off,0); pr=O[O.tournament=='prem']
    tc=pm.drop_duplicates(['code','t']).set_index(['code','t']).team_code; q=q.copy(); q['team_code']=[tc.get((c,t)) for c,t in zip(q.code,q.t)]; q['kick']=pd.to_datetime([k for k in q.merge(pm[['code','t','opp_code','kick']].drop_duplicates(['code','t','opp_code']),left_on=['code','t','opp'],right_on=['code','t','opp_code'],how='left').kick],utc=True,errors='coerce',format='mixed')
    # team match times in any competition
    tt=pd.concat([FX[['kick','home_team']].rename(columns={'home_team':'tm'}),FX[['kick','away_team']].rename(columns={'away_team':'tm'})]).dropna().sort_values('kick'); times={int(a):g.kick.values for a,g in tt.groupby('tm')}
    def rest(tm,k):
        v=times.get(int(tm)) if tm==tm else None
        if v is None or pd.isna(k): return 7.,0
        k=np.datetime64(k.tz_convert(None)); v=v.astype('datetime64[ns]'); b=v[v<k-np.timedelta64(6,'h')]; return (min(14.,(k-b[-1])/np.timedelta64(1,'D')) if len(b) else 14.), int(((k-b)<np.timedelta64(15,'D')).sum())
    R1=[rest(a,k) for a,k in zip(q.team_code,q.kick)]; R2=[rest(a,k) for a,k in zip(q.opp,q.kick)]; q['rest']=[a for a,_ in R1]; q['load']=[b for _,b in R1]; q['orest']=[a for a,_ in R2]; q['short']=(q.rest<3.6)*1.; q['oshort']=(q.orest<3.6)*1.; q['restd']=(q.rest.clip(upper=7)-q.orest.clip(upper=7))
    # his own minutes in cups and Europe in the five days before
    o2=O[O.tournament!='prem'].dropna(subset=['kick']); mid={c:(g.kick.values.astype('datetime64[ns]'),g.minutes_played.values) for c,g in o2.groupby('code')}
    def midm(c,k):
        v=mid.get(c)
        if v is None or pd.isna(k): return 0.
        k=np.datetime64(k.tz_convert(None)); i=(v[0]<k)&(v[0]>k-np.timedelta64(5,'D')); return float(v[1][i].sum())/90
    q['midmins']=[midm(c,k) for c,k in zip(q.code,q.kick)]
    out=[]
    for t,g in q.groupby('t'):
        g=g.copy(); H=pr[pr.t<t]; w=.5**((t-H.t)/10.); n=(H.minutes_played/90*w).groupby(H.code).sum()
        for k,c in (('shots','total_shots'),('sot','shots_on_target'),('box','touches_opposition_box'),('kp','chances_created'),('xgot','xgot')):
            s=(H[c]*w).groupby(H.code).sum(); pos=g.pos; base=(s/n).replace([np.inf],np.nan); v=g.code.map(s).fillna(0); nn=g.code.map(n).fillna(0); m=g.code.map(base).groupby(g.pos).transform('median'); g[k]=(v+4*m)/(nn+4)
        # clubs: box touches and shots on target allowed, against the league average
        I=H.merge(pm[['code','t','opp_code']].drop_duplicates(['code','t']),on=['code','t'],how='inner'); w2=.5**((t-I.t)/8.)
        for k,c in (('obox','touches_opposition_box'),('oxgot','xgot')): s=(I[c]*w2).groupby(I.opp_code).sum(); a=(w2*0+1)*w2; nm=I.assign(w=w2).drop_duplicates(['opp_code','t']).groupby('opp_code').w.sum(); z=(s/nm); g[k]=g.opp.map(z/z.mean()-1).fillna(0)
        # which positions this opponent lets chances to
        J=pm[(pm.t<t)&(pm.mins>0)]; w3=.5**((t-J.t)/12.); J=J.assign(v=(J.xg*4+J.xa*3)*w3,w=w3); a=J.groupby(['opp_code','pos']).v.sum().unstack().fillna(0); sh=a.div(a.sum(1),axis=0); d=sh.div(sh.mean(),axis=1)-1; nn=J.drop_duplicates(['opp_code','t']).groupby('opp_code').w.sum(); d=d.mul(nn/(nn+6),axis=0); g['posleak']=[d.get(p,pd.Series(dtype=float)).get(o,0.) for p,o in zip(g.pos,g.opp)]
        # who is missing: share of regular defenders' and keepers' minutes out for the opponent, and of attacking output out for his own club
        A=pre[pre.t==t].drop_duplicates('code').set_index('code'); J=pm[(pm.t<t)&(pm.t>=t-8)]; mn=J.groupby('code').mins.sum(); gi=(J.xg*4+J.xa*3).groupby(J.code).sum(); A['m']=mn.reindex(A.index).fillna(0); A['gi']=gi.reindex(A.index).fillna(0); A['outp']=1-A.chance/100; df=A[A.pos.isin(['GKP','DEF'])]; od=(df.m*df.outp).groupby(df.team_code).sum()/df.groupby('team_code').m.sum(); oa=(A.gi*A.outp).groupby(A.team_code).sum()/A.groupby('team_code').gi.sum(); g['odefout']=g.opp.map(od).fillna(0); g['attout']=g.team_code.map(oa).fillna(0)
        for k in ('own','cost'): g['l'+k]=np.log(A[k].reindex(g.code).clip(lower=.1)).values
        g['owndev']=g.lown-g.groupby('pos').lown.transform('mean'); g['epd']=(g.ep-g.x); g['windiff']=g.lf-g.la; out.append(g)
    q=pd.concat(out); 
    for k in ('shots','sot','box','kp','xgot'): q[k+'_r']=q[k]-q.groupby(['t','pos'])[k].transform('mean')
    return q
NAMES=dict(shots_r='Shots per game',sot_r='Shots on target per game',box_r='Touches in the box per game',kp_r='Chances created per game',xgot_r='Quality of shots on target',obox='Box touches the opponent allows',oxgot='Shot quality the opponent allows',posleak="Opponent leaks chances to his position",odefout="Opponent's regular defenders missing",attout="His club's attackers missing",rest='Days of rest',short='Short rest (under 4 days)',oshort='Opponent on short rest',restd='More rest than opponent',load='Club matches in last 15 days',midmins='His cup minutes in the 5 days before',windiff='Forecast margin of victory',owndev='Ownership (the crowd)',lcost='Price',epd="FPL's own forecast is higher than ours")
def table(d,names=NAMES):
    tr,te=d[d.s==25],d[d.s==26]; rm=lambda e:float(np.sqrt((e**2).mean())); rows=[]
    for k,nm in names.items():
        m,sd=tr[k].mean(),tr[k].std()+1e-9; x=(tr[k]-m)/sd; xt=(te[k]-m)/sd; b=(x*tr.y).sum()/((x**2).sum()); se=tr.y.std()/np.sqrt((x**2).sum()); b2=(xt*te.y).sum()/((xt**2).sum()); se2=te.y.std()/np.sqrt((xt**2).sum()); rows.append((nm,round(b,3),round(b/se,1),round(b2,3),round(b2/se2,1),round(1e3*(rm(te.y-b*xt)-rm(te.y)),1)))
    return pd.DataFrame(rows,columns=['factor','25/26 effect','z','26/27 effect','z2','RMSE change x1000'])
if __name__=='__main__':
    q=pd.read_pickle(f'{OUT}/q1.pkl'); d=build(q); d=d[d.ps>=.6]; d['y']=d.pts-d.x; d.to_pickle(f'{OUT}/signals.pkl'); print(len(d)); pd.set_option('display.width',200)
    for lab,z in (('all likely starters',d),('midfielders and forwards',d[d.pos.isin(['MID','FWD'])]),('defenders and keepers',d[d.pos.isin(['GKP','DEF'])])): print('\n==',lab,len(z[z.s==25]),len(z[z.s==26])); print(table(z).to_string(index=False))
