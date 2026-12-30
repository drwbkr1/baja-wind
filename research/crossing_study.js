// Exercise the real decision and preview logic on the archived original receipts.
'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict');
const W=require('./wind.js'),P=require('./planner.js');
function replay({sites,runs,links,detours}){
  const rows=[];
  for(const [index,run] of runs.entries()){
    if(!run)continue;
    const model=W.build(run,sites,Date.parse(run.fetched));
    assert(!model.warning);
    for(const s of sites.filter(P.eligible))for(const radius of [100,200,300]){
      const origin=s.id,opts={origin,radius,scope:'free',days:5};
      const p=P.evaluate(sites,model,opts);
      assert(['stay','watch','move'].includes(p.kind));
      const r={index,origin,radius,kind:p.kind,target:p.target,dates:p.dates,choices:p.alternatives.length};
      rows.push(r);
      if(p.kind!=='move')continue;
      const a=p.alternatives[0];
      const test=P.crossingTest(links,p.home,a);
      if(!test)continue;
      r.test=test;
      r.osm=P.detourRisk(detours,origin,a,p.home.coast);
      const trial=new Set([test.limit,test.limit+1]);
      for(const d of test.values)if(Number.isInteger(d))trial.add(Math.max(P.minimumRoad(a),d));
      for(const km of trial){
        const road={origin,destination:a.id,date:p.dates[0],km,blocked:false};
        const result=P.evaluate(sites,model,{...opts,road});
        assert.equal(result.alternatives[0].id,a.id);
        assert.equal(result.kind,km<=test.limit?'move':'stay');
        assert.equal(result.target,km<=test.limit?a.id:origin);
      }
      r.trials=trial.size;
    }
  }
  return rows;
}
if(require.main===module)process.stdout.write(JSON.stringify(replay(JSON.parse(fs.readFileSync(0,'utf8')))));
module.exports={replay};
