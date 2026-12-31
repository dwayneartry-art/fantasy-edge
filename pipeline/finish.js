// Runs the simulator over the whole gameweek and stores each player's points distribution in data.json
const fs=require('fs'),path=require('path'),A=process.env.FE_APP||path.join(__dirname,'../app');const FE=require(path.join(A,'engine.js')),D=JSON.parse(fs.readFileSync(path.join(A,'data.json')));FE.init(D);
// Scale scorer and assister weights so that simulated averages match the forecast
for(let it=0;it<3;it++){FE.simulate.tally={};FE.simulate(12000,100+it);const T=FE.simulate.tally;for(const p of D.players){const t=T[p.id];p.k=p.k||[1,1];if(!t||p.ps+p.sub<.05)continue;const c=(w,s,e)=>s/12000>.002?Math.min(2.5,Math.max(.5,w*Math.min(1.6,e/(s/12000)))):w;p.k=[c(p.k[0],t[0],p.eg),c(p.k[1],t[1],p.ea)]}}
FE.simulate.tally=null;for(const p of D.players)p.k=p.k.map(v=>Math.round(v*100)/100);
const N=20000,S=FE.simulate(N,7),r=v=>Math.round(v*1000)/1000;let se=[],sm=0,sx=0;
for(const p of D.players){const d=FE.dist(S.pts[p.id]);p.q=[r(d.ge(4)),r(d.ge(6)),r(d.ge(10)),r(d.ge(15)),r(1-d.ge(3)),d.med,d.mode,d.p10,d.p90,Math.round(d.mean*100)/100];delete p.any;if(p.ps>.5){se.push(d.mean-p.x[0]);sm+=d.mean;sx+=p.x[0]}}
D.sims=N;fs.writeFileSync(path.join(A,'data.json'),JSON.stringify(D));se.sort((a,b)=>a-b);console.log('likely starters',se.length,'sim mean',(sm/se.length).toFixed(3),'formula mean',(sx/se.length).toFixed(3),'diff p5/p50/p95',se[se.length*.05|0].toFixed(2),se[se.length/2|0].toFixed(2),se[se.length*.95|0].toFixed(2));
