// Local pipe for morning.py. Only the Python aggregates may leave the replay.
'use strict';
const assert=require('node:assert/strict');
const W=require('./wind.js'),P=require('./planner.js');
const {sites,runs}=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
const local=(s,day,hour,min=0)=>Date.UTC(2026,11,day,hour+(s.state==='BC'?8:7),min);
const models=new Map(),rows=[];
function available(at){
  if(!models.has(at)){
    const f=runs.findLast(r=>r&&Date.parse(r.fetched)<=at);
    models.set(at,W.build(f,sites,at));
  }
  return models.get(at);
}
const iso=t=>new Date(t).toISOString().replace('.000Z','Z');
for(const scope of ['free','all'])for(let day=18;day<=28;day++)for(const s of sites.filter(P.eligible)){
  const time=local(s,day,20),opening=available(time);
  const plan=opening.warning?null:P.issue(sites,opening,{origin:s.id,scope,days:5},time);
  if(plan)assert.ok(P.valid(plan));
  for(const [hour,minute] of [[8,0],[10,30]]){
    const now=local(s,day+1,hour,minute),model=available(now);
    const row={scope,day,hour,origin:s.id,at:iso(time),now:iso(now),kind:plan?.kind??'missing',
      saved:plan&&iso(plan.init),morning:model.warning?null:iso(model.init)};
    rows.push(row);
    if(plan?.kind!=='move')continue;
    const target=P.destination(plan);
    Object.assign(row,{target:target.id,cells:[plan.home.cell,target.cell]});
    if(model.warning||model.init===plan.init)continue;
    const entry={plan,checked:plan.init},before=JSON.stringify(entry);
    const review=P.assess(entry,sites,model,now);
    const r=P.checkMove(review.entry,sites,model,now,undefined,s);
    assert.equal(r.state,'remaining');
    assert.equal(JSON.stringify(entry)===before,true);
    assert.equal(r.required,5);
    row.warning=r.review;
    const change=P.departureChange(plan,r,12);
    if(r.review){assert.equal(change,null);continue}
    assert.equal(change.rows.length,1);
    const noon=r.setups.find(t=>t.hour===12);
    Object.assign(row,{first:r.first,elapsed:change.elapsed,change:change.rows[0],
      counts:[plan.home.hours,noon.saved,r.original.stay,r.current.stay,noon.latest]});
  }
}
process.stdout.write(JSON.stringify(rows));
