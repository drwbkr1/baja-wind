// Offline sensitivity test. Map inputs are never embedded in the atlas.
'use strict';
const fs=require('node:fs');
const assert=require('node:assert/strict');
const W=require('./wind.js');
const P=require('./planner.js');
const {frame}=require('./stability.js');

function opening(sites,f,origin,roads,days){
  const p=P.evaluate(sites,f.model,{origin,days});
  assert(['move','stay','watch'].includes(p.kind));
  assert(!p.excluded.some(s=>['forecast','dates'].includes(s.reason)));
  const choices=p.alternatives.filter(a=>!a.misses.length);
  assert.equal(choices.length>0,p.kind==='move');
  const drives=choices.map(a=>{
    const drive={origin,destination:a.id,date:p.dates[0]};
    const tests=[];
    // Reuse identical trials across profiles if the rounded lengths coincide.
    const lengths=roads.get(origin+'|'+a.id);
    assert(lengths);
    const kmSet=new Set();
    for(const length of lengths){
      if(length===null)continue;
      kmSet.add(Math.ceil(a.km));
      kmSet.add(Math.ceil(a.km)+50);
      kmSet.add(Math.ceil(Math.max(a.km,length)));
    }
    const bounds=P.driveEstimate(a,days);
    assert(bounds);
    for(const km of kmSet)for(const hour of [12,15]){
      const estimate=P.driveEstimate(a,days,km,hour);
      const result=P.evaluate(sites,f.model,{origin,days,drive,road:{...drive,km,blocked:false},arrival:{...drive,hour}});
      assert.equal(result.alternatives[0].id,a.id);
      assert.deepEqual(result.dates,p.dates);
      assert.equal(result.kind,estimate.outcome==='enough'?'move':'stay');
      assert.equal(estimate.low,estimate.high);
      tests.push({km,hour,net:estimate.low,outcome:estimate.outcome});
    }
    return {id:a.id,km:a.km,gain:a.gain,bounds,tests};
  });
  return {origin,dates:p.dates,kind:p.kind,drives};
}

function run({sites,weeks,links,days=3}){
  assert.deepEqual(W.defaults,{wind:5,gust:15,daytime:75});
  assert.equal(W.comfortCutoff,80);
  assert.deepEqual(P.defaults,{days:3,radius:100,direction:'either',scope:'free',sameCoast:false});
  const roads=new Map(links.map(([a,b,...lengths])=>[a+'|'+b,lengths]));
  assert.equal(roads.size,links.length);
  const blocks=weeks.flatMap(week=>[0,2,4,6].map(i=>{
    const f=frame(sites,week[i],10);
    return {init:week[i].init,openings:sites.map(s=>opening(sites,f,s.id,roads,days))};
  }));
  return {blocks,node:process.version,timezone:process.versions.tz};
}

if(require.main===module)process.stdout.write(JSON.stringify(run(JSON.parse(fs.readFileSync(0,'utf8')))));
