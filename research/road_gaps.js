// Replay the actual opening decision and the changed-wind one-way limit separately.
'use strict';
const assert=require('node:assert/strict');
const W=require('./wind.js'),P=require('./planner.js');
const {runs,sites,layers,moves}=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
const models=runs.map(f=>f&&W.build(f,sites,Date.parse(f.fetched)));
const result=moves.map(({index,origin,scope,wait,target,dates,windows})=>{
  const m=models[index],o={origin,scope,wait,days:wait?6:5,radius:100,direction:'either'};
  const p=P.issue(sites,m,o,m.fetched);
  assert.equal(p.kind,'move');
  assert.equal(p.target,target);
  assert.deepEqual(p.dates.slice(P.departure(p)),dates);
  const alt=p.alternatives[0],saved=JSON.stringify(p);
  assert.equal(P.roadLimit(alt),windows.forecast.km);
  const trip={origin,destination:target,date:dates[0],hour:12,km:Math.ceil(alt.km)+25};
  const trial=P.checkMove({plan:p,checked:p.init},sites,m,m.fetched,trip);
  assert(trial.trial.same&&!trial.review);
  const roads=trial.windTest?P.windRoads(p,trial):{};
  const checks={};
  for(const [key,{shorter,km}] of Object.entries(windows)){
    assert.equal(roads[key]?.reason==='road',shorter);
    if(shorter)assert.equal(roads[key].km,km);
    checks[key]=P.roadGaps(layers,p.home,alt,km);
    assert(checks[key]);
  }
  assert.equal(JSON.stringify(p),saved);
  return checks;
});
process.stdout.write(JSON.stringify(result));
