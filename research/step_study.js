// Offline sensitivity only. Never write a replacement to the forecast cache.
'use strict';
const fs=require('node:fs');
const assert=require('node:assert/strict');
const W=require('./wind.js');
const P=require('./planner.js');

function linear(grid,vector){
  const gust=grid.gust.slice(),speed=grid.speed.slice();
  const angle=i=>grid.direction[i]*Math.PI/180;
  let start=0;
  for(let end=1;end<gust.length;end++){
    if(W.modelStep(end).between)continue;
    for(let i=start+1;i<end;i++){
      const t=(i-start)/(end-start);
      gust[i]=(1-t)*gust[start]+t*gust[end];
      if(vector){
        const component=fn=>(1-t)*speed[start]*fn(angle(start))+t*speed[end]*fn(angle(end));
        speed[i]=Math.hypot(component(Math.cos),component(Math.sin));
      }
    }
    start=end;
  }
  return {...grid,gust,speed};
}

function evaluate(sites,fc,method){
  const data=method==='original'?fc.data:Object.fromEntries(Object.entries(fc.data)
    .map(([id,g])=>[id,linear(g,method==='vector')]));
  const model=W.build({...fc,data},sites,Date.parse(fc.fetched));
  return sites.filter(P.eligible).map(s=>{
    const days=model.bySite[s.id].days.slice(1).map(d=>{
      assert.ok(d.hours.at(-1).lead<=210);
      const c=d.comfort;
      return [d.hours[0].lead,c.daytime,c.general,c.comfortable,c.longest];
    });
    const plans=[5,7].map(count=>{
      const p=P.evaluate(sites,model,{origin:s.id,scope:'free',radius:100,direction:'either',days:count});
      assert.ok(['stay','watch','move'].includes(p.kind));
      return [p.dates,p.alternatives.map(a=>a.id),p.kind,p.target];
    });
    return {id:s.id,days,plans};
  });
}

function replay({sites,runs}){
  const schedule=Array.from({length:216},(_,i)=>W.modelStep(i));
  return {schedule,results:runs.map(fc=>fc&&['original','gust','vector'].map(m=>evaluate(sites,fc,m)))};
}
if(require.main===module)process.stdout.write(JSON.stringify(replay(JSON.parse(fs.readFileSync(0,'utf8')))));
module.exports={linear};
