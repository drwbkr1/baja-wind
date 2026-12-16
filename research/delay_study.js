// Skip one historical opening. No user storage, live atlas or observations.
'use strict';
const fs = require('node:fs');
const assert = require('node:assert/strict');
const W = require('./wind.js');
const P = require('./planner.js');
const {frame} = require('./stability.js');
const {episode} = require('./warning_study.js');
const HOUR = 3600000;

function detection(entry, sites, {model,clock}, i) {
  const {state,entry:next} = P.assess(entry,sites,model,clock);
  assert.equal(next.plan,entry.plan);
  assert.equal(next.checked,model.init);
  if (state==='held') return {next};
  assert.equal(state,'worse');
  assert.equal(next.flag.detected,clock);
  const window = P.windReview(next,sites,model,clock);
  assert.equal(window.state,'trigger');
  const {type,before,after} = next.flag;
  return {next,alert:{i,type,before,after,hours:window.rows.map(h=>h.utc)}};
}

function skip(row, sites, frames, retained) {
  const {origin,days,first} = row;
  const plan = P.issue(sites,frames[0].model,{origin,days},frames[0].clock);
  const saved = {plan,checked:plan.init};
  const original = JSON.stringify(plan);
  let entry = saved;
  for(let i=1;i<first.i;i++){
    const result = detection(entry,sites,frames[i],i);
    assert(!result.alert);
    entry = result.next;
  }
  // The first warning must not depend on having loaded intervening quiet issues.
  for(const start of [saved,entry]){
    assert.deepEqual(detection(start,sites,frames[first.i],first.i).alert,first);
  }
  const missed = frames[first.i].clock;
  const [due,old] = retained(first.i-1);
  assert.equal(due.init,entry.checked);
  assert.equal(old.init,entry.checked);
  assert.equal(due.status,'due');
  assert.equal(old.status,'old');
  assert.equal(due.pause,missed+2*HOUR);
  const previous = JSON.stringify(entry);
  assert.equal(P.assess(entry,sites,due,missed).state,'held');
  if(due.pause < plan.reviewAt) assert.equal(P.assess(entry,sites,old,due.pause).state,'paused');
  else assert.equal(P.assess(entry,sites,old,due.pause).state,'due');
  assert.equal(JSON.stringify(entry),previous);
  for(let i=first.i+1;i<=2*days+1;i++){
    assert(frames[i].clock<plan.reviewAt);
    const {next,alert} = detection(entry,sites,frames[i],i);
    entry = next;
    if(alert){row.resumed=alert;break;}
  }
  assert.equal(JSON.stringify(plan),original);
  assert.equal(P.assess(entry,sites,null,plan.reviewAt).state,'due');
}

function run({sites,weeks}){
  const rows = [];
  for(const week of weeks){
    const frames = week.map(r=>frame(sites,r,10));
    const cache = [];
    function retained(i){
      const run=week[i], init=Date.parse(run.init);
      const fetched=new Date(init+10*HOUR).toISOString();
      return cache[i]??=[22,24].map(age=>W.build({...run,fetched},sites,init+age*HOUR));
    }
    for(const days of [3,5])for(const s of sites){
      const row=episode(sites,frames,s.id,days);
      if(row.first) skip(row,sites,frames,retained);
      rows.push(row);
    }
  }
  return {node:process.version,timezoneData:process.versions.tz,rows};
}
if(require.main===module)process.stdout.write(JSON.stringify(run(JSON.parse(fs.readFileSync(0,'utf8')))));
