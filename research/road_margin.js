// Check the Python thresholds against full planner decisions on the same fixed drives.
'use strict';
const fs=require('node:fs');
const assert=require('node:assert/strict');
const P=require('./planner.js');
const W=require('./wind.js');

function verify({sites,run,cases,extra}){
  const model=W.build(run,sites,Date.parse(run.fetched));
  assert(!model.warning);
  let checks=0;
  for(const r of cases){
    const {origin,direction,start,end,destination,limit,minimum}=r;
    const opts={origin,direction,scope:'beach_all',days:end,wait:start>2?start-1:start===2,
      radius:100,sameCoast:false};
    const p=P.evaluate(sites,model,opts);
    assert.equal(p.kind,'move');
    assert.equal(p.target,destination);
    const a=p.alternatives[0];
    assert.equal(P.minimumRoad(a),minimum);
    assert.equal(P.roadLimit(a),limit);
    const trip={origin,destination,date:p.dates[start-1]};
    const lengths=new Set([limit,limit+1]);
    for(const x of r.lengths)for(const d of extra)lengths.add(x+d);
    for(const km of lengths){
      for(const hour of [12,15]){
        const travel={road:{...trip,km,blocked:false},arrival:{...trip,hour}};
        const q=P.evaluate(sites,model,{...opts,...travel});
        assert.equal(q.alternatives[0].id,destination);
        assert.equal(q.alternatives[0].misses.includes('road'),km>limit);
        const pass=km<=limit&&(hour===12?r.noon:r.afternoon);
        assert.equal(q.kind,pass?'move':'stay');
        assert.equal(q.target,pass?destination:origin);
        checks++;
      }
    }
  }
  return checks;
}
if(require.main===module)console.log(verify(JSON.parse(fs.readFileSync(0,'utf8'))));
module.exports={verify};
