// Never load a browser or local storage. Simulate opening ten hours after issue.
'use strict';
const fs=require('node:fs');
const assert=require('node:assert/strict');
const W=require('./wind.js');
const P=require('./planner.js');
const {frame}=require('./stability.js');

function evaluate(sites,run){
  const {model}=frame(sites,run,10);
  return sites.map(({id})=>{
    const plan=P.evaluate(sites,model,{origin:id,days:5});
    assert(['watch','stay','move'].includes(plan.kind));
    assert(!plan.excluded.some(s=>['dates','forecast'].includes(s.reason)));
    const {daytime,general,hours}=plan.home;
    return {id,dates:plan.dates,kind:plan.kind,target:plan.target,daytime,general,hours,
      available:plan.alternatives.map(s=>s.id).sort(),
      qualified:plan.alternatives.filter(s=>!s.misses.length).map(s=>s.id)};
  });
}

function replay({sites,stops,issues}){
  assert.deepEqual(W.defaults,{wind:5,gust:15,daytime:75});
  assert.deepEqual(P.defaults,{days:3,radius:100,direction:'either',scope:'free',sameCoast:false});
  assert(sites.every(P.eligible));
  return {node:process.version,tz:process.versions.tz,issues:issues.map(({mode,run,reported})=>{
    const base=evaluate(sites,run);
    const tests={};
    for(const [key,stop] of Object.entries(stops)){
      const roster=sites.map(s=>s.id===stop.id?stop:s);
      const other={...run,data:{...run.data,[stop.id]:reported[key]}};
      tests[key]={position:evaluate(roster,run),weather:evaluate(sites,other),both:evaluate(roster,other)};
    }
    return {init:run.init,mode,base,tests};
  })};
}
if(require.main===module)process.stdout.write(JSON.stringify(replay(JSON.parse(fs.readFileSync(0,'utf8')))));
module.exports={replay};
