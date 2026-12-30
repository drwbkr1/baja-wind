// Compare a fixed drive on two issues without writing or loading browser decisions.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const P = require('./planner.js');
const W = require('./wind.js');
const {frame} = require('./stability.js');

function episode(sites, start, next, origin, days) {
  const plan=P.issue(sites,start.model,{origin,days},start.clock);
  assert(P.valid(plan));
  assert(!plan.excluded.some(s=>['forecast','dates'].includes(s.reason)));
  const row={init:plan.init,origin,days,kind:plan.kind};
  if(plan.kind!=='move')return row;
  const alt=plan.alternatives[0], target=alt.id;
  const pair=sites.filter(s=>s.id===origin||s.id===target);
  const later=P.evaluate(pair,next.model,{origin,days});
  assert.deepEqual(later.dates,plan.dates);
  assert.equal(later.alternatives[0].id,target);
  assert.equal(later.home.cell,plan.home.cell);
  assert.equal(later.alternatives[0].cell,alt.cell);
  const drive={origin,destination:target,date:plan.dates[0]};
  const tests=[];
  for(const hour of [9,12,15,17]){
    const first=P.hourBalance(plan,hour), second=P.hourBalance(later,hour);
    assert(first&&second);
    const opening=P.outdoorTime(plan,hour),following=P.outdoorTime(later,hour);
    assert(opening&&following);
    for(const km of [null,Math.ceil(alt.km)+50]){
      const opts={origin,days,arrival:{...drive,hour}};
      if(km!==null)opts.road={...drive,blocked:false,km};
      const p=P.issue(sites,start.model,opts,start.clock);
      assert(P.valid(p));
      assert.equal(p.alternatives[0].id,target);
      assert.deepEqual(p.dates,plan.dates);
      assert.deepEqual(P.hourBalance(p),first);
      assert.deepEqual(P.outdoorTime(p),opening);
      const test={hour,km,first,opening,pass:p.kind==='move'};
      if(test.pass){
        const check=P.checkMove({plan:p,checked:p.init},sites,next.model,next.clock);
        assert.equal(check.state,'full');
        assert.equal(second.stay,check.current.stay);
        assert.equal(second.low,check.current.low);
        assert.equal(second.high,check.current.high);
        // A live warning suppresses the extra display. Keep the independent
        // second forecast in the research record regardless of warnings.
        assert.deepEqual(P.outdoorTime(p,hour,check),check.review?null:following);
        test.update={second,following,pass:check.outcome==='enough',review:check.review};
      }
      tests.push(test);
    }
  }
  return {...row,target,dates:plan.dates,km:alt.km,cells:[plan.home.cell,alt.cell],tests};
}

function run({sites,weeks}){
  assert.deepEqual(P.defaults,{days:3,radius:100,direction:'either',scope:'free',sameCoast:false});
  assert.deepEqual(W.defaults,{wind:5,gust:15,daytime:75});
  assert.equal(W.comfortCutoff,80);
  const rows=[];
  for(const week of weeks){
    const frames=week.map(r=>frame(sites,r,10));
    for(let i=0;i<8;i+=2){
      for(const days of [5,3]){
        for(const s of sites)rows.push(episode(sites,frames[i],frames[i+1],s.id,days));
      }
    }
  }
  return {node:process.version,timezoneData:process.versions.tz,rows};
}
if(require.main===module)process.stdout.write(JSON.stringify(run(JSON.parse(fs.readFileSync(0,'utf8')))));
