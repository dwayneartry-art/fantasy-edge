from tune import *
misc['cs_mult']=.97
for hl in (12,22,40):
    for k in (5,10,16):
        q,r1,r2=ev(dict(CFG,hl_att=hl,k_att=k)); print('att',hl,k,r1,r2,'captain',round(float(q.loc[q.groupby('t').x.idxmax()].pts.mean()),2),'top20',round(float(q.sort_values('x',ascending=False).groupby('t').head(20).pts.mean()),2))
for hl,k in ((10,4),(16,8),(30,4),(30,8)):
    q,r1,r2=ev(dict(CFG,hl_dc=hl,k_dc=k)); dcf=(q.dc>=q.pos.map(dict(GKP=999,DEF=10,MID=12,FWD=12))); print('dc',hl,k,r1,'brier',round(float(((q.pdc-dcf)**2).mean()),5))
