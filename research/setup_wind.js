// Recheck the opening plans on the Stage 127 calendar without browser storage.
'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs'),P=require('./planner.js'),W=require('./wind.js');

function inspect(plan,check,by){
  const t=check.windTest;
  const limits=P.windDeadlines(plan,t,check.windSetup,by);
  assert(limits);
  const result={};
  for(const k of ['forecast','calmer','windier','split']){
    const key=limits[k]??null;
    const r=t[k];
    assert.equal(['passes','travel','conditional'].includes(r.result),key!==null);
    result[k]={limit:key,...r};
  }
  return result;
}

function replay({sites,runs}){
  assert.deepEqual(W.defaults,{wind:5,gust:15,daytime:75});
  const rows=[];
  for(const [index,f] of runs.slice(0,-1).entries()){
    if(!f)continue;
    const clock=Date.parse(f.fetched),model=W.build(f,sites,clock);
    for(const {id:origin} of sites.filter(P.eligible))for(const scope of ['free','beach_all'])for(const wait of [false,true]){
      const options={origin,scope,days:wait?6:5,wait,direction:'either',radius:100};
      const p=P.issue(sites,model,options,clock);
      assert(P.valid(p));
      const {kind,target}=p,dates=p.dates.slice(P.departure(p));
      rows.push({index,origin,scope,wait,kind,target,dates});
      if(kind!=='move')continue;
      const opening=inspect(p,p),trials=[];
      const entry={plan:p,checked:p.init},saved=JSON.stringify(entry);
      for(let hour=9;hour<=17;hour++){
        const arrival={origin,destination:target,date:dates[0],hour};
        const direct=P.evaluate(sites,model,{...options,arrival});
        const check=P.checkMove(entry,sites,model,clock,arrival);
        assert(check.trial.same&&!check.review&&check.state==='full');
        const pass=hour<=opening.forecast.limit;
        assert.equal(pass,direct.kind==='move');
        assert.equal(pass,check.outcome==='enough');
        if(!pass){
          assert(!check.windTest&&!check.windSetup&&!direct.windSetup);
          trials.push(null);
          continue;
        }
        const result=inspect(p,check,hour);
        assert.deepEqual(inspect(direct,direct,hour),result);
        for(const k of Object.keys(result)){
          assert.equal(result[k].limit,opening[k].limit);
          assert.equal(result[k].result==='passes',hour<=opening[k].limit);
        }
        trials.push(result);
      }
      assert.equal(saved,JSON.stringify(entry));
      Object.assign(rows.at(-1),{opening,trials});
    }
  }
  return rows;
}

if(require.main===module)process.stdout.write(JSON.stringify(replay(JSON.parse(fs.readFileSync(0,'utf8')))));
module.exports={replay};
