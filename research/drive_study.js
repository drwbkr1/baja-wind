// Offline follow-up. Use exactly the same planner and drive check as the atlas.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const P = require('./planner.js');
const W = require('./wind.js');
const {frame} = require('./stability.js');

const scenarios = [[50,12],[0,12],[100,12],[50,15]];
const radii = [100,200];
const delay = 10;

function opening(sites,start,options) {
  const plan=P.issue(sites,start.model,options,start.clock);
  assert(P.valid(plan),'Invalid opening plan');
  assert(!plan.excluded.some(x=>['dates','forecast'].includes(x.reason)),'Incomplete forecast');
  return plan;
}

function trial(sites,start,plan,alt,extra,hour) {
  const drive={origin:plan.home.id,destination:alt.id,date:plan.dates[0]};
  const km=Math.ceil(alt.km)+extra;
  const road={...drive,km,blocked:false},arrival={...drive,hour};
  const options={...plan.options,road,arrival};
  if(alt.id!==plan.target)options.drive=drive;
  const trip=opening(sites,start,options);
  assert.equal(trip.alternatives[0].id,alt.id);
  assert.deepEqual(trip.dates,plan.dates);
  const lost=alt.firstComfort.filter(h=>h<hour).length;
  const net=alt.hoursGained-lost;
  const pass=trip.kind==='move';
  assert.equal(pass,km<=P.roadLimit(alt)&&net>=plan.dates.length);
  return {trip,details:{id:alt.id,cell:alt.cell,direct:alt.km,km,pass,lost,net,
    misses:trip.alternatives[0].misses,gain:alt.gain}};
}

// Independent of the next issue, including when the lead also passes.
// The first occurrence wins a distance tie because this is wind order.
function nearestOther(tests) {
  let best=null;
  for(const {details:d} of tests.slice(1)){
    if(d.pass&&(!best||d.direct<best.direct))best=d;
  }
  return best;
}

function follow(trial,sites,next) {
  const {trip:plan,details}=trial;
  assert(details.pass);
  const result=P.checkMove({plan,checked:plan.init},sites,next.model,next.clock);
  assert.equal(result.state,'full','Departure must still be in the future');
  assert.equal(result.original.low-result.original.stay,details.net);
  assert.equal(result.current.low,result.current.high);
  assert(['short','enough'].includes(result.outcome));
  assert.equal(plan.target,details.id);
  details.update={pass:result.outcome==='enough',review:result.review,
    net:result.current.low-result.current.stay,misses:result.misses};
}

function episode(sites,start,next,origin,radius) {
  const plan=opening(sites,start,{origin,radius});
  const candidates=plan.alternatives.filter(a=>!a.misses.length);
  const cases=scenarios.map(([extra,hour])=>{
    const tests=candidates.map(a=>trial(sites,start,plan,a,extra,hour));
    const chosen=nearestOther(tests);
    return {extra,hour,tests,chosen};
  });
  // Only after freezing the choices can we evaluate the later run.
  const second=opening(sites,next,{origin,radius});
  const cells=p=>[p.home,...p.alternatives].map(a=>[a.id,a.cell]).sort();
  assert.deepEqual(plan.dates,second.dates,'Travel dates changed');
  assert.deepEqual(cells(plan),cells(second),'Camp or cell mismatch');
  const comparisons=cases.map(({extra,hour,tests,chosen})=>{
    for(const test of tests){
      if(test.details.pass&&(test===tests[0]||test.details===chosen))follow(test,sites,next);
    }
    return {extra,hour,drives:tests.map(t=>t.details),selected:chosen?.id??null};
  });
  return {origin,radius,kind:plan.kind,homeCell:plan.home.cell,dates:plan.dates,
    init:new Date(start.model.init).toISOString(),next:new Date(next.model.init).toISOString(),
    comparisons};
}

function run({sites,weeks}) {
  assert.deepEqual(P.defaults,{days:3,radius:100,direction:'either',scope:'free',sameCoast:false});
  assert.deepEqual(W.defaults,{wind:5,gust:15,daytime:75});
  assert.equal(W.comfortCutoff,80);
  assert(sites.length&&sites.every(P.eligible));
  assert.equal(new Set(sites.map(s=>s.id)).size,sites.length);
  const rows=[];
  for(const week of weeks){
    assert.equal(week.length,8);
    const frames=week.map(run=>frame(sites,run,delay));
    assert(frames.every((f,i)=>f.clock===frames[0].clock+i*12*3600000),'Issue spacing changed');
    for(let i=0;i<8;i+=2){
      for(const radius of radii)for(const s of sites){
        rows.push(episode(sites,frames[i],frames[i+1],s.id,radius));
      }
    }
  }
  return {prefs:W.defaults,options:P.defaults,cutoff:W.comfortCutoff,node:process.version,
    timezoneData:process.versions.tz,delay,radii,scenarios,rows};
}

if(require.main===module)process.stdout.write(JSON.stringify(run(JSON.parse(fs.readFileSync(0,'utf8')))));
module.exports={run,nearestOther};
