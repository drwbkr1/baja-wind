// Replay only the decisions selected by the earlier, independently checked study.
'use strict';
const assert=require('node:assert/strict');
const W=require('./wind.js'),P=require('./planner.js');
const {runs,sites,layers,moves}=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
const models=runs.map(f=>f&&W.build(f,sites,Date.parse(f.fetched)));
function replay({index,origin,target,scope,wait,dates}){
  const m=models[index],previous=models[index-1];
  const p=P.evaluate(sites,m,{origin,scope,days:wait?6:5,wait,radius:100});
  assert.equal(p.kind,'move');
  assert.equal(p.target,target);
  assert.deepEqual(p.dates.slice(P.departure(p)),dates);
  const check=P.driveAgreement(p,m,previous);
  const before=JSON.stringify([p,check]);
  const road=P.agreementRoad(layers,p,check);
  assert.equal(JSON.stringify([p,check]),before);
  const arrival={origin,destination:target,date:dates[0],hour:15};
  const late=P.evaluate(sites,m,{...p.options,arrival});
  assert.equal(late.alternatives[0].id,target);
  const trial=P.driveAgreement(late,m,previous);
  const afternoon=!!trial?.shared&&!trial.setupMiss;
  assert.deepEqual(P.agreementRoad(layers,late,trial),afternoon?road:null);
  return {index,origin,target,scope,wait,shared:check.shared,road,afternoon};
}
process.stdout.write(JSON.stringify(moves.map(replay)));
