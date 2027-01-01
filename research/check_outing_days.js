// Check the actual local-hour table for each original alternative. No file or network output.
'use strict';
const assert=require('node:assert/strict');
const W=require('./wind.js'),P=require('./planner.js'),S=require('./setup_range.js');

function replay({sites,runs}){
  const out=[];
  for(const [index,f] of runs.entries()){
    if(!f)continue;
    const model=W.build(f,sites,Date.parse(f.fetched));
    for(const {id:origin} of sites.filter(P.eligible)){
      for(let days=2;days<=7;days++){
        const p=P.evaluate(sites,model,{origin,days},{preview:true});
        const best=p.alternatives[0],target=best?.id||null,before=JSON.stringify(p);
        const view=S.outingDays(P.outdoorTime(p));
        if(!best)assert.equal(view,null);
        else{
          assert(view&&view.move.length===9);
          assert.equal(view.date,p.dates[0]);
          for(const [i,choice] of view.move.entries()){
            const single=S.outingDays(P.outdoorTime(p,i+9));
            assert.deepEqual(single,{...view,move:[choice]});
            assert.equal(choice.hours-view.stay.hours,S.travelDay(p,i+9).net);
          }
        }
        assert.equal(JSON.stringify(p),before);
        out.push({index,origin,days,target,kind:p.kind,view});
      }
    }
  }
  return out;
}

if(process.argv.includes('--replay')){
  const source=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
  process.stdout.write(JSON.stringify(replay(source)));
}
