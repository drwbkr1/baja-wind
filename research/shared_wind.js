// Run with shared_wind.py. Only private, in-memory clients receive forecast packets.
'use strict';
const assert=require('node:assert/strict');
const B=require('./browser_weather.js'),W=require('./wind.js'),P=require('./planner.js');

const candidates=p=>[p.home,...p.alternatives].map(c=>[c.id,c.cell]).sort();
function preview(sites,origin,stale,latest,peer,paused,now){
  const options={origin,days:5,scope:'free',radius:100,direction:'either',sameCoast:false};
  const issue=model=>P.issue(sites,model,options,now);
  const a=issue(stale),b=issue(latest);
  assert(P.valid(a)&&P.valid(b));
  assert.deepEqual(issue(peer),b);
  assert.deepEqual(candidates(a),candidates(b));
  assert.deepEqual(a.dates,b.dates);
  const entry={plan:a,checked:a.init},original=JSON.stringify(a);
  assert.equal(issue(paused).kind,'unavailable');
  const pending=P.assess(entry,sites,paused,now);
  assert.equal(pending.state,'paused');
  assert.deepEqual(pending.entry,{plan:JSON.parse(original),checked:a.init});
  const review=P.assess(entry,sites,latest,now);
  assert(['held','worse'].includes(review.state)&&review.entry.checked===b.init);
  assert.equal(JSON.stringify(review.entry.plan),original);
  const newTarget=[b.home,...b.alternatives].find(c=>c.id===a.target);
  return {origin,dates:a.dates,choices:a.alternatives.map(c=>c.id).sort(),
    old:a.kind,next:b.kind,first:a.target,second:b.target,
    before:P.destination(a).daily.map(d=>d.hours),after:newTarget.daily.map(d=>d.hours),
    warning:review.entry.flag?.type||''};
}

async function pair(sites,points,version,{before,after,batches,index}){
  const memory=new Map(),storage=()=>({getItem:k=>memory.get(k)??null,setItem:(k,v)=>memory.set(k,v)});
  const open=()=>B.open(sites,points,before,null,storage,version);
  const one=open(),two=open(),sent=[];
  const receiptTime=Date.parse(after.fetched);
  // A second file only signals availability. The old tab has no new series yet.
  assert.equal(one.newerFile(receiptTime),undefined);
  const updated=B.open(sites,points,after,before,storage,version);
  assert.equal(updated.newerFile(receiptTime),undefined);
  const newerFile=two.newerFile(receiptTime);
  assert.equal(newerFile,Date.parse(after.init));
  const paused=W.build({...before,newerFile},sites,receiptTime);
  assert.equal(paused.status,'superseded');
  // Reset storage before replaying the original download and retry timeline.
  memory.clear();
  let missing=true,clock=Date.parse(batches[0].fetched);
  Date.now=()=>clock;
  const update=()=>one.update(new AbortController().signal,()=>{},async url=>{
    const i=batches.findIndex(b=>b.url===url);
    sent.push(i);
    clock=Date.parse(batches[i].fetched);
    const cells=JSON.parse(batches[i].body);
    if(missing)cells[0].hourly.wind_speed_10m.fill(null,73);
    return {ok:true,json:async()=>cells};
  });
  await update();
  assert(two.sync());
  assert.match(two.state.note,/missing wind/);
  assert.equal(W.freshness(two.state.forecast,clock).status,'failed');
  assert(B.same(two.state.forecast,before));
  missing=false;
  await update();
  assert.deepEqual(sent,[0,0,1]);
  assert.equal(clock,Date.parse(after.fetched));
  assert(two.sync());
  assert(!two.sync());
  const receipt=JSON.parse(memory.get(B.key)).current;
  assert.deepEqual(receipt.batches.map(b=>b.fetched),batches.map(b=>Date.parse(b.fetched)));
  for(const client of [one,two]){
    const f=client.state.forecast;
    assert.equal(f.init,after.init);
    assert.equal(f.fetched,after.fetched);
    assert(B.same(f,after));
  }
  const models=[before,one.state.forecast,two.state.forecast].map(f=>W.build(f,sites,clock));
  assert.deepEqual(models.map(m=>m.status),['due','current','current']);
  return sites.filter(P.eligible).map(s=>({index,...preview(sites,s.id,...models,paused,clock)}));
}

async function main({sites,points,version,pairs}){
  const old=Date.now,rows=[];
  try{
    for(const p of pairs)rows.push(...await pair(sites,points,version,p));
  }finally{Date.now=old}
  process.stdout.write(JSON.stringify(rows));
}
main(JSON.parse(require('node:fs').readFileSync(0,'utf8'))).catch(e=>{
  // Do not expose records from failed comparisons.
  console.error('Replay failed',e.name,e.stack.split('\n').filter(s=>s.includes('at ')&&s.includes('shared_wind.js:')));
  process.exitCode=1;
});
