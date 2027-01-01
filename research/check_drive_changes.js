// Run the actual saved-drive checks on synthetic plans from received IFS issues.
'use strict';
const P=require('./planner.js'),W=require('./wind.js'),Changes=require('./drive_changes.js');
const assert=require('node:assert/strict');

function replay({sites,runs,cases}){
  const models=runs.map(f=>f&&W.build(f,sites,Date.parse(f.fetched)));
  return cases.map(({index,origin,target,dates})=>{
    const model=models[index],next=models[index+1],prior=models[index-1];
    const arrival={origin,destination:target,date:dates[0],hour:12};
    const args={origin,days:5,arrival};
    const preview=P.evaluate(sites,model,args);
    const plan=P.issue(sites,model,args,model.fetched);
    assert.equal(plan.target,target);
    assert(P.valid(plan)&&plan.kind==='move'&&plan.options.arrival?.hour===12);
    assert.deepEqual(plan.dates,dates);
    const previous=prior?P.repeatDrive(preview,model,prior):null;
    if(prior)assert.equal(typeof previous.pass,'boolean');
    const entry={plan,checked:plan.init};
    const a=P.assess(entry,sites,next,next.fetched);
    assert.equal(a.state,'held');
    const check=P.checkMove(a.entry,sites,next,next.fetched);
    assert.equal(check.state,'full');
    assert.equal(check.review,false);
    assert.equal(check.outcome,check.misses.length?'short':'enough');
    const before=JSON.stringify([a.entry,check]);
    const focus=Changes.focus(plan,check);
    assert.equal(JSON.stringify([a.entry,check]),before);
    const scores=camps=>camps.map(s=>[s.daytime,s.general]);
    return {preview:previous?!previous.pass:null,misses:check.misses,
      net:check.current.high-check.current.stay,original:check.original.high-check.original.stay,
      saved:scores([plan.home,plan.alternatives[0]]),latest:scores(check.scores),
      days:check.shortfall?.days??null,focus};
  });
}
const source=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
process.stdout.write(JSON.stringify(replay(source)));
