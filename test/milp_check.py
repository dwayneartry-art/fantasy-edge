"""Compares the app's squad builder and transfer search with an exact mixed-integer solver on the same objective."""
import json,subprocess,numpy as np,sys
from scipy.optimize import milp,LinearConstraint,Bounds
from scipy.sparse import lil_matrix
D=json.load(open('/home/claude/fe/app/data.json')); PL=[p for p in D['players'] if max(p['x'])>.3 or p['cost']<=42]; n=len(PL); ix={p['id']:i for i,p in enumerate(PL)}
def solve(H,budget=None,cur=None,bank=0,nt=None,lock=()):
    # vars: squad s[n], start y[h][n], captain c[h][n]
    N=n*(1+2*H); c=np.zeros(N)
    for h in range(H):
        for i,p in enumerate(PL): c[n+h*n+i]=-p['x'][h]; c[n+H*n+h*n+i]=-p['x'][h]
    A=[];lo=[];hi=[]
    def add(row,l,u): A.append(row);lo.append(l);hi.append(u)
    for k,q in ((1,2),(2,5),(3,5),(4,3)): add({i:1 for i,p in enumerate(PL) if p['p']==k},q,q)
    for t in range(1,21): add({i:1 for i,p in enumerate(PL) if p['t']==t},0,3)
    if cur is None: add({i:p['cost'] for i,p in enumerate(PL)},0,budget)
    else:
        add({i:p['cost'] for i,p in enumerate(PL)},0,bank+sum(PL[ix[i]]['cost'] for i in cur)); add({ix[i]:1 for i in cur},15-nt,15)
    for h in range(H):
        o=n+h*n; add({o+i:1 for i in range(n)},11,11)
        for k,l,u in ((1,1,1),(2,3,5),(3,2,5),(4,1,3)): add({o+i:1 for i,p in enumerate(PL) if p['p']==k},l,u)
        add({n+H*n+h*n+i:1 for i in range(n)},1,1)
        for i in range(n): add({o+i:1,i:-1},-1,0); add({n+H*n+h*n+i:1,o+i:-1},-1,0)
    M=lil_matrix((len(A),N))
    for r,row in enumerate(A):
        for j,v in row.items(): M[r,j]=v
    lb=np.zeros(N)
    for i in lock: lb[ix[i]]=1
    r=milp(c,constraints=LinearConstraint(M.tocsr(),lo,hi),integrality=np.ones(N),bounds=Bounds(lb,1),options=dict(time_limit=120)); assert r.success,r.message
    return -r.fun,[PL[i]['id'] for i in range(n) if r.x[i]>.5]
json.dump
def node(js): return json.loads(subprocess.check_output(['node','-e',"const FE=require('/home/claude/fe/app/engine.js'),D=JSON.parse(require('fs').readFileSync('/home/claude/fe/app/data.json'));FE.init(D);const plain=(ids,H)=>{let s=0;for(let h=0;h<H;h++){const L=FE.lineup(ids,h);s+=L.xi.reduce((a,i)=>a+FE.P[i].x[h],0)+FE.P[L.cap].x[h]}return s};"+js]))
print('SQUAD BUILDER (£100.0m)')
for H in (1,3,5):
    ex,ids=solve(H,1000); a=node(f"const t=Date.now(),b=FE.build({{budget:1000,H:{H}}});console.log(JSON.stringify({{v:plain(b.ids,{H}),ms:Date.now()-t,cost:b.cost,err:FE.validSquad(b.ids)}}))"); print(f'H={H} exact {ex:.2f} app {a["v"]:.2f} gap {100*(1-a["v"]/ex):.2f}%  {a["ms"]}ms cost {a["cost"]} errors {a["err"]}')
print('TRANSFERS THIS WEEK, held for 5 weeks, from 6 random legal squads'); rng=np.random.default_rng(3); gaps=[]
for s in range(6):
    while True:
        w={k:[p for p in PL if p['p']==k and p['ps']>.3] for k in (1,2,3,4)}; sq=[p for k,q in ((1,2),(2,5),(3,5),(4,3)) for p in rng.choice(w[k],q,replace=False)]
        T=[p['t'] for p in sq]
        if max(T.count(t) for t in T)<=3 and sum(p['cost'] for p in sq)<=1000: break
    cur=[p['id'] for p in sq]; bank=1000-sum(p['cost'] for p in sq); row=[]
    for nt in (1,2,3):
        ex,_=solve(5,cur=cur,bank=bank,nt=nt)
        a=node(f"const r=FE.plan({{ids:{json.dumps(cur)},bank:{bank},ft:{nt},H:5,n0:{nt},maxT:{nt},maxHit:0,hold:1}});console.log(JSON.stringify({{v:plain(r.weeks[0].ids,5)}}))"); row.append(f'{nt}FT exact {ex:.1f} app {a["v"]:.1f}'); gaps.append(1-a['v']/ex)
    print(' | '.join(row))
print('mean gap %.2f%%, worst %.2f%%'%(100*np.mean(gaps),100*max(gaps)))
