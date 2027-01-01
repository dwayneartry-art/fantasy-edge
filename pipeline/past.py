"""Every FPL appearance since 2016/17, joined to this season's players by their permanent code.
Source: vaastav/Fantasy-Premier-League (MIT). Used for each player's long-term record, and to test whether past meetings predict points."""
import os, pandas as pd, numpy as np
D=os.environ.get('FE_DATA','/home/claude/data')+'/past'
SEASONS=['2016-17','2017-18','2018-19','2019-20','2020-21','2021-22','2022-23','2023-24','2024-25','2025-26']
PT={1:'GKP',2:'DEF',3:'MID',4:'FWD'}
def read(f):
    for enc in ('utf-8','latin-1'):
        try: return pd.read_csv(f,encoding=enc,on_bad_lines='skip',low_memory=False)
        except UnicodeDecodeError: pass
def load_past(seasons=SEASONS):
    out=[]
    for s in seasons:
        m=read(f'{D}/{s}-merged_gw.csv'); r=read(f'{D}/{s}-players_raw.csv'); r=r[r.element_type.isin(PT)]
        code=dict(zip(r.id,r.code)); pos=dict(zip(r.id,r.element_type.map(PT))); t2c=r.groupby('team').team_code.agg(lambda x:x.mode()[0]).to_dict()
        m=m[m.element.isin(code)]; rd=m['round'] if 'round' in m else m['GW']; hm=m.was_home.astype(str).str.lower().eq('true').astype(int)
        q=pd.DataFrame(dict(season=s,gw=rd.astype(int),kick=m.kickoff_time,code=m.element.map(code),pos=m.element.map(pos),fixture=m.fixture,opp_code=m.opponent_team.map(t2c),home=hm,mins=m.minutes.astype(int),g=m.goals_scored.astype(int),a=m.assists.astype(int),cs=m.clean_sheets.astype(int),pts=m.total_points.astype(int),bonus=m.bonus.astype(int),hs=m.team_h_score,as_=m.team_a_score))
        q['xg']=pd.to_numeric(m.expected_goals,errors='coerce') if 'expected_goals' in m else np.nan; q['xa']=pd.to_numeric(m.expected_assists,errors='coerce') if 'expected_assists' in m else np.nan
        # the club he played for that day is the other side of the fixture, which stays right when he moves in January
        side=q.groupby(['fixture','home']).opp_code.agg(lambda x:x.mode()[0]).to_dict(); q['team_code']=[side.get((f,1-h)) for f,h in zip(q.fixture,q.home)]
        q=q.drop_duplicates(['season','code','fixture']); out.append(q)
    p=pd.concat(out); p['kick']=p.kick.astype(str); return p.sort_values('kick').reset_index(drop=True)
if __name__=='__main__':
    p=load_past(); print(p.groupby('season').agg(rows=('pts','size'),apps=('mins',lambda x:(x>0).sum()),players=('code','nunique'),pts=('pts','sum'),g=('g','sum'),noteam=('team_code',lambda x:x.isna().sum()),noopp=('opp_code',lambda x:x.isna().sum())))
    # goals credited to players can't exceed the scorelines
    for s,q in p.groupby('season'):
        f=q.drop_duplicates('fixture'); t=q.groupby('season').g.sum().iloc[0]; r=read(f'{D}/{s}-players_raw.csv'); j=q.groupby('code').agg(g=('g','sum'),pts=('pts','sum')).join(r.drop_duplicates('code').set_index('code')[['goals_scored','total_points']]); print(s,'goals',t,'scoreline goals',int((f.hs+f.as_).sum()),'players whose points do not add up',int((j.pts!=j.total_points).sum()),'goals',int((j.g!=j.goals_scored).sum()),'of',len(j))
