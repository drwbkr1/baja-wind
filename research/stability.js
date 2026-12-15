// Retrospective simulation only. Use the atlas modules without browser storage.
'use strict';
const fs = require('node:fs');
const assert = require('node:assert/strict');
const W = require('./wind.js');
const P = require('./planner.js');
const HOUR = 3600000;
const iso = t => new Date(t).toISOString();

function frame(sites,run,delay,use=delay) {
  const available=Date.parse(run.init)+delay*HOUR;
  const clock=Date.parse(run.init)+use*HOUR;
  // This temporary adapter simulates availability. Receipt timestamps stay in the manifest.
  const model=W.build({...run,fetched:iso(available)},sites,clock);
  assert(!model.warning);
  return {model,clock};
}

function choice(sites,frame,origin) {
  const plan=P.issue(sites,frame.model,{origin},frame.clock);
  assert(P.valid(plan),'Could not issue a valid plan');
  assert(!plan.excluded.some(s=>s.reason==='forecast'||s.reason==='dates'),'Incomplete choice set');
  return plan;
}

const candidates = plan => [plan.home,...plan.alternatives];
function highest(plan) {
  // Pure Daytime benchmark. Prefer home, shorter distance and then stable ID on an exact tie.
  return candidates(plan).sort((a,b)=>b.daytime-a.daytime||
    Number(b===plan.home)-Number(a===plan.home)||(a.km??0)-(b.km??0)||a.id.localeCompare(b.id))[0];
}

function compare(plan,next) {
  assert.deepEqual(next.dates,plan.dates,'Travel dates changed');
  const points=p=>candidates(p).map(s=>[s.id,s.cell]).sort();
  assert.deepEqual(points(plan),points(next),'Candidate set or forecast grid changed');
  const first=highest(plan),second=highest(next);
  const previous=candidates(next).find(s=>s.id===plan.target);
  return {
    kind:next.kind,target:next.target,cell:P.destination(next).cell,
    top:first.id,newTop:second.id,topCell:first.cell,newTopCell:second.cell,
    homeHours:plan.home.hours,updatedHomeHours:next.home.hours,
    homeDaytime:plan.home.daytime,updatedHomeDaytime:next.home.daytime,
    ...(plan.kind==='move'?{originalMoveMisses:previous.misses}:{}),
    plannedDaytime:P.destination(plan).daytime,updatedDaytime:previous.daytime,
    updatedAdvantage:P.destination(next).daytime-previous.daytime
  };
}

// Compare only the same remaining daytime slots, including the current hour like the planner.
function outlook(plan,{model,clock}) {
  const scores=new Map(model.bySite[plan.target].days.flatMap(d=>d.hours.map(h=>[h.utc,h.score])));
  const hours=plan.baseline.flatMap(d=>d.hours)
    .filter(h=>h.utc>=clock&&h.utc<plan.reviewAt&&h.hour>=9&&h.hour<17);
  assert(hours.length&&hours.every(h=>Number.isFinite(scores.get(h.utc))),'Missing daytime slot');
  const before=hours.filter(h=>h.score>=W.comfortCutoff).length;
  const after=hours.filter(h=>scores.get(h.utc)>=W.comfortCutoff).length;
  return {remaining:hours.length,before,after};
}

function follow(sites,frames,plan) {
  let entry={plan,checked:plan.init}, review=null;
  const checks=[];
  for(const [i,f] of frames.entries()){
    const result=P.assess(entry,sites,f.model,f.clock);
    assert.equal(result.entry.plan,plan);
    assert(['held','worse'].includes(result.state),'Unexpected interruption of simulated check');
    entry=result.entry;
    if(!i){
      assert.equal(result.state,'held');
      continue;
    }
    const init=iso(f.model.init), simulated=iso(f.clock);
    if(entry.flag&&!review){
      const {type,date,before,after,utc,hours}=entry.flag;
      assert.equal(entry.flag.init,f.model.init);
      const view=P.windReview(entry,sites,f.model,f.clock);
      assert.equal(view.state,'trigger');
      const first=view.rows[0],next=frames[i+1];
      let followUp='last';
      if(next){
        const later=P.windReview(entry,sites,next.model,next.clock);
        assert(['newer','past'].includes(later.state),'Incomplete alert follow-up');
        followUp=later.state==='past'?'elapsed':later.repeats===null?'partial':
          later.repeats?'repeated':'below_trigger';
      }
      review={index:i,init,simulated,type,date,before,after,
        firstHour:iso(first.utc),localHour:first.hour,followUp,
        ...(type==='daytime'?{hours}:{secondHour:iso(utc)})};
    }
    checks.push({init,simulated,state:result.state,...outlook(plan,f)});
  }
  assert.equal(P.assess(entry,sites,null,plan.reviewAt).state,'due');
  return {checks,review};
}

