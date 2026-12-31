"""Builds one tidy table of player-matches and one of pre-deadline snapshots.
Sources: FPL API snapshots archived at randdalf/fplcache; vaastav/Fantasy-Premier-League (2025/26 match rows);
olbauday/FPL-Core-Insights (2026/27 match rows, fixtures, penalties, match xG)."""
import lzma, json, glob, os, sys, re
from datetime import datetime, timezone
import pandas as pd, numpy as np
D=os.environ.get('FE_DATA','/home/claude/data'); OUT=os.environ.get('FE_OUT','/home/claude/fe/work'); os.makedirs(OUT,exist_ok=True)
POS={1:'GKP',2:'DEF',3:'MID',4:'FWD'}

def snaps():
    r=[]
    for f in glob.glob(f'{D}/fplcache/cache/*/*/*/*.json.xz'):
        y,m,d,h=f.split('/')[-4:]; h=h[:4]
        r.append((datetime(int(y),int(m),int(d),int(h[:2]),int(h[2:]),tzinfo=timezone.utc),f))
    return sorted(r)
def load(f): return json.load(lzma.open(f))
S=snaps(); latest=S[-1]; print('latest snapshot',latest[0])

def season_deadlines(js): return {e['id']:datetime.fromisoformat(e['deadline_time'].replace('Z','+00:00')) for e in js['events']}
def pre(season,js):
    rows=[]
    for gw,dl in season_deadlines(js).items():
        c=[s for s in S if s[0]<dl and (dl-s[0]).days<4]
        if not c: continue
        if dl>datetime.now(timezone.utc) and gw!=NEXT: continue
        t,f=c[-1]; j=load(f); nx=[e['id'] for e in j['events'] if e['is_next']]
        if nx!=[gw]: print('skip',season,gw,nx); continue
        for e in j['elements']:
            rows.append(dict(season=season,gw=gw,snap=t.isoformat(),code=e['code'],id=e['id'],pos=POS.get(e['element_type']),team_code=e['team_code'],web_name=e['web_name'],status=e['status'],
              chance=e['chance_of_playing_next_round'],news=e['news'],ep=float(e['ep_next'] or 0),cost=e['now_cost']/10,own=float(e['selected_by_percent']),pen=e['penalties_order'],ck=e['corners_and_indirect_freekicks_order'],fk=e['direct_freekicks_order']))
    return rows
cur=load(latest[1]); NEXT=[e['id'] for e in cur['events'] if e['is_next']][0]; json.dump(cur,open(f'{OUT}/current.json','w'))
# last season's calendar comes from its final snapshot
last=[s for s in S if s[0]<datetime(2026,6,1,tzinfo=timezone.utc)][-1]; lj=load(last[1])
P=pd.DataFrame(pre('25',lj)+pre('26',cur)); P=P[P.pos.notna()]
P['chance']=P.chance.fillna(100.0); P.loc[P.status.isin(['u','n']),'chance']=0
P.to_csv(f'{OUT}/pre.csv',index=False); print('pre',P.groupby('season').gw.agg(['min','max','nunique']))

# ---- 2025/26 player matches (one row per fixture)
m=pd.read_csv(f'{D}/merged_2025-26.csv',on_bad_lines='skip'); id2code={e['id']:e['code'] for e in lj['elements']}; id2team={t['id']:t['code'] for t in lj['teams']}
m=m[m.position.isin(['GK','GKP','DEF','MID','FWD'])]; m['pos']=m.position.replace('GK','GKP')
nm={t['name']:t['code'] for t in lj['teams']}
a=pd.DataFrame(dict(season='25',gw=m['round'],code=m.element.map(id2code),pos=m.pos,team_code=m.team.map(nm),opp_code=m.opponent_team.map(id2team),home=m.was_home.astype(str).str.lower().eq('true').astype(int),kick=m.kickoff_time,
  mins=m.minutes,start=m.starts,g=m.goals_scored,a=m.assists,xg=m.expected_goals,xa=m.expected_assists,cs=m.clean_sheets,gc=m.goals_conceded,xgc=m.expected_goals_conceded,sv=m.saves,ps=m.penalties_saved,pm=m.penalties_missed,yc=m.yellow_cards,rc=m.red_cards,og=m.own_goals,bonus=m.bonus,bps=m.bps,dc=m.defensive_contribution,pts=m.total_points,
  hs=m.team_h_score,as_=m.team_a_score,xmatch=m.fixture))
