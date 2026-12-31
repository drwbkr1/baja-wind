// Compare the preview available at opening with a later saved-trip check.
'use strict';
const assert=require('node:assert/strict');
const P=require('./planner.js'),W=require('./wind.js');
const {sites,runs,layers,jobs}=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
const models=runs.map(f=>f&&W.build(f,sites,Date.parse(f.fetched)));

function compare({origin,target,index,wait,scope,dates}){
  const current=models[index],earlier=models[index-1];
  const options={origin,wait,scope,days:wait?6:5,radius:100,direction:'either'};
  const preview=P.evaluate(sites,current,options,{preview:true});
  assert(preview.kind==='move'&&preview.target===target);
  assert.deepEqual(preview.dates.slice(P.departure(preview)),dates);
  const check=P.driveAgreement(preview,current,earlier);
  let prior=null;
  if(check){
    const {previous,current:now,shared}=check;
    const {home,alternatives:[away]}=preview;
    assert(!check.setupMiss&&!check.distanceMiss&&now.km===P.roadLimit(away));
    const cap=previous.km;
    const states=cap?P.roadGaps(layers,home,away,cap).states:null;
    prior={miss:previous.miss,cap,states};
    if(cap){
      const joint=P.agreementRoad(layers,preview,check);
      assert.equal(joint.limit,Math.min(cap,now.km));
      assert.equal(shared.km,joint.limit);
      // Same four ordered distances. A fit at each limit implies a shared fit.
      const together=P.roadGaps(layers,home,away,joint.limit);
      assert.equal(together.states.includes('within'),states.includes('within'));
    }
  }
  const p=P.issue(sites,current,options,current.fetched);
  assert(p.kind==='move'&&p.target===target&&P.valid(p));
  const next=models[index+1];
  const entry={plan:p,checked:p.init},snapshot=JSON.stringify(entry);
  const assessment=P.assess(entry,sites,next,next.fetched);
  const r=P.checkMove(assessment.entry,sites,next,next.fetched);
  assert(r.state==='full'&&!r.review&&r.required===5);
  assert.equal(snapshot,JSON.stringify(entry));
  assert.equal(Boolean(r.shortfall),r.misses.length>0);
  return {prior,misses:r.misses,days:r.shortfall?.days??[]};
}
process.stdout.write(JSON.stringify(jobs.map(compare)));
