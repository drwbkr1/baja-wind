// Simulated saves only. No browser storage or user reports.
'use strict';
const {readFileSync}=require('node:fs');
const Planner=require('./planner.js'),Log=require('./wind_log.js');
const {runs,sites}=JSON.parse(readFileSync(0,'utf8'));
const rows=[];
for(const state of ['BC','BCS']){
  const camps=sites.filter(s=>s.state===state&&Planner.eligible(s));
  for(const minute of [0,30,59])for(let date=18;date<=28;date++)for(let h=9;h<17;h++){
    const now=Date.UTC(2026,11,date,h+(state==='BC'?8:7),minute);
    const i=runs.findLastIndex(f=>f&&Date.parse(f.fetched)<=now);
    for(const s of camps){
      const r=Log.capture(rows.length.toString(16).padStart(32,'0'),s,'tolerable','unknown',
        now,{},runs[i],runs[i-1]);
      rows.push(r);
    }
  }
}
process.stdout.write(JSON.stringify({version:1,rows}));
