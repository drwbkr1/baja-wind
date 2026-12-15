// Same saved move, fixed dates, paired weather and travel changes. Private output.
'use strict';
const fs=require('node:fs');
const assert=require('node:assert/strict');
const W=require('./wind.js');
const P=require('./planner.js');
const {frame}=require('./stability.js');

function paired(sites,first,next,s,radius,tests){
  const plan=P.issue(sites,first.model,{origin:s.id,radius},first.clock);
  assert(P.valid(plan));
  assert(!plan.excluded.some(x=>['forecast','dates'].includes(x.reason)));
  const base={origin:s.id,radius,kind:plan.kind};
  if(plan.kind!=='move')return base;
  const entry={plan,checked:plan.init},copy=JSON.stringify(entry);
  const pick=plan.alternatives[0],destination=plan.target,date=plan.dates[0];
  const updated=P.assess(entry,sites,next.model,next.clock);
  assert(['held','worse'].includes(updated.state));
  const check=(e,f,t)=>P.checkMove(e,sites,f.model,f.clock,t);
  const result=r=>{
    assert.equal(r.state,'full',r.message);
    return {outcome:r.outcome,misses:r.misses,net:r.current.high-r.current.stay,low:r.current.low-r.current.stay};
  };
  const weather=check(updated.entry,next);
  const trials=tests.map(([extra,hour])=>{
    const km=Math.ceil(pick.km)+extra;
    const t={origin:s.id,destination,date,km,hour};
    const atStart=check(entry,first,t),later=check(updated.entry,next,t);
    assert(atStart.trial?.same);
    assert.equal(atStart.original.high-atStart.original.stay,pick.hoursGained);
    if(weather.review)assert.equal(later.state,'unavailable');
    else{
      assert.equal(later.trial?.same,false);
      assert.equal(later.trial.travelOnly,atStart.outcome);
      assert.equal(later.trial.weatherOnly,weather.outcome);
    }
    return {km,hour,travel:result(atStart),joint:weather.review?null:result(later)};
  });
  assert.equal(copy,JSON.stringify(entry));
  return {...base,destination,grid:[plan.home.cell,pick.cell],dates:plan.dates,km:pick.km,
    gain:pick.gain,hours:pick.hoursGained,warning:weather.review,weather:result(weather),trials};
}

function run({sites,weeks,tests}){
  assert.deepEqual(W.defaults,{wind:5,gust:15,daytime:75});
  assert.equal(W.comfortCutoff,80);
  assert.deepEqual(P.defaults,{days:3,radius:100,direction:'either',scope:'free',sameCoast:false});
  return weeks.flatMap(week=>{
    const frames=week.map(issue=>frame(sites,issue,10));
    return [0,2,4,6].map(i=>({init:week[i].init,next:week[i+1].init,
      rows:[100,200].flatMap(radius=>sites.map(s=>paired(sites,frames[i],frames[i+1],s,radius,tests)))}));
  });
}
if(require.main===module)process.stdout.write(JSON.stringify(run(JSON.parse(fs.readFileSync(0,'utf8')))));
module.exports={run};
