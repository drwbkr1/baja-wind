// Archived forecasts only. Select with the middle issue before considering its neighbors.
'use strict';
const fs=require('node:fs');
const assert=require('node:assert/strict');
const P=require('./planner.js');
const W=require('./wind.js');

function replay({sites,runs,centers}){
  const models=runs.map(f=>f&&W.build(f,sites,Date.parse(f.fetched)));
  const rows=[];
  for(const index of centers){
    const current=models[index];
    for(const origin of sites.filter(P.eligible)){
      for(const scope of ['free','beach_all'])for(const wait of [false,true]){
        const p=P.evaluate(sites,current,{origin:origin.id,scope,wait,days:wait?6:5,radius:100});
        assert(['move','stay','watch'].includes(p.kind));
        const row={index,origin:origin.id,scope,wait,kind:p.kind,target:p.target,
          dates:p.dates.slice(P.departure(p)),choices:p.alternatives.length};
        if(p.kind==='move'){
          const alt=p.alternatives[0];
          row.gain=alt.gain;
          row.net=alt.hoursGained;
          row.previous=P.repeatDrive(p,current,models[index-1]);
          row.next=P.repeatDrive(p,current,models[index+1],1);
        }
        rows.push(row);
      }
    }
  }
  return rows;
}
if(require.main===module)process.stdout.write(JSON.stringify(replay(JSON.parse(fs.readFileSync(0,'utf8')))));
module.exports={replay};
