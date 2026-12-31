// Simulated decisions using archived campsite receipts. No browser storage.
'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict');
const P=require('./planner.js'),W=require('./wind.js');

function follow(sites,p,next){
  if(!next)return {status:'missing'};
  const endpoints=[p.home,p.alternatives[0]];
  for(const camp of endpoints){
    const site=sites.find(s=>s.id===camp.id);
    const first=p.baseline[P.departure(p)].hours.find(h=>h.hour===9);
    const local=W.local(first.utc,site.state);
    const cutoff=first.utc+(9-local.hour)*3600000;
    assert.equal(W.local(cutoff,site.state).date,p.dates[P.departure(p)]);
    if(next.fetched>cutoff)return {status:'late'};
    if(camp.cell!==next.bySite[camp.id]?.cell)return {status:'grid'};
  }
  const entry={plan:p,checked:p.init},before=JSON.stringify(entry);
  const assessment=P.assess(entry,sites,next,next.fetched);
  assert(['worse','held'].includes(assessment.state));
  const check=P.checkMove(assessment.entry,sites,next,next.fetched);
  assert(['full','remaining'].includes(check.state));
  assert.deepEqual(check.first,[9,9]);
  const review=assessment.state==='worse';
  assert.equal(check.review,review);
  if(review){
    assert.equal(P.gainHours(p,check,12),null);
    return {status:'warning'};
  }
  const scenarios=[];
  for(let hour=9;hour<=17;hour++){
    const gain=P.gainHours(p,check,hour);
    assert(gain);
    if(check.state==='remaining'){
      const t=check.setups.find(t=>t.hour===hour);
      assert.equal(gain.added-gain.lost,t.latest-check.current.stay);
    }else{
      const trial={origin:p.home.id,destination:p.target,date:p.dates[P.departure(p)],hour};
      const checked=P.checkMove(assessment.entry,sites,next,next.fetched,trial);
      assert.equal(checked.state,'full');
      assert.equal(gain.added-gain.lost,checked.current.high-checked.current.stay);
    }
    scenarios.push(gain);
  }
  assert.equal(JSON.stringify(entry),before);
  return {status:check.state,scenarios};
}

function replay({sites,runs}){
  const models=runs.map(f=>f&&W.build(f,sites,Date.parse(f.fetched)));
  const rows=[];
  for(let i=0;i<models.length-1;i++){
    const model=models[i];
    if(!model)continue;
    for(const s of sites.filter(P.eligible))for(const scope of ['free','beach_all'])for(const wait of [false,true]){
      const options={origin:s.id,scope,wait,days:5+Number(wait),radius:100,direction:'either'};
      const plan=P.issue(sites,model,options,model.fetched);
      assert(P.valid(plan));
      const r={index:i,origin:s.id,scope,wait,kind:plan.kind,target:plan.target,
        dates:plan.dates.slice(P.departure(plan)),choices:plan.alternatives.length};
      if(plan.kind==='move')Object.assign(r,follow(sites,plan,models[i+1]));
      rows.push(r);
    }
  }
  return rows;
}
if(require.main===module)process.stdout.write(JSON.stringify(replay(JSON.parse(fs.readFileSync(0,'utf8')))));
module.exports={replay};