print('25 rows',len(a),'missing code',a.code.isna().sum(),'team',a.team_code.isna().sum())
# ---- 2026/27
rows=[];fx=[]
C=f'{D}/core/data/2026-2027/By Gameweek/GW'
code={e['id']:e['code'] for e in cur['elements']}
for gw in range(1,39):
    f=pd.read_csv(f'{C}{gw}/fixtures.csv'); f=f[f.tournament=='prem'] if 'tournament' in f else f
    fx.append(f[['gameweek','kickoff_time','home_team','away_team','home_score','away_score','finished','home_expected_goals_xg','away_expected_goals_xg','home_team_elo','away_team_elo']])
F=pd.concat(fx).drop_duplicates(['home_team','away_team']); F.to_csv(f'{OUT}/fix26.csv',index=False); print('26 fixtures',len(F),F.finished.sum())
done=sorted(F[F.finished==True].gameweek.unique())
for gw in done:
    g=pd.read_csv(f'{C}{gw}/player_gameweek_stats.csv'); pl=pd.read_csv(f'{C}{gw}/players.csv').set_index('player_id')
    f=F[(F.gameweek==gw)&(F.finished==True)]
    opp={r.home_team:(r.away_team,1,r.home_score,r.away_score,r.kickoff_time) for r in f.itertuples()}|{r.away_team:(r.home_team,0,r.home_score,r.away_score,r.kickoff_time) for r in f.itertuples()}
    g['team_code']=g.id.map(pl.team_code); g['pos']=g.id.map(pl.position).map({'Goalkeeper':'GKP','Defender':'DEF','Midfielder':'MID','Forward':'FWD'}); g['code']=g.id.map(pl.player_code)
    g=g[g.team_code.isin(opp)]
    o=g.team_code.map(opp)
    rows.append(pd.DataFrame(dict(season='26',gw=gw,code=g.code,pos=g.pos,team_code=g.team_code,opp_code=[x[0] for x in o],home=[x[1] for x in o],kick=[x[4] for x in o],mins=g.minutes,start=g.starts,g=g.goals_scored,a=g.assists,xg=g.expected_goals,xa=g.expected_assists,cs=g.clean_sheets,gc=g.goals_conceded,xgc=g.expected_goals_conceded,sv=g.saves,ps=g.penalties_saved,pm=g.penalties_missed,yc=g.yellow_cards,rc=g.red_cards,og=g.own_goals,bonus=g.bonus,bps=g.bps,dc=g.defensive_contribution,pts=g.event_points,tp=g.total_points,hs=[x[2] for x in o],as_=[x[3] for x in o],xmatch=0)))
b=pd.concat(rows)
# integrity: season totals rebuilt from match rows vs the official totals
tot=b.groupby("code")[["mins","g","a","start"]].sum(); off=pd.DataFrame(cur["elements"]).set_index("code")[["minutes","goals_scored","assists","starts","total_points"]]
j=tot.join(off,how='inner'); 
print('totals mismatch mins',(j.mins!=j.minutes).sum(),'goals',(j.g!=j.goals_scored).sum(),'assists',(j.a!=j.assists).sum(),'starts',(j.start!=j.starts).sum(),'of',len(j))
print('pts sum check', (b.groupby('code').pts.sum()-off.total_points).dropna().abs().describe())
pm=pd.concat([a,b.drop(columns='tp')]); pm.to_csv(f'{OUT}/pm.csv',index=False)
# penalties taken per player-match
pen=[]
for s,y in (('25','2025-2026'),('26','2026-2027')):
    for gw in range(1,39):
        p=f'{D}/core/data/{y}/By Gameweek/GW{gw}/playermatchstats.csv'
        if not os.path.exists(p): continue
        q=pd.read_csv(p); 
        if 'penalties_scored' not in q or not len(q): continue
        q=q[q.match_id.astype(str).str.contains('prem')]; pl=pd.read_csv(p.replace('playermatchstats','players')).set_index('player_id').player_code
        q['n']=q.penalties_scored.fillna(0)+q.penalties_missed.fillna(0); q=q[q.n>0]
        for r in q.itertuples(): pen.append((s,gw,pl.get(r.player_id),r.n,r.penalties_scored))
cov=[]
for gw in done:
    q=pd.read_csv(f'{C}{gw}/playermatchstats.csv'); q=q[q.match_id.astype(str).str.contains('prem')]; tc=q.player_id.map(pd.read_csv(f'{C}{gw}/players.csv').set_index('player_id').team_code).dropna().astype(int); cov+=[('26',gw,t) for t,n in tc.value_counts().items() if n>8]
pd.DataFrame(cov,columns=['season','gw','team']).to_csv(f'{OUT}/shotcov.csv',index=False); print('team-matches with shot detail',len(cov),'of',int(F.finished.sum())*2)
pd.DataFrame(pen,columns=['season','gw','code','taken','scored']).to_csv(f'{OUT}/pens.csv',index=False); print('pens',len(pen),sum(p[3] for p in pen),sum(p[4] for p in pen))
