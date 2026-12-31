// Run in a temporary directory alongside the two checked Stage 139 modules.
'use strict';
const assert=require('node:assert/strict');
const P=require('./planner.js'),W=require('./wind.js');
const batches=JSON.parse(require('node:fs').readFileSync(0,'utf8'));

function replay({profile,previous,current,later}){
  const {layers}=profile;
  const sites=profile.sites.map(s=>({...s,name:s.id}));
  const opening=Date.parse(current.init)+16*3600000;
  const follow=opening+12*3600000;
  const model=W.build(current,sites,opening);
  const old=previous&&W.build(previous,sites,Date.parse(previous.fetched));
  const next=later&&W.build(later,sites,follow);
  const rows=[],results=[];
  for(const wait of [false,true])for(const origin of sites.filter(P.eligible))for(const scope of ['free','beach_all']){
    const opts={origin:origin.id,scope,wait,days:wait?6:5,radius:100,direction:'either'};
    const p=P.evaluate(sites,model,opts,{preview:true});
    const row={origin:origin.id,scope,wait,kind:p.kind};
    rows.push(row);
    results.push(null);
    assert(['stay','watch','move'].includes(row.kind));
    if(row.kind!=='move')continue;
    const a=p.alternatives[0],limit=P.roadLimit(a);
    function fit(km){
      if(km==null||km<P.minimumRoad(a))return 'no_entry';
      return P.roadGaps(layers,p.home,a,km)?.result??'missing';
    }
    Object.assign(row,{target:a.id,cap:limit<P.minimumRoad(a)?0:limit,opening:fit(limit)});
    if(!['mixed','within'].includes(row.opening))continue;
    const prior=P.driveAgreement(p,model,old);
    assert.equal(Boolean(prior),Boolean(previous));
    row.previous=!prior?null:prior.previous.miss?'direct':fit(prior.previous.km);
    row.example=['passes','conditional'].includes(p.windTest.split.result)?fit(p.windLimits.split):'direct';
    if(!next)continue;
    const plan=P.issue(sites,model,opts,opening);
    assert(P.valid(plan)&&plan.target===p.target&&plan.kind==='move');
    const entry={plan,checked:plan.init},snapshot=JSON.stringify(entry);
    const assessment=P.assess(entry,sites,next,follow);
    assert(['held','worse'].includes(assessment.state));
    const r=P.checkMove(assessment.entry,sites,next,follow);
    assert.equal(r.state,'full');
    assert.equal(JSON.stringify(entry),snapshot);
    results[results.length-1]=r.review?'warning':r.outcome==='short'?'direct':fit(r.roadLimit);
  }
  return {rows,results};
}
process.stdout.write(JSON.stringify(batches.map(replay)));
