"""Betting odds, turned into fair chances. Source: the free files on football-data.co.uk (England, Premier League).
Writes odds/matches.json: for every match the chance of a home win, draw, away win and more than 2.5 goals, with the bookmakers' margin removed.
Only these chances are kept, never the prices. 'early' is from a day or two before the match, which is what we would know before a deadline. 'close' is at kick-off,
kept for comparison only: using it to judge a forecast would be cheating.
Usage: python3 odds.py [folder with E0-2526.csv, E0-2627.csv and fixtures.csv, instead of downloading]"""
import csv,io,json,os,re,sys,time,urllib.request
from datetime import datetime,timezone
FILE=os.environ.get('FE_ODDS') or os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','odds','matches.json'); B='https://www.football-data.co.uk/'
SRC={'2025-26':B+'mmz4281/2526/E0.csv','2026-27':B+'mmz4281/2627/E0.csv','next':B+'fixtures.csv'}
# club names there, and the FPL club codes that stay the same from season to season
CLUB={'Arsenal':3,'Aston Villa':7,'Bournemouth':91,'Brentford':94,'Brighton':36,'Burnley':90,'Chelsea':8,'Coventry':9,'Crystal Palace':31,'Everton':11,'Fulham':54,'Hull':88,'Ipswich':40,'Leeds':2,'Liverpool':14,'Man City':43,'Man United':1,'Newcastle':4,"Nott'm Forest":17,'Sunderland':56,'Tottenham':6,'West Ham':21,'Wolves':39}
def fair(o):
    """Chances without the margin. Power method: it takes more of the margin from outsiders, as bookmakers do."""
    if not all(1.005<v<200 for v in o): return None
    p=[1/v for v in o]; s=sum(p)
    if not .97<s<1.25: return None
    lo,hi=.5,2.
    for _ in range(50):
        k=(lo+hi)/2
        if sum(v**k for v in p)>1: lo=k
        else: hi=k
    q=[v**k for v in p]; s=sum(q); return [v/s for v in q]
def num(v):
    try: return float(v)
    except (TypeError,ValueError): return 0.
def chances(r,c):
    """c: '' for the early prices, 'C' for closing ones. The market average first, then single bookmakers."""
    w=next((f for b in ('Avg','PS','B365','Max') for f in [fair([num(r.get(f'{b}{c}{x}')) for x in 'HDA'])] if f),None); g=next((f for b in ('Avg','P','B365','Max') for f in [fair([num(r.get(f'{b}{c}>2.5')),num(r.get(f'{b}{c}<2.5'))])] if f),None)
    return [round(v,4) for v in w]+[round(g[0],4)] if w and g else None
def read(text,season=None):
    out={}; lost=set()
    for r in csv.DictReader(io.StringIO(text)):
        r={(k or '').strip().lstrip('\ufeffï»¿'):(v or '').strip() for k,v in r.items() if isinstance(v,(str,type(None)))}
        if r.get('Div')!='E0': continue
        h,a=CLUB.get(r.get('HomeTeam')),CLUB.get(r.get('AwayTeam')); m=re.fullmatch(r'(\d\d)/(\d\d)/(\d{4}|\d\d)',r.get('Date',''))
        if not h or not a: lost|={str(r.get(k))[:30] for k in ('HomeTeam','AwayTeam') if not CLUB.get(r.get(k))}; continue
        if not m: continue
        d=f"{m[3] if len(m[3])==4 else '20'+m[3]}-{m[2]}-{m[1]}"; e,c=chances(r,''),chances(r,'C')
        if e or c: out[f'{h}-{a}']=dict(d=d,**(dict(early=e) if e else {}),**(dict(close=c) if c else {}))
    if lost: print('clubs not recognised:',sorted(lost))
    return out
def get(k,folder):
    if folder: return open(os.path.join(folder,{'2025-26':'E0-2526.csv','2026-27':'E0-2627.csv','next':'fixtures.csv'}[k]),encoding='latin-1').read()
    for i in range(3):
        try: return urllib.request.urlopen(urllib.request.Request(SRC[k],headers={'User-Agent':'fantasy-edge (personal FPL helper)'}),timeout=40).read(4_000_000).decode('latin-1')
        except Exception as e: print(k,type(e).__name__,e); time.sleep(5)
    return None
def main(folder=None):
    old=json.load(open(FILE)) if os.path.exists(FILE) else {}; new=dict(seasons=dict(old.get('seasons',{}))); now=datetime.now(timezone.utc).isoformat(timespec='seconds')
    for s in ('2025-26','2026-27'):
        if s=='2025-26' and len(new['seasons'].get(s,{}))==380: continue # finished: never downloaded again
        t=get(s,folder); z=read(t) if t else {}
        if len(z)>=len(new['seasons'].get(s,{})): new['seasons'][s]=z
    t=get('next',folder); z=read(t) if t else None; was=old.get('next',{}); new['next']={k:dict(v,seen=was[k]['seen'] if k in was and was[k].get('early')==v.get('early') else now) for k,v in z.items() if v.get('early')} if z is not None else was
    print({s:(len(v),sum('early' in m for m in v.values()),sum('close' in m for m in v.values())) for s,v in new['seasons'].items()},'next',len(new['next']))
    if new=={k:old.get(k) for k in new}: print('nothing new'); return
    new['source']='football-data.co.uk, market average, margin removed'; new['at']=now; os.makedirs(os.path.dirname(FILE),exist_ok=True)
    L=lambda d:'{\n'+',\n'.join(f'  {json.dumps(k)}: {json.dumps(v)}' for k,v in d.items())+'\n }'
    open(FILE,'w').write('{\n "source": '+json.dumps(new['source'])+',\n "at": '+json.dumps(new['at'])+',\n "next": '+L(new['next'])+',\n "seasons": {\n'+',\n'.join(f' {json.dumps(s)}: {L(v)}' for s,v in new['seasons'].items())+'\n }\n}\n'); json.load(open(FILE))
if __name__=='__main__': main(sys.argv[1] if len(sys.argv)>1 else None)
