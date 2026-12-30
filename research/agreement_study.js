// Locked drives from the December comparison. Only synthetic travel inputs.
'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict');
const P=require('./planner.js'),W=require('./wind.js');
const {sites,runs,moves}=JSON.parse(fs.readFileSync(0,'utf8'));
const models=runs.map(r=>r&&W.build(r,sites,Date.parse(r.fetched)));
function replay({origin,index,scope,wait,target,dates}){
  const now=models[index],earlier=models[index-1];
  const options={origin,days:wait?6:5,scope,wait,radius:100};
  const route={origin,destination:target,date:dates[0]};
  const p=P.evaluate(sites,now,options);
  assert.equal(p.kind,'move');
  assert.equal(p.target,target);
  assert.deepEqual(p.dates.slice(P.departure(p)),dates);
  const alt=p.alternatives[0],baseline=JSON.stringify(p);
  const joint=P.driveAgreement(p,now,earlier);
  assert(joint);
  assert.equal(JSON.stringify(p),baseline);
  const added=Math.round(alt.km)+25;
  const distances=new Set([null,added]);
  for(const x of [joint.current,joint.previous])if(x.km!==null){
    distances.add(x.km);
    distances.add(x.km+1);
  }
  const trials=[];
  for(const km of distances)for(let hour=9;hour<=17;hour++){
    const o={...options,arrival:{...route,hour}};
    if(km!==null)o.road={...route,km,blocked:false};
    const plan=P.evaluate(sites,now,o),result=P.driveAgreement(plan,now,earlier);
    assert.equal(plan.alternatives[0].id,target);
    const current=plan.kind==='move';
    assert.equal(!!result,current);
    let both=false;
    if(current){
      assert.deepEqual(result.shared,joint.shared);
      const original=P.repeatDrive(plan,now,earlier);
      both=!!result.shared&&!result.distanceMiss&&!result.setupMiss;
      assert.equal(both,original.pass);
      assert.equal(result.previous.low,result.previous.high);
      assert.equal(result.previous.low,original.net);
      assert.equal(result.current.low,result.current.high);
      assert.equal(result.current.low,P.travel(plan.alternatives[0],5,hour).net);
    }
    trials.push({km,hour,current,both});
  }
  return {origin,index,scope,wait,target,dates,added,joint,trials};
}
process.stdout.write(JSON.stringify(moves.map(replay)));
