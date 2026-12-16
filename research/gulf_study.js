// Offline private replay. Bind both setup checks to the initial leading camp.
'use strict';
const fs=require('node:fs');
const assert=require('node:assert/strict');
const P=require('./planner.js');
const W=require('./wind.js');

function replay({before,after}){
  for(const group of [before,after]){
    group.model=W.build(group.run,group.sites,Date.parse(group.run.fetched));
    assert(!group.model.warning);
  }
  const old=new Set(before.sites.map(s=>s.id));
  const rows=[];
  for(const s of after.sites.filter(P.eligible)){
    const gulf=s.state==='BC'&&s.coast==='Gulf';
    for(const direction of gulf?['either','north','south']:['either']){
      for(let start=1;start<=6;start++)for(let end=start+1;end<=7;end++){
        const dates=Array.from({length:end},(_,i)=>'Dec '+(16+i)+', 2026');
        function run({sites,model},scope){
          const opts={origin:s.id,days:end,wait:start>2?start-1:start===2,
            direction,scope,radius:100,sameCoast:false};
          const p=P.evaluate(sites,model,opts);
          assert.deepEqual(p.dates,dates);
          assert.equal(P.remaining(p),end-start+1);
          const setup=hour=>{
            if(p.kind!=='move')return false;
            const arrival={origin:s.id,destination:p.target,date:dates[start-1],hour};
            const checked=P.evaluate(sites,model,{...opts,arrival});
            assert.equal(checked.alternatives[0].id,p.target);
            assert(['move','stay'].includes(checked.kind));
            return checked.kind==='move';
          };
          return {kind:p.kind,target:p.target,choices:p.alternatives.map(a=>a.id),
            noon:setup(12),afternoon:setup(15)};
        }
        const row={origin:s.id,start,end,direction,expanded:run(after,'beach_all')};
        if(old.has(s.id)){
          row.legacy=run(before,'free');
          row.corrected=run(before,'beach_all');
          row.free=run(before,'beach');
          assert.deepEqual(row.free,run(after,'beach'));
        }
        rows.push(row);
      }
    }
  }
  return rows;
}

if(require.main===module)process.stdout.write(JSON.stringify(replay(JSON.parse(fs.readFileSync(0,'utf8')))));
module.exports={replay};