// Illustrative extra km only, with no inference from a road network.
function detours(sites,start,plan) {
  const best=plan.alternatives[0],limit=P.roadLimit(best);
  const directCeiling=Math.ceil(best.km);
  const short=[50,100].map(extra=>{
    const road={origin:plan.home.id,destination:best.id,date:plan.dates[0],
      km:directCeiling+extra,blocked:false};
    const p=P.issue(sites,start.model,{...plan.options,road},start.clock);
    assert(P.valid(p)&&p.alternatives[0].id===best.id&&p.dates[0]===road.date);
    assert.equal(p.kind,road.km>limit?'stay':'move');
    return p.kind==='stay';
  });
  return {directCeiling,limit,short};
}

// Apply a later catalog to the same weather. Keep a saved-plan review distinct
// from issuing a fresh decision, especially when the origin is now on hold.
function reviewCatalog(plan,frames,reviewed,checks) {
  const start=frames[0];
  const entry={plan,checked:plan.init},before=JSON.stringify(entry);
  const review=P.assess(entry,reviewed,start.model,start.clock);
  assert(['held','access'].includes(review.state));
  assert.equal(review.entry,entry);
  assert.equal(JSON.stringify(entry),before);
  const fields=(review.changes||[]).flatMap(c=>c.fields);
  let latest=entry;
  for(const [i,f] of frames.slice(1).entries()){
    const updated=P.assess(latest,reviewed,f.model,f.clock);
    assert.equal(updated.entry.plan,plan);
    assert.equal(updated.state==='access',fields.length>0);
    assert.equal(updated.windState??updated.state,checks[i].state,'Catalog revision changed wind monitoring');
    latest=updated.entry;
  }
  const origin=reviewed.find(s=>s.id===plan.home.id);
  if(!P.eligible(origin))return {kind:'excluded',fields};
  const fresh=choice(reviewed,start,origin.id);
  assert.deepEqual(fresh.dates,plan.dates);
  assert.equal(fresh.home.cell,plan.home.cell);
  return {kind:fresh.kind,target:fresh.target,fields};
}

function episode(sites,frames,origin,mornings,reviewed) {
  const [start,next]=frames;
  const plan=choice(sites,start,origin);
  if(plan.kind==='move')assert(P.readableTest(plan,plan.windTest),'Missing wind scenarios');
  const first=compare(plan,choice(sites,next,origin));
  let morning;
  if(mornings){
    const daily=choice(sites,mornings[0],origin);
    // The morning-only user opens the same Monday run and starts with identical travel dates.
    assert.deepEqual(daily.baseline,plan.baseline);
    assert.equal(daily.target,plan.target);
    assert.equal(daily.kind,plan.kind);
    morning={simulated:iso(daily.issued),...follow(sites,mornings,daily)};
  }
  const history=follow(sites,frames,plan);
  return {init:iso(plan.init),simulated:iso(plan.issued),dates:plan.dates,reviewAt:iso(plan.reviewAt),
    origin,homeCell:plan.home.cell,kind:plan.kind,target:plan.target,cell:P.destination(plan).cell,
    alternatives:plan.alternatives.length,windTest:plan.windTest,
    detours:plan.kind==='move'?detours(sites,start,plan):undefined,
    catalog:reviewed?reviewCatalog(plan,frames,reviewed,history.checks):undefined,
    first,...history,morning};
}

function run({sites,weeks,delays,reviewed}) {
  assert.deepEqual(P.defaults,{days:3,radius:100,direction:'either',scope:'free',sameCoast:false},
    'Planner settings differ from the autumn study');
  assert.deepEqual(W.defaults,{wind:5,gust:15,daytime:75},'Comfort settings differ from the autumn study');
  assert.equal(W.comfortCutoff,80);
  assert(sites.length&&sites.every(P.eligible));
  assert.equal(new Set(sites.map(s=>s.id)).size,sites.length);
  const series=delays.map(delay=>{
    assert(Number.isInteger(delay)&&delay>=8&&delay<=11);
    const rows=[];
    for(const week of weeks){
      assert.equal(week.length,8);
      const frames=week.map(r=>frame(sites,r,delay));
      assert(frames.every((f,i)=>f.clock===frames[0].clock+i*12*HOUR),'Unexpected issue spacing');
      const mornings=delay===10?week.filter((_,i)=>i%2===0).map(r=>frame(sites,r,delay,16)):null;
      for(const s of sites)rows.push(episode(sites,frames,s.id,mornings,delay===10?reviewed:null));
    }
    return {delay,rows};
  });
  return {node:process.version,timezoneData:process.versions.tz,prefs:W.defaults,
    cutoff:W.comfortCutoff,options:P.defaults,series};
}

if(require.main===module){
  const result=run(JSON.parse(fs.readFileSync(0,'utf8')));
  process.stdout.write(JSON.stringify(result));
}
module.exports={run,compare,highest,frame,choice};
