// Private, offline adapter. Compare each preview with the actual changed settings.
'use strict';
const fs=require('node:fs');
const assert=require('node:assert/strict');
const P=require('./planner.js');
const W=require('./wind.js');

function replay({sites,run}){
  const model=W.build(run,sites,Date.parse(run.fetched));
  const rows=[];
  assert(!model.warning);
  for(const home of sites.filter(P.eligible)){
    for(let start=1;start<=6;start++)for(let end=start+1;end<=7;end++){
      const options={origin:home.id,days:end,wait:start>2?start-1:start===2,
        scope:'beach',direction:'either',sameCoast:false,radius:100};
      const plan=P.evaluate(sites,model,options);
      assert(['watch','move','stay'].includes(plan.kind));
      const dates=Array.from({length:end},(_,i)=>'Dec '+(16+i)+', 2026');
      assert.deepEqual(plan.dates,dates);
      assert.equal(P.remaining(plan),end-start+1);
      const row={origin:home.id,start,end,watch:plan.kind==='watch'};
      const change=setting=>P.evaluate(sites,model,{...options,...setting});
      for(const offer of P.widen(sites,model,plan)){
        const key=offer.radius?'wider':'local';
        assert(row.watch&&!row[key]);
        const setting=offer.radius?{radius:offer.radius}:{scope:offer.scope};
        const fresh=change(setting),a=fresh.alternatives[0];
        assert.equal(fresh.alternatives.length,offer.count);
        assert.deepEqual(offer.lead,a);
        assert.deepEqual(fresh.dates,dates);
        const passing=hour=>{
          if(fresh.kind!=='move')return false;
          const arrival={origin:home.id,destination:a.id,date:dates[start-1],hour};
          const after=change({...setting,arrival});
          assert.equal(after.alternatives[0].id,a.id);
          assert(['stay','move'].includes(after.kind));
          return after.kind==='move';
        };
        const lost=hour=>fresh.kind==='move'?P.travel(a,P.remaining(fresh),hour).lost:0;
        row[key]={change:offer.radius??offer.scope,count:offer.count,id:a.id,km:a.km,limit:P.roadLimit(a),
          gain:a.gain,general:a.generalGain,hours:a.hoursGained,wind:fresh.kind==='move',
          lost_noon:lost(12),lost_afternoon:lost(15),
          noon:passing(12),afternoon:passing(15)};
      }
      rows.push(row);
    }
  }
  return rows;
}

if(require.main===module)process.stdout.write(JSON.stringify(replay(JSON.parse(fs.readFileSync(0,'utf8')))));
module.exports={replay};
