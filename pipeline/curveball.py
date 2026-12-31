"""Curveball Score, 0-100. Six visible parts; validated in curveball_test.py on past weeks."""
import numpy as np, pandas as pd
W=dict(value=35,minutes=20,chances=15,fixtures=10,setpiece=10,ownership=10)
def score(d):
    """d needs: pos,cost,x3 (next-3 projected points), ps, gap (xGI-GI last 5, 45+ min), xgi5, fx (next3/last5 opponent factor), pen, ck, own"""
    d=d.copy(); e=pd.Series(0.,index=d.index)
    for p,g in d[d.ps>=.5].groupby('pos'):
        if len(g)>8: k=np.polyfit(g.cost,g.x3,1); i=d.pos==p; e[i]=d.x3[i]-np.polyval(k,d.cost[i])
    c=pd.DataFrame(index=d.index); sc=lambda v,a,b:((v-a)/(b-a)).clip(0,1)
    c['value']=sc(e,-.5,3.5); c['minutes']=sc(d.ps*d.get('p60s',.9),.55,.92); c['chances']=np.where(d.xgi5>=.8,sc(d.gap,0,2.),0)*1.; c['fixtures']=sc(d.fx,.9,1.35)
    c['setpiece']=np.where(d.pen==1,1.,np.where((d.ck==1)|(d.pen==2),.5,0.)); c['ownership']=sc(10-d.own,0,9)
    for k,w in W.items(): c[k]=c[k]*w
    return c.assign(total=c.sum(axis=1),edge=e)
