// Historical wind choices, before any new measurement or alternative is selected.
'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const P=require('./planner.js'),W=require('./wind.js'),{frame}=require('./stability.js');

function replay({sites,runs,layers,tests,autumn}){
  const rows=[];
  const models=runs.map(r=>r&&(autumn?frame(sites,r,10).model:W.build(r,sites,Date.parse(r.fetched))));
  const days=autumn?3:5;
  for(const [index,model] of models.entries()){
    if(!model||autumn&&index%2)continue;
    assert(!model.warning);
    for(const scope of autumn?['free']:['beach','beach_all'])for(const s of sites.filter(P.eligible)){
      const origin=s.id,options={origin,days,scope,radius:100};
      const p=P.evaluate(sites,model,options);
      assert(['move','stay','watch'].includes(p.kind));
      const choices=p.alternatives.filter(a=>!a.misses.length);
      const row={index,scope,origin,kind:p.kind,dates:p.dates,
        choices:choices.map(a=>({id:a.id,cell:a.cell,limit:P.roadLimit(a)})),trials:[]};
      rows.push(row);
      if(!choices.length)continue;
      for(const [col,hour,rounding] of tests){
        const drives=choices.map(a=>{
          const measurement=P.roadTest(layers[rounding],p.home,a);
          assert(measurement);
          const value=measurement.values[col];
          if(typeof value==='string')return {status:value};
          const km=Math.max(value,P.minimumRoad(a));
          const drive={origin,destination:a.id,date:p.dates[0]};
          const trip=P.evaluate(sites,model,{...options,drive,road:{...drive,km,blocked:false},
            arrival:{...drive,hour}});
          assert.deepEqual(trip.dates,p.dates);
          assert.equal(trip.alternatives[0].id,a.id);
          assert(['move','stay'].includes(trip.kind));
          const net=P.travel(a,days,hour).net;
          const status=km>measurement.limit?'distance':net<days?'setup':'pass';
          assert.equal(trip.kind==='move',status==='pass');
          return {status,km,net,trip};
        });
        // Freeze the shortest passing alternative in this issue, preserving rank on ties.
        let chosen=null;
        for(let i=1;i<drives.length;i++){
          const d=drives[i];
          if(d.status==='pass'&&(chosen===null||d.km<drives[chosen].km))chosen=i;
        }
        let follow=null;
        if(chosen!==null){
          const next=models[index+1];
          const check=next?P.repeatDrive(drives[chosen].trip,model,next,1):{unavailable:'missing'};
          follow=check.unavailable||(check.pass?'pass':'fail');
        }
        row.trials.push({drives:drives.map(({trip,...d})=>d),chosen,follow});
      }
    }
  }
  return rows;
}
if(require.main===module)process.stdout.write(JSON.stringify(replay(JSON.parse(fs.readFileSync(0,'utf8')))));
