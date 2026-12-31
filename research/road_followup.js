// Same saved choice, calendar, forecast points and roads. No browser storage.
'use strict';
const assert=require('node:assert/strict');
const P=require('./planner.js'),W=require('./wind.js');
const {sites,runs,layers,moves}=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
const models=runs.map(f=>f&&W.build(f,sites,Date.parse(f.fetched)));

function follow({index,origin,target,scope,wait,dates}){
  const m=models[index],next=models[index+1];
  const p=P.issue(sites,m,{origin,scope,wait,days:wait?6:5,radius:100,direction:'either'},m.fetched);
  assert(p.kind==='move'&&p.target===target&&P.valid(p));
  assert.deepEqual(p.dates.slice(P.departure(p)),dates);
  if(!next)return {status:'missing'};
  for(const camp of [p.home,p.alternatives[0]]){
    const first=next.bySite[camp.id]?.days.find(d=>d.date===dates[0]);
    const nine=first?.hours.find(h=>h.hour===9);
    if(!nine||next.fetched>nine.utc)return {status:'late'};
    if(camp.cell!==next.bySite[camp.id]?.cell)return {status:'grid'};
  }
  const entry={plan:p,checked:p.init},before=JSON.stringify(entry);
  const assessment=P.assess(entry,sites,next,next.fetched);
  assert(['held','worse'].includes(assessment.state));
  const checked=JSON.stringify(assessment.entry);
  const r=P.checkMove(assessment.entry,sites,next,next.fetched);
  assert(['full','remaining'].includes(r.state));
  assert.equal(r.review,assessment.state==='worse');
  const road=P.roadUpdate(layers,sites,p,r);
  assert.equal(JSON.stringify(assessment.entry),checked);
  assert.equal(JSON.stringify(entry),before);
  if(r.review||r.state!=='full'){
    assert.equal(road,null);
    return {status:r.review?'warning':'remaining'};
  }
  const moved=r.outcome!=='short';
  if(!moved||r.roadLimit<P.minimumRoad(p.alternatives[0])){
    assert.equal(road,null);
    return {status:'full',result:moved?'no_entry':'direct'};
  }
  assert(road);
  const {original,limit,before:old,after}=road;
  assert.deepEqual(old.km,after.km);
  return {status:'full',result:after.result,original,limit,prior:old.states,states:after.states};
}
process.stdout.write(JSON.stringify(moves.map(follow)));
