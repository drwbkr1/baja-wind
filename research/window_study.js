// Same forecast and three-day length, different start dates. No browser state.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const P = require('./planner.js');
const W = require('./wind.js');
const {frame} = require('./stability.js');

function opening(sites, model, clock, origin, wait) {
  const p=P.issue(sites,model,{origin,days:3+wait,wait:wait||false},clock);
  assert(P.valid(p));
  assert.equal(P.remaining(p),3);
  assert(!p.excluded.some(s=>['dates','forecast'].includes(s.reason)));
  const dates=p.dates.slice(wait);
  const rows=P.daylight(p);
  assert.equal(rows.length,p.dates.length);
  for(const [i,d] of p.baseline.entries()){
    const id=i<wait?origin:p.target;
    const ref=model.bySite[id].days[i+1];
    assert.equal(d.site,id);
    assert.equal(d.date,ref.date);
    assert.deepEqual(d.hours,ref.hours.map(({utc,hour,score})=>({utc,hour,score})));
    assert.equal(rows[i].away,id!==origin);
  }
  if(wait){
    // Expose only the three compared days to the ordinary planner.
    const bySite=Object.fromEntries(Object.entries(model.bySite).map(([id,g])=>
      [id,{...g,days:g.days.slice(wait,wait+4),extraDate:undefined}]));
    const fresh=P.evaluate(sites,{...model,bySite},{origin,days:3});
    const metrics=s=>[s.id,s.hours,s.daytime,s.general,s.firstComfort,s.misses];
    const summary=r=>[r.kind,r.target,metrics(r.home),r.alternatives.map(metrics),r.windTest,P.hourBalance(r)];
    assert.deepEqual(fresh.dates,dates);
    assert.deepEqual(summary(p),summary(fresh));
  }
  return {kind:p.kind,target:p.target,dates,qualified:p.alternatives.filter(a=>!a.misses.length).map(a=>a.id)};
}

function run({sites,weeks}){
  assert.deepEqual(P.defaults,{days:3,radius:100,direction:'either',scope:'free',sameCoast:false});
  assert.deepEqual(W.defaults,{wind:5,gust:15,daytime:75});
  assert.equal(W.comfortCutoff,80);
  const rows=[];
  for(const week of weeks){
    for(const i of [0,2,4,6]){
      const {model,clock}=frame(sites,week[i],10);
      for(const {id:origin} of sites){
        rows.push({init:week[i].init,origin,early:opening(sites,model,clock,origin,0),
          later:opening(sites,model,clock,origin,2)});
      }
    }
  }
  return {node:process.version,timezoneData:process.versions.tz,rows};
}
if(require.main===module)process.stdout.write(JSON.stringify(run(JSON.parse(fs.readFileSync(0,'utf8')))));
