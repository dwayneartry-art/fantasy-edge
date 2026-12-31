const fs=require('fs');const FE=require('../app/engine.js'),D=JSON.parse(fs.readFileSync('../app/data.json'));FE.init(D);FE.simulate.tally={};const N=20000;FE.simulate(N,5);const T=FE.simulate.tally;
let a=[0,0,0,0,0,0],b=[0,0,0,0,0,0],n=0;for(const p of D.players)if(p.ps>.5&&T[p.id]){n++;T[p.id].forEach((v,i)=>a[i]+=v/N);[p.eg,p.ea,p.pcs,p.cmp[6],p.xm,p.p60].forEach((v,i)=>b[i]+=v)}
console.log(n,'sim ',a.map(v=>(v/n).toFixed(3)).join(' '));console.log(n,'form',b.map(v=>(v/n).toFixed(3)).join(' '),'(goals assists cs bonus mins p60)');
