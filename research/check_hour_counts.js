// Count both ends on the same local dates. Keep route details on this computer.
'use strict';
const assert=require('node:assert/strict');
const P=require('./planner.js'),W=require('./wind.js'),S=require('./stay_time.js'),M=require('./score_margin.js');

function replay({sites,runs}){
  const rows=[];
  for(const [index,f] of runs.entries()){
    if(!f)continue;
    const model=W.build(f,sites,Date.parse(f.fetched));
    for(const {id:origin} of sites.filter(P.eligible)){
      for(let days=2;days<=7;days++){
        const p=P.evaluate(sites,model,{origin,days},{preview:true});
        const a=p.alternatives[0],before=JSON.stringify(p);
        const check=S.compare(sites,model,p,{});
        const counts=M.stay(p,model,check);
        assert.equal(!!counts,p.kind==='stay'&&a.misses.includes('daytime')&&a.hoursGained>0);
        assert.equal(JSON.stringify(p),before);
        rows.push({index,origin,days,kind:p.kind,target:a?.id||null,counts});
      }
    }
  }
  return rows;
}

if(process.argv.includes('--replay')){
  const source=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
  process.stdout.write(JSON.stringify(replay(source)));
}
