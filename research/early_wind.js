// Private replay via stdin/stdout. Use early_wind.py for aggregate output.
'use strict';
const assert=require('node:assert/strict');
const W=require('./wind.js'),P=require('./planner.js');
const {sites,runs}=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
const hours=(day,hour,s)=>Date.UTC(2026,11,day,hour+(s.state==='BC'?8:7));
const models=new Map(),rows=[];
function active(now){
  if(!models.has(now)){
    const file=runs.findLast(r=>r&&Date.parse(r.fetched)<=now);
    models.set(now,W.build(file,sites,now));
  }
  return models.get(now);
}
const iso=t=>new Date(t).toISOString().replace('.000Z','Z');
const sample=h=>h?{time:iso(h.utc),speed:h.speed,gust:h.gust,score:h.score}:null;
for(const scope of ['free','all'])for(let day=18;day<=28;day++)for(const origin of sites.filter(P.eligible)){
  const at=hours(day,20,origin),opening=active(at);
  const row={scope,day,origin:origin.id,at:iso(at)};
  rows.push(row);
  if(opening.warning){row.kind='no_plan_wind';continue}
  const plan=P.issue(sites,opening,{origin:origin.id,scope,days:6,wait:true},at);
  assert.ok(P.valid(plan));
  Object.assign(row,{kind:plan.kind,saved:iso(plan.init)});
  if(plan.kind!=='move')continue;
  const target=sites.find(s=>s.id===plan.target);
  const now=hours(day+1,12,target),model=active(now);
  Object.assign(row,{target:target.id,now:iso(now)});
  if(model.warning){row.missing=true;continue}
  const review=P.assess({plan,checked:plan.init},sites,model,now);
  const before=JSON.stringify(review.entry);
  const {early,checkDrive}=P.savedTrip(review,model,now,target);
  assert.ok(early&&!early.unavailable&&!checkDrive);
  assert.ok(JSON.stringify(review.entry)===before);
  const dayView=W.campWindow(model,target.id);
  assert.ok(dayView);
  const grid=model.bySite[target.id];
  const {hours:slots}=grid.days[0];
  const daytime=dayView.rows.find(r=>r.offset===0);
  const first=daytime.dip?.start;
  Object.assign(row,{init:iso(model.init),until:iso(early.until.utc),count:early.count,cell:grid.cell,
    peak:sample(early.peak),low:sample(early.low),daytime:sample(slots.find(h=>h.hour===first)),
    dayMax:Math.max(...daytime.hours.map(h=>h.gust))});
}
process.stdout.write(JSON.stringify(rows));
