// Replay the original proposed drive as a saved, noon-setup plan at actual receipt times.
'use strict';
const W=require('./wind.js'),P=require('./planner.js'),S=require('./setup_range.js');
const assert=require('node:assert/strict');

function replay({sites,runs}){
  const models=runs.map(f=>f&&W.build(f,sites,Date.parse(f.fetched)));
  const selected=[];
  for(const [index,model] of models.entries()){
    if(!model)continue;
    for(const {id:origin} of sites.filter(P.eligible)){
      const p=P.evaluate(sites,model,{origin,days:5});
      if(p.kind!=='move')continue;
      const target=p.target,dates=p.dates;
      const arrival={origin,destination:target,date:dates[0],hour:12};
      const plan=P.issue(sites,model,{...p.options,arrival},model.fetched);
      assert(P.valid(plan)&&plan.kind==='move'&&plan.target===target);
      selected.push({index,origin,target,plan});
    }
  }
  return selected.map(({index,origin,target,plan})=>{
    const next=models[index+1],row={index,origin,target};
    if(next===undefined)return {...row,state:'end'};
    if(!next)return {...row,state:'missing'};
    assert.equal(next.init-plan.init,43200000);
    assert(next.fetched>plan.fetched&&!next.warning);
    const midnight=[];
    for(const site of [plan.home,plan.alternatives[0]]){
      const id=site.id;
      if(next.bySite[id]?.cell!==site.cell)return {...row,state:'grid'};
      const first=models[index].bySite[id].days.find(d=>d.date===plan.dates[0]);
      midnight.push(first.hours[0].utc);
    }
    const start=Math.min(...midnight);
    if(next.fetched>start+9*3600000)return {...row,state:'late'};
    for(const id of [origin,target])for(const date of plan.dates){
      const hours=m=>m.bySite[id].days.find(d=>d.date===date).hours
        .filter(h=>h.hour>=9&&h.hour<17).map(h=>h.utc);
      const before=hours(models[index]),after=hours(next);
      assert.equal(before.length,8);
      assert.deepEqual(before,after);
      assert(before[0]>=next.fetched);
    }
    const snapshot=JSON.stringify(plan);
    const review=P.checkMove({plan,checked:plan.init},sites,next,next.fetched);
    const state=next.fetched<start?'full':'morning';
    assert.equal(review.state,state==='full'?'full':'remaining');
    if(review.review){
      assert(!review.daySlots);
      return {...row,state:'warning'};
    }
    const a=P.outdoorTime(plan,12),b=P.outdoorTime(plan,12,review);
    const views=[2,3,4].map(n=>S.outingUpdate(a,b,n));
    assert(views.every(Boolean));
    assert.equal(JSON.stringify(plan),snapshot);
    return {...row,state,views};
  });
}
if(process.argv.includes('--replay')){
  const source=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
  process.stdout.write(JSON.stringify(replay(source)));
}
