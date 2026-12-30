// Private, in-memory trials. Never feed map distances to operational plans.
'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs'),P=require('./planner.js'),W=require('./wind.js');
const {sites,runs,layers,cases}=JSON.parse(fs.readFileSync(0,'utf8'));
const models=runs.map(r=>r&&W.build(r,sites,Date.parse(r.fetched)));
function measure({index,origin,scope,target,dates}){
  const run=options=>P.evaluate(sites,models[index],options);
  let options={origin,scope:scope==='backup'?'beach':scope,radius:100,days:5};
  let p=run(options),reversal=null;
  assert.equal(p.kind,'move');
  if(scope==='backup'){
    const free=P.roadTest(layers,p.home,p.alternatives[0]);
    const road={origin,destination:p.target,date:dates[0],blocked:true,km:null};
    const veto=run({...options,road});
    const offer=P.paidBackup(sites,models[index],veto);
    assert.equal(offer.lead.id,target);
    assert.equal(offer.scope,'beach_all');
    const drive={origin,destination:target,date:dates[0]};
    options={...options,scope:offer.scope,drive};
    p=run(options);
    reversal=P.roadReversal(free,P.roadTest(layers,p.home,p.alternatives[0]));
  }
  assert.equal(p.kind,'move');
  assert.equal(p.target,target);
  assert.deepEqual(p.dates,dates);
  const a=p.alternatives[0],test=P.roadTest(layers,p.home,a);
  assert(test);
  const trials=test.values.map(value=>{
    if(!Number.isInteger(value))return value;
    const km=Math.max(value,P.minimumRoad(a));
    const trip={origin,destination:target,date:dates[0]},road={...trip,km,blocked:false};
    const check=extra=>{
      const result=run({...options,road,...extra});
      assert.equal(result.alternatives[0].id,target);
      assert.deepEqual(result.dates,dates);
      assert(['stay','move'].includes(result.kind));
      assert.equal(result.target,result.kind==='move'?target:origin);
      return result.kind==='move';
    };
    return {km,move:check({}),noon:check({arrival:{...trip,hour:12}})};
  });
  const result={index,origin,scope,target,limit:test.limit,values:test.values,trials,reversal};
  if(layers.surfaces)result.surface=P.surfaceChoices(layers,p.home,a);
  return result;
}
process.stdout.write(JSON.stringify(cases.map(measure)));
