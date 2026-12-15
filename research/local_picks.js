// Retrospective, fixed weekend searches. Simulated availability never enters the archive.
'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const W=require('./wind.js');
const P=require('./planner.js');
const {frame}=require('./stability.js');

function weekend(week,sites){
  assert.equal(week.length,8);
  const monday=Date.parse(week[0].init);
  assert.equal(new Date(monday).getUTCDay(),1);
  assert.equal(monday%86400000,0);
  const dates=Array.from({length:3},(_,i)=>W.local(monday+(4+i)*86400000+18*3600000,'BC').date);
  const grids=new Map();
  return week.map((run,i)=>{
    assert.equal(Date.parse(run.init),monday+i*12*3600000);
    const {model,clock}=frame(sites,run,10);
    const start=4-Math.floor(i/2); // Next full Friday is day 4 on Monday and day 1 on Thursday.
    const forecasts={};
    for(const s of sites){
      const g=model.bySite[s.id],period=W.period(g,start,3);
      assert(period&&g.cell,'Incomplete weekend');
      assert.deepEqual(period.days.map(d=>d.date),dates,'Weekend dates changed');
      assert(clock<period.days[0].hours[0].utc);
      if(i===0)grids.set(s.id,g.cell);
      assert.equal(g.cell,grids.get(s.id),'Model point changed');
      forecasts[s.id]={cell:g.cell,friday:Math.round(period.days[0].comfort.daytime),
        score:Math.round(period.comfort.daytime),hours:period.comfort.comfortable};
    }
    return {model,start,forecasts,dates,init:run.init};
  });
}

function search(frames,beaches,origin,radius){
  const options=P.nearby(beaches,origin,radius);
  const ids=options.map(s=>s.id).sort();
  const points=[...new Set(ids.map(id=>frames[0].forecasts[id].cell))].sort();
  const row={center:origin.id,state:origin.state,radius,ids,points};
  if(points.length<2)return row;
  const rank=({model,start},length)=>{
    const result=W.shortlist(options,model,start,'daytime',length);
    assert.equal(result.picks.length,Math.min(3,points.length));
    return result.picks[0].id;
  };
  row.friday=rank(frames[0],1);
  row.leaders=frames.map(f=>rank(f,3));
  return row;
}

function run({sites,weeks}){
  assert.deepEqual(W.defaults,{wind:5,gust:15,daytime:75});
  assert.equal(W.comfortCutoff,80);
  assert(sites.every(P.eligible));
  const beaches=sites.filter(W.freeBeach);
  assert.equal(beaches.length,12);
  const results=weeks.map(week=>{
    const frames=weekend(week,beaches);
    const searches=[100,200].flatMap(radius=>sites.map(s=>search(frames,beaches,s,radius)));
    return {dates:frames[0].dates,issues:frames.map(({init,forecasts})=>({init,forecasts})),searches};
  });
  return {node:process.version,timezoneData:process.versions.tz,delay:10,prefs:W.defaults,
    cutoff:W.comfortCutoff,weeks:results};
}

if(require.main===module)process.stdout.write(JSON.stringify(run(JSON.parse(fs.readFileSync(0,'utf8')))));
module.exports={weekend,search};
