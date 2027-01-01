"""Saves FPL's current public data next to the archived snapshots, so every refresh starts from live prices and flags."""
import json, lzma, os, urllib.request
from datetime import datetime, timezone
D=os.environ.get('FE_DATA','/home/claude/data'); now=datetime.now(timezone.utc)
b=urllib.request.urlopen(urllib.request.Request('https://fantasy.premierleague.com/api/bootstrap-static/',headers={'user-agent':'fantasy-edge (personal FPL helper)'}),timeout=30).read(); j=json.loads(b)
assert len(j['elements'])>500 and len(j['events'])==38 and all(30<=e['now_cost']<=200 for e in j['elements'])
f=f'{D}/fplcache/cache/{now.year}/{now.month}/{now.day}/{now:%H%M}.json.xz'; os.makedirs(os.path.dirname(f),exist_ok=True); lzma.open(f,'wb').write(b); print('live FPL snapshot',now.isoformat(timespec='seconds'))
