// Recheck all original calls and both sides of every achievable road limit.
'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs'),P=require('./planner.js'),W=require('./wind.js');

function inspect(p,snapshot,profiles,km,hour){
  const roads=P.windRoads(p,snapshot);
  assert(roads);
  for(const [key,c] of Object.entries(profiles)){
    const tooFar=c.cap===null||km!=null&&km>c.cap;
    const low=c.nets[(hour??17)-9],high=c.nets[(hour??9)-9];
    const result=c.before||(tooFar?'daytime':c.after)||(high<5?'travel':low<5?'conditional':'passes');
    assert.deepEqual(snapshot.windTest[key],{low,high,result});
    const reason=result!=='daytime'?undefined:
      c.cap===null?{reason:c.gain<15?'floor':'direct'}:
      !c.cap?{reason:'whole'}:c.after?{reason:'also',other:c.after}:
      high<5?{reason:'setup'}:{reason:'road',km:c.cap,by:c.by};
    assert.deepEqual(roads[key],reason);
  }
}

function replay({sites,runs,original,moves,extras,setups}){
  assert.deepEqual(W.defaults,{wind:5,gust:15,daytime:75});
  const checks={searches:0,moves:0,trials:0,boundaries:0};
  for(const [index,f] of runs.slice(0,-1).entries()){
    if(!f)continue;
    const clock=Date.parse(f.fetched),model=W.build(f,sites,clock);
    for(const {id:origin} of sites.filter(P.eligible))for(const scope of ['free','beach_all'])for(const wait of [false,true]){
      const options={origin,scope,days:wait?6:5,wait,direction:'either',radius:100};
      const p=P.issue(sites,model,options,clock);
      assert(P.valid(p));
      const {kind,target}=p,dates=p.dates.slice(P.departure(p));
      const match=(r,expect)=>Object.entries(expect).forEach(([k,v])=>assert.deepEqual(r[k],v));
      const identity={index,origin,scope,wait,target,dates};
      match(original[checks.searches++],{...identity,kind});
      if(kind!=='move')continue;
      const r=moves[checks.moves++],alt=p.alternatives[0];
      match(r,identity);
      assert(!alt.backtrack&&Math.abs(r.km-alt.km)<1e-6);
      const limits=P.windDeadlines(p,p.windTest,p.windSetup);
      for(const [key,opening] of Object.entries(r.opening)){
        assert.deepEqual({...p.windTest[key],limit:limits[key]??null},opening);
      }
      inspect(p,p,r.profiles);
      const trip={origin,destination:target,date:dates[0]},entry={plan:p,checked:p.init},before=JSON.stringify(entry);
      function test(km,hour){
        const road={...trip,km,blocked:false},arrival={...trip,hour};
        const preview=P.evaluate(sites,model,{...options,road,arrival});
        const eligible=km<=r.profiles.forecast.cap&&hour<=r.profiles.forecast.by;
        assert.equal(preview.kind,eligible?'move':'stay');
        if(eligible)inspect(preview,preview,r.profiles,km,hour);
        else assert(!preview.windTest&&!preview.windDistance);
        return eligible;
      }
      const edges=new Set();
      for(const c of Object.values(r.profiles)){
        if(c.cap&&!c.before&&!c.after){
          edges.add(c.cap);
          edges.add(c.cap+1);
        }
      }
      for(const km of edges){
        test(km,9);
        checks.boundaries++;
      }
      for(const extra of extras)for(const hour of setups){
        const km=Math.ceil(alt.km)+extra;
        const eligible=test(km,hour);
        const check=P.checkMove(entry,sites,model,clock,{...trip,km,hour});
        assert(check.trial.same&&!check.review&&check.state==='full');
        assert.equal(check.outcome,eligible?'enough':'short');
        if(eligible)inspect(p,check,r.profiles,km,hour);
        else assert(!check.windTest&&!check.windDistance);
        checks.trials++;
      }
      assert.equal(before,JSON.stringify(entry));
    }
  }
  assert.equal(original.length,checks.searches);
  return checks;
}

if(require.main===module)process.stdout.write(JSON.stringify(replay(JSON.parse(fs.readFileSync(0,'utf8')))));
module.exports={replay};
