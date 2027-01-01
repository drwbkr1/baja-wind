// Offline synthetic meter captures. The calling Python verifier checks both clocks and forecast series.
'use strict';
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const Planner=require('./planner.js'),Log=require('./wind_log.js');
const {runs,sites}=JSON.parse(readFileSync(0,'utf8'));
const minute=60000;
let clock;
Date.now=()=>clock;

function capture(id,site,observed){
  const i=runs.findLastIndex(f=>f&&Date.parse(f.fetched)<=clock);
  const meter=observed===undefined?undefined:{version:1,observed:new Date(observed).toISOString(),
    seconds:600,speed:4,unit:'m/s',peak:null,heightM:2,fromDeg:null,instrument:'Synthetic'};
  return Log.capture(id,site,meter?'comfortable':'tolerable','sheltered',Date.now(),{},runs[i],runs[i-1],
    undefined,meter,meter?'planned':undefined,meter?'open':undefined);
}
function trial(n,site,end,delay){
  const id=k=>k.toString(16).padStart(32,'0');
  const disk=new Map();
  let blocked=true;
  const store={get length(){return disk.size},key:()=>[...disk.keys()][0],getItem:k=>disk.get(k)??null,
    setItem(k,v){if(blocked)throw Error('Full');disk.set(k,v)}};
  const log=Log.book(()=>store);
  clock=end+2*minute;
  const first=capture(id(n),site,end);
  const original=JSON.stringify(first);
  assert(!log.add(first)&&disk.size===0);
  const [copy]=log.unsaved();
  assert(JSON.stringify(copy)===original);
  clock+=delay*minute;
  const later=capture(id(n+1),site);
  blocked=false;
  assert(log.retry()===1&&log.retry()===0&&log.read().temporary===0);
  assert(disk.size===1&&disk.get(Log.prefix+first.id)===original);
  const [saved]=Log.book(()=>store).read().rows;
  assert(JSON.stringify(saved)===original);
  return {saved,copy,later};
}
const trials=[];
for(const site of sites.filter(Planner.eligible)){
  for(let day=18;day<=28;day++)for(let h=9;h<17;h++)for(const mark of [40,45]){
    const end=Date.UTC(2026,11,day,h+(site.state==='BC'?8:7),mark);
    for(const delay of [90,15])trials.push(trial(2*trials.length,site,end,delay));
  }
}
process.stdout.write(JSON.stringify(trials));
