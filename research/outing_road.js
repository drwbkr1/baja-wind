// Private frozen inputs over stdin. Kept separate from browser tests so no Chromium dependency.
'use strict';
const W=require('./wind.js'),P=require('./planner.js');
const {sites,runs,layers}=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
const rows=[];
for(const [i,fc] of runs.entries()){
  if(!fc)continue;
  const m=W.build(fc,sites,Date.parse(fc.fetched)),pool=sites.filter(P.eligible);
  if(m.warning)throw Error('Unusable run at receipt');
  for(const a of pool)for(const b of P.nearby(pool,a,100)){
    if(b===a)continue;
    const dates=m.bySite[a.id].days.slice(1,6).map(d=>d.date);
    const road=P.roadValues(layers,a,b);
    const result=P.outing(a,b,m,dates);
    const diff=result?Array.from({length:9},(_,j)=>{
      const r=P.outing(a,b,m,dates,j+9);
      if(r.lastGain!==result.lastGain||r.early.hours!==r.late.hours)throw Error('Setup inconsistency');
      return r.early.hours-r.stay.hours;
    }):null;
    rows.push({i,a:a.id,b:b.id,road,diff,last:result?.lastGain??null});
  }
}
process.stdout.write(JSON.stringify(rows));
