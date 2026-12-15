// Offline sensitivity replay. Plan each forecast independently, then fix the choice set.
'use strict';
const fs=require('node:fs');
const assert=require('node:assert/strict');
const W=require('./wind.js');
const P=require('./planner.js');
const {frame,choice}=require('./stability.js');

function describe(p){
  const {daytime,general,hours,cell}=p.home;
  return {kind:p.kind,target:p.target,daytime,general,hours,cell,
    alternatives:p.alternatives.map(a=>a.id).sort()};
}

function compare(sites,land,nearest){
  assert.equal(land.init,nearest.init,'Issues differ');
  assert.equal(land.hours,nearest.hours,'Forecast length differs');
  const left=frame(sites,land,10),right=frame(sites,nearest,10);
  return sites.map(({id})=>{
    const a=choice(sites,left,id),b=choice(sites,right,id);
    assert.deepEqual(a.dates,b.dates);
    const all={land:describe(a),nearest:describe(b)};
    const roster=sites.filter(s=>s.id===id||
      (all.land.alternatives.includes(s.id)&&all.nearest.alternatives.includes(s.id)));
    const fixed=roster.map(s=>s.id).filter(k=>k!==id).sort();
    const common={land:describe(choice(roster,left,id)),nearest:describe(choice(roster,right,id))};
    for(const plan of Object.values(common))assert.deepEqual(plan.alternatives,fixed);
    return {origin:id,init:land.init,dates:a.dates,all,common};
  });
}

function replay({sites,pairs}){
  assert(sites.length&&sites.every(P.eligible));
  assert.equal(new Set(sites.map(s=>s.id)).size,sites.length);
  assert.deepEqual(P.defaults,{days:3,radius:100,direction:'either',scope:'free',sameCoast:false});
  assert.deepEqual(W.defaults,{wind:5,gust:15,daytime:75});
  assert.equal(W.comfortCutoff,80);
  return {node:process.version,timezoneData:process.versions.tz,
    plans:pairs.flatMap(({land,nearest})=>compare(sites,land,nearest))};
}

if(require.main===module)process.stdout.write(JSON.stringify(replay(JSON.parse(fs.readFileSync(0,'utf8')))));
module.exports={replay};
