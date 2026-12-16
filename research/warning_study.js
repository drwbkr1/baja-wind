// Historical forecasts stay in memory. No browser decisions or station observations.
'use strict';
const P = require('./planner.js');
const W = require('./wind.js');
const {frame} = require('./stability.js');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const HOUR = 3600000;

function detail(window, flag = window) {
  return {type:flag.type, hours:window.rows.map(r=>r.utc), before:flag.before, after:flag.after};
}

function episode(sites, frames, origin, days) {
  const first = frames[0];
  const p = P.issue(sites,first.model,{origin,days},first.clock);
  assert(P.valid(p));
  assert(!p.excluded.some(r=>['dates','forecast'].includes(r.reason)));
  assert(!p.options.wait && !p.options.arrival);
  const target = sites.find(s=>s.id===p.target);
  const row = {init:p.init,origin,days,kind:p.kind,target:p.target,cell:P.destination(p).cell,
    state:target.state,dates:p.dates,reviewAt:p.reviewAt,later:[]};
  let entry = {plan:p,checked:p.init};
  const original = JSON.stringify(p);
  for (const [i,{clock,model}] of frames.slice(0,days*2+2).entries()) {
    assert.equal(clock,p.init+(10+12*i)*HOUR);
    assert(clock<p.reviewAt);
    const assessment = P.assess(entry,sites,model,clock);
    assert.equal(assessment.entry.plan,p);
    if (!assessment.entry.flag) {
      assert.equal(assessment.state,'held');
      entry = assessment.entry;
      continue;
    }
    assert.equal(assessment.state,'worse');
    if(row.first) assert.equal(assessment.entry,entry);
    entry = assessment.entry;
    const copy = JSON.stringify(entry);
    const view = P.windReview(entry,sites,model,clock);
    assert.equal(JSON.stringify(entry),copy);
    assert.equal(view.rest.init,model.init);
    if (!row.first) {
      assert.equal(view.state,'trigger');
      assert.equal(entry.flag.init,model.init);
      row.first = {i,...detail(view,entry.flag)};
    } else {
      assert(['newer','past'].includes(view.state));
      const status = view.state==='past'?'elapsed':view.repeats===null?'partial':
        view.repeats?'repeats':'below';
      const more = view.rest.window;
      row.later.push({i,status,...(more?{more:detail(more),overlap:more.overlap}:{})});
    }
  }
  assert.equal(JSON.stringify(p),original);
  assert.equal(P.assess(entry,sites,null,p.reviewAt).state,'due');
  return row;
}

function run({sites,weeks,lengths}) {
  assert.deepEqual(P.defaults,{days:3,radius:100,direction:'either',scope:'free',sameCoast:false});
  assert.deepEqual(W.defaults,{wind:5,gust:15,daytime:75});
  assert.equal(W.comfortCutoff,80);
  const rows = [];
  for (const week of weeks) {
    const frames = week.map(r=>frame(sites,r,10));
    for (const days of lengths) {
      assert(frames.length>=days*2+2);
      for (const s of sites) rows.push(episode(sites,frames,s.id,days));
    }
  }
  return {node:process.version,timezoneData:process.versions.tz,rows};
}
if (require.main===module) process.stdout.write(JSON.stringify(run(JSON.parse(fs.readFileSync(0,'utf8')))));
module.exports={episode,run};
