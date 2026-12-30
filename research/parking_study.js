// Remove screened options only in this private replay. Keep every starting camp.
'use strict';
const fs=require('node:fs');
const assert=require('node:assert/strict');
const P=require('./planner.js');
const W=require('./wind.js');

function replay({sites,runs,screens}){
  const rows=[];
  for(const [index,f] of runs.entries()){
    if(!f)continue;
    const model=W.build(f,sites,Date.parse(f.fetched));
    for(const s of sites.filter(P.eligible)){
      const origin=s.id;
      for(const scope of ['beach','free','beach_all']){
        const options={origin,scope,days:5,radius:100};
        const base=P.evaluate(sites,model,options);
        const passes=base.alternatives.filter(a=>!a.misses.length);
        for(const [screen,closed] of Object.entries(screens)){
          const open=sites.filter(t=>t.id===origin||!closed.includes(t.id));
          const after=P.evaluate(open,model,options);
          const row={index,origin,scope,screen,dates:base.dates,kind:base.kind,first:base.target,
            before:base.alternatives.length,passing:passes.map(a=>a.id),after:after.kind,
            target:after.target,remaining:after.alternatives.length};
          assert.deepEqual(after.dates,base.dates);
          if(base.kind==='move'){
            row.hours=passes[0].hoursGained;
            row.gain=passes[0].gain;
          }
          if(after.kind==='move'){
            const a=after.alternatives[0];
            const arrival={origin,destination:a.id,date:after.dates[0],hour:12};
            const noon=P.evaluate(open,model,{...options,arrival});
            assert(['stay','move'].includes(noon.kind));
            assert.equal(noon.alternatives[0].id,a.id);
            row.noon=noon.kind==='move';
            row.newHours=a.hoursGained;
            row.newGain=a.gain;
          }
          rows.push(row);
        }
      }
    }
  }
  return rows;
}
if(require.main===module)process.stdout.write(JSON.stringify(replay(JSON.parse(fs.readFileSync(0,'utf8')))));
