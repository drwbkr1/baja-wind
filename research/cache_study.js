// Independent hour scoring for historical forecasts. No mocked receipt time or issued decision.
'use strict';
const W=require('./wind.js');
const assert=require('node:assert/strict');
const HOUR=3600000;

function daily(grid,state,start,init){
  const days=[];
  for(let i=0;i<5;i++){
    const hours=[];
    for(let j=0;j<24;j++){
      const utc=start+(24*i+j)*HOUR,k=(utc-init)/HOUR;
      const h={...W.local(utc,state),utc,speed:grid.speed[k]/1.609344,gust:grid.gust[k]/1.609344};
      assert.equal(h.hour,j);
      h.score=W.scoreHour(h);
      assert(Number.isFinite(h.score));
      hours.push(h);
    }
    const c=W.comfort(hours,false,W.defaults);
    assert(Number.isFinite(c.general));
    days.push([c.daytime,c.comfortable]);
  }
  return days;
}

function verify({runs,cases}){
  let comparisons=0;
  for(const row of cases){
    const {index,id,state,first}=row;
    const starts=[index-1,index].map(i=>Date.parse(runs[i].init));
    assert.equal(starts[1]-starts[0],12*HOUR);
    const start=Date.parse(first);
    assert.equal(Math.floor(start/(24*HOUR)),Math.floor(starts[1]/(24*HOUR))+2);
    const grids=[runs[index-1].grids[id],runs[index].grids[id]];
    assert.equal(grids[0].lat,grids[1].lat);
    assert.equal(grids[0].lon,grids[1].lon);
    for(let j=0;j<2;j++){
      const values=daily(grids[j],state,start,starts[j]);
      for(const [d,[mean,hours]] of values.entries()){
        assert(Math.abs(row.days[j][d][0]-mean)<1e-9);
        assert.equal(row.days[j][d][1],hours);
        comparisons++;
      }
    }
  }
  return comparisons;
}
if(require.main===module)console.log(verify(JSON.parse(require('node:fs').readFileSync(0,'utf8'))));
module.exports={verify};
