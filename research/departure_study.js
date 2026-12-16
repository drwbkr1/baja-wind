// Historical issues are loaded from the frozen station-free autumn replay.
'use strict';
const fs = require('node:fs');
const assert = require('node:assert/strict');
const P = require('./planner.js');
const W = require('./wind.js');
const {frame} = require('./stability.js');

function episode(sites,frames,check,origin) {
  const first=frames[0];
  const plan=P.issue(sites,first.model,{origin,days:5,wait:2},first.clock);
  assert(P.valid(plan));
  assert.equal(P.remaining(plan),3);
  assert(!plan.excluded.some(s=>['forecast','dates'].includes(s.reason)));
  const row={init:plan.init,origin,target:plan.target,kind:plan.kind};
  if(plan.kind!=='move')return row;
  const drive={origin,destination:plan.target,date:plan.dates[2],hour:12};
  const copy=JSON.stringify(plan);
  let entry={plan,checked:plan.init};
  const alarms=[];
  for(const [i,{model,clock}] of frames.entries()){
    const assessment=P.assess(entry,sites,model,clock);
    assert(['held','worse'].includes(assessment.state));
    entry=assessment.entry;
    if(entry.flag&&!alarms.length){
      const flag=P.windReview(entry,sites,model,clock);
      assert(flag);
      alarms.push({i,site:flag.camp.id,type:entry.flag.type,date:entry.flag.date});
    }
    if(i===5){
      const before=P.checkMove(entry,sites,model,clock);
      assert.equal(before.state,'full');
      row.before={outcome:before.outcome,review:before.review};
      if(!before.review){
        const noon=P.checkMove(entry,sites,model,clock,drive);
        assert.equal(noon.state,'full');
        row.before.noon=noon.outcome;
      }
    }
  }
  const {model,clock}=check;
  const previous=JSON.stringify(entry);
  const review=P.assess(entry,sites,model,clock);
  assert.equal(review.state,alarms.length?'worse':'held');
  const r=P.checkMove(entry,sites,model,clock);
  assert.equal(r.state,'remaining');
  assert.equal(r.review,alarms.length>0);
  assert.equal(r.scores,null);
  assert.equal(r.required,3);
  assert.equal(r.roadLimit,undefined);
  assert.equal(r.windTest,undefined);
  assert.equal(!!r.setups,!r.review);
  assert.equal(JSON.stringify(entry),previous);
  assert.equal(JSON.stringify(plan),copy);
  return {...row,dates:plan.dates,alarm:alarms[0]||null,
    first:r.first,original:r.original,current:r.current,setups:r.setups};
}

function run({sites,weeks}){
  assert.deepEqual(W.defaults,{wind:5,gust:15,daytime:75});
  assert.deepEqual(P.defaults,{days:3,radius:100,direction:'either',scope:'free',sameCoast:false});
  assert.equal(W.comfortCutoff,80);
  const rows=[];
  for(const week of weeks){
    const frames=week.map(r=>frame(sites,r,10));
    for(const i of [0,2,4]){
      const morning=frame(sites,week[i+6],10,17.5);
      const visits=frames.slice(i,i+7);
      for(const s of sites)rows.push(episode(sites,visits,morning,s.id));
    }
  }
  return {node:process.version,timezoneData:process.versions.tz,rows};
}

if(require.main===module)process.stdout.write(JSON.stringify(run(JSON.parse(fs.readFileSync(0,'utf8')))));
