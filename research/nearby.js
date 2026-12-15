// Private adapter for nearby.py. Only the grouped counts leave the replay.
'use strict';
const fs=require('node:fs');
const assert=require('node:assert/strict');
const W=require('./wind.js');
const P=require('./planner.js');

function replay({sites,runs}){
  const centers=sites.filter(P.eligible), beaches=sites.filter(W.freeBeach);
  assert.equal(centers.length,27);
  assert.equal(beaches.length,14);
  const dates=['Dec 18, 2026','Dec 19, 2026','Dec 20, 2026'];
  return runs.map(run=>{
    const model=W.build(run,sites,Date.parse(run.fetched));
    assert(!model.warning);
    const start=model.bySite[centers[0].id].days.findIndex(d=>d.date===dates[0]);
    const ratings={};
    for(const s of centers){
      const g=model.bySite[s.id],stay=W.period(g,start,3);
      assert.deepEqual(stay.days.map(d=>d.date),dates);
      ratings[s.id]={score:Math.round(stay.comfort.daytime),hours:stay.comfort.comfortable};
    }
    const rows=[];
    for(const c of centers){
      for(const coast of ['both','same']){
        const group=beaches.filter(s=>coast==='both'||s.coast===c.coast);
        for(const radius of P.radii){
          const local=P.nearby(group,c,radius);
          const top=W.shortlist(local,model,start,'daytime',3).picks;
          const summary=P.searchPoints(group,c,radius,model,start,'daytime',3);
          assert.equal(top.length,Math.min(summary.points,3));
          rows.push({center:c.id,radius,coast,...summary,leader:top[0]?.id??null});
        }
      }
    }
    return {init:run.init,ratings,rows};
  });
}
if(require.main===module)process.stdout.write(JSON.stringify(replay(JSON.parse(fs.readFileSync(0,'utf8')))));
module.exports={replay};
