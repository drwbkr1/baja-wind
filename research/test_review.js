// Compare issued plans against synthetic, independently timed forecast cycles.
const test=require('node:test');
const assert=require('node:assert/strict');
const P=require('./planner.js');
const W=require('./wind.js');
const S=require('./setup_range.js');
const HOUR=3600000,base=Date.parse('2026-12-31T12:00Z'),issued=base+10*HOUR;
const camps=['a','b','c'].map((id,i)=>({id,name:id,state:'BC',lat:30-i/5,lon:-115,
  shore:'beach',coast:'Pacific',precision:'site',review:'check_local',kind:'dispersed',fee_status:'free_reported'}));
function weather(cycle,wind={},sites=camps){
  const init=base+cycle*12*HOUR;
  const data=Object.fromEntries(sites.map(s=>{
    const input=wind[s.id]??(s.id==='a'?14:s.id==='b'?6:12);
    const speed=Array.from({length:216},(_,i)=>{
      const t=init+i*HOUR;
      return (typeof input==='function'?input(t):input)*1.609344;
    });
    return [s.id,{lat:s.lat,lon:s.lon,speed,gust:speed.map(x=>Math.max(x,15*1.609344)),direction:speed.map(()=>20)}];
  }));
  return {hours:216,data,init:new Date(init).toISOString(),fetched:new Date(init+6*HOUR).toISOString()};
}
function build(cycle,now,wind={},prefs=W.defaults,sites=camps){
  return W.build(weather(cycle,wind,sites),sites,now,prefs);
}
function start(wind={},opts={}){
  const plan=P.issue(camps,build(0,issued,wind),{origin:'a',...opts},issued);
  assert.ok(P.valid(plan));
  return JSON.parse(JSON.stringify({plan,checked:plan.init}));
}
const run=(entry,cycle,wind={},prefs,now=issued+cycle*12*HOUR)=>
  P.assess(entry,camps,build(cycle,now,wind,prefs),now);

test('an inspected hour uses saved thresholds, original slots and unrounded active scores',()=>{
  const e=start({}, {days:4,wait:true});
  const t=issued+12*HOUR;
  const now=build(1,t,{a:9.01,b:9},{wind:12,gust:30,daytime:90});
  const r=P.checkMove(e,camps,now,t);
  assert.equal(r.state,'full');
  const before=JSON.stringify([e,r]);
  const view=P.gainDetail(e.plan,r,12,0,12);
  assert.equal(view.date,e.plan.dates[1]);
  assert(view.updated);
  assert.deepEqual(view.sides.map(s=>[s.status,s.good,s.prior]),
    [['available',false,false],['available',true,true]]);
  assert.equal(W.hourLabel(view.sides[0].score),'&lt;80');
  assert.equal(view.sides[1].score,80);
  assert.equal(P.gainDetail(e.plan,r,13,0,12).sides[1].status,'setup');
  assert.equal(P.gainDetail(e.plan,r,13,1,12).sides[1].status,'available');
  assert.equal(JSON.stringify([e,r]),before);
  for(const [setup,day,hour] of [[12,-1,9],[17,3,16],[11,2,17],[12,1,9.5],[18,0,11]])
    assert.equal(P.gainDetail(e.plan,r,setup,day,hour),null);
  for(const mutation of [v=>v.review=true,v=>delete v.daySlots[0][0].wind[12],
                         v=>v.daySlots[0][0].wind[12].gust=NaN,v=>v.daySlots[1][0].wind[12].speed=22]){
    const copy=structuredClone(r);
    mutation(copy);
    assert.equal(P.gainDetail(e.plan,copy,12,0,12),null);
  }
});
test('inspection removes an elapsed hour before considering setup and distinguishes both from neither',()=>{
  const e=start(),t=base+29.5*HOUR;
  const model=build(1,t,{a:6,b:6});
  const r=P.checkMove(e,camps,model,t);
  assert.equal(r.state,'remaining');
  assert.equal(P.gainDetail(e.plan,r,9,0,9),null);
  const old=P.gainDetail(e.plan,r,12,0,9);
  assert.deepEqual(old.sides,[{status:'elapsed'},{status:'elapsed'}]);
  const both=P.gainDetail(e.plan,r,12,0,12);
  assert.deepEqual(both.sides.map(s=>[s.good,s.prior]),[[true,false],[true,true]]);
  const windy=P.checkMove(e,camps,build(1,t,{a:10,b:10}),t);
  assert.deepEqual(P.gainDetail(e.plan,windy,12,0,12).sides.map(s=>s.good),[false,false]);
});

test('record only gaps between completed checks, retaining the decision and warning rules',()=>{
  const entry=start({}, {days:6}),first=run(entry,1).entry;
  assert.equal(P.checkGap(entry),null);
  assert.equal(P.checkGap(first),null);
  const paused=P.assess(first,camps,null,issued+24*HOUR);
  assert.equal(paused.state,'paused');
  assert.deepEqual(paused.entry,first);
  const later=run(first,4);
  assert.equal(later.state,'held');
  assert.deepEqual(later.entry.plan,entry.plan);
  assert.deepEqual(P.checkGap(later.entry),{count:2,first:base+24*HOUR,last:base+36*HOUR});
  const resumed=run(later.entry,5);
  assert.deepEqual(P.checkGap(resumed.entry),P.checkGap(later.entry));
  const warning=run(resumed.entry,7,{b:24});
  assert.equal(warning.state,'worse');
  assert.deepEqual(P.checkGap(warning.entry),{count:1,first:base+72*HOUR,last:base+72*HOUR});
  assert.deepEqual(warning.entry.plan,entry.plan);
  assert.deepEqual(run(warning.entry,9).entry,warning.entry);
});
test('invalid gap metadata is ignored without losing the saved plan',()=>{
  const entry=run(start(),3).entry;
  for(const lastGap of [undefined,{},null,{from:base-12*HOUR,to:base+24*HOUR},
      {from:base,to:base+48*HOUR},{from:base,to:base+12*HOUR},{from:base,to:base+25*HOUR}]){
    const bad={...entry,lastGap};
    assert(P.validEntry(bad));
    assert.equal(P.checkGap(bad),null);
  }
});

test('an eligible refresh keeps the decision active until cutoff, then pauses without replacing it',()=>{
  const entry=start(),copy=structuredClone(entry);
  for(const [hours,status,held] of [[18,'due',true],[23,'due',true],[24,'old',false],[36,'old',false]]){
    const now=base+hours*HOUR,model=build(0,now);
    assert.equal(model.status,status);
    assert.equal(W.shortlist(camps,model,1,'daytime').picks.length>0,held);
    assert.equal(P.evaluate(camps,model,{origin:'a'}).kind!=='unavailable',held);
    const review=P.assess(entry,camps,model,now);
    assert.equal(review.state,held?'held':'paused');
    assert.deepEqual(review.entry,copy);
  }
  const refreshed=run(entry,2,{c:1});
  assert.equal(refreshed.state,'held');
  assert.deepEqual(refreshed.entry.plan,copy.plan);
  assert.equal(run(entry,2,{b:24}).state,'worse');
  assert.deepEqual(entry,copy);
});

test('a new leader never replaces the decision, even when preferences and dates change',()=>{
  const entry=start(),copy=structuredClone(entry);
  assert.equal(entry.plan.target,'b');
  const one=run(entry,1,{a:1,b:7,c:2},{wind:2,gust:10,daytime:90});
  assert.equal(one.state,'held');
  assert.deepEqual(one.entry.plan,copy.plan);
  assert.deepEqual(entry,copy);
  assert.equal(run(one.entry,1,{b:7,c:21}).state,'held');
  assert.equal(run(one.entry,0).state,'paused');
  assert.equal(run(one.entry,2,{c:1}).state,'held');
  assert.equal(P.assess(one.entry,camps,null,entry.plan.reviewAt).state,'due');
});
test('a different qualified drive requires explicit selection and keeps its own review history',()=>{
  const wind={b:6,c:8},top=start(wind);
  const drive={origin:'a',destination:'c',date:top.plan.dates[0]};
  const chosen=start(wind,{drive});
  assert.equal(top.plan.target,'b');
  assert.equal(chosen.plan.target,'c');
  assert.deepEqual(chosen.plan.alternatives,[top.plan.alternatives[1],top.plan.alternatives[0]]);
  assert.ok(chosen.plan.baseline.every(d=>d.site==='c'));
  assert.ok(P.readableTest(chosen.plan,chosen.plan.windTest));
  assert.equal(run(chosen,0,{b:24,c:8}).state,'held');
  assert.equal(run(chosen,0,{c:24}).state,'paused');
  const next=run(chosen,1,{b:5,c:9});
  assert.equal(next.state,'held');
  assert.equal(next.entry.plan.target,'c');
  assert.equal(run(next.entry,2,{b:5,c:24}).state,'worse');
  assert.equal(run(next.entry,2,{b:24,c:9}).state,'held');
  for(const change of [
    p=>p.options.drive.date=p.dates[1],
    p=>p.options.drive.destination='b',
    p=>p.options.drive.origin='b',
    p=>p.alternatives[0].cell=p.home.cell,
    p=>p.alternatives[0].daytime=p.home.daytime,
    p=>p.alternatives[0].misses.push('hours')
  ]){
    const broken=structuredClone(chosen);
    change(broken.plan);
    assert.equal(P.validEntry(broken),false);
  }
});

test('manual selection cannot bypass wind, date, distance, grid or access requirements',()=>{
  const wind={b:6,c:8},model=build(0,issued,wind);
  const drive={origin:'a',destination:'c',date:start(wind).plan.dates[0]};
  const issue=(change={},m=model,sites=camps)=>P.issue(sites,m,{origin:'a',drive,...change},issued);
  const before=structuredClone(model);
  for(const change of [
    {radius:30},{wait:true},{drive:null},{drive:'c'},
    {drive:{...drive,origin:'b'}},{drive:{...drive,destination:'a'}},{drive:{...drive,destination:'missing'}},
    {arrival:{...drive,destination:'b',hour:10}},{road:{...drive,destination:'b',km:55,blocked:false}}
  ])assert.equal(issue(change).kind,'unavailable');
  for(const patch of [{fee_status:'paid'},{review:'hold'},{review:'confirm_host'},{kind:'overnight'}]){
    const edited=camps.map(s=>s.id==='c'?{...s,...patch}:s);
    assert.equal(issue({},model,edited).kind,'unavailable');
  }
  for(const change of [
    m=>m.stale=true,m=>m.warning=true,m=>delete m.bySite.c,
    m=>m.bySite.c.cell=m.bySite.a.cell,m=>m.bySite.c.days[2].hours.pop()
  ]){
    const m=structuredClone(model);
    change(m);
    assert.equal(issue({},m).kind,'unavailable');
  }
  assert.equal(issue({},build(0,issued,{c:13})).kind,'unavailable');
  assert.equal(issue().target,'c');
  assert.deepEqual(model,before);
});

test('manual trips keep the same departure, road and setup vetoes even with a passing competitor',()=>{
  const wind={c:8};
  const dates=start(wind).plan.dates;
  const drive={origin:'a',destination:'c',date:dates[1]};
  const road={...drive,km:65,blocked:false};
  const opts={wait:true,drive,road,arrival:{...drive,hour:12}};
  const chosen=start(wind,opts);
  assert.deepEqual(chosen.plan.baseline.map(d=>d.site),['a','c','c']);
  assert.equal(P.timing(chosen.plan).wait.status,'passes');
  for(const [blocked,km,reason] of [[true,65,'blocked'],[false,400,'road']]){
    const {plan}=start(wind,{...opts,road:{...road,blocked,km}});
    assert.equal(plan.target,'a');
    assert.equal(plan.kind,'stay');
    assert.deepEqual(plan.alternatives.map(a=>a.misses),[[reason],[]]);
  }
  const brief={c:t=>W.local(t,'BC').hour===9?7:10};
  const late=start(brief,opts);
  assert.equal(late.plan.kind,'stay');
  assert.deepEqual(late.plan.alternatives.map(a=>a.misses),[['travel'],[]]);
  const now=issued+12*HOUR;
  const trip=P.checkMove(chosen,camps,build(1,now,{b:5,c:13}),now);
  assert.equal(trip.state,'full');
  assert.equal(trip.outcome,'short');
  assert.equal(chosen.plan.target,'c');
});

test('pause on conflicting same-issue target scores while keeping the original decision',()=>{
  const entry=start();
  const conflict=run(entry,0,{b:21});
  assert.equal(conflict.state,'paused');
  assert.match(conflict.message,/Conflicting/);
  assert.deepEqual(conflict.entry,entry);
  const next=run(entry,1,{b:8});
  assert.ok(P.validEntry(next.entry));
  assert.equal(run(next.entry,1,{b:8},{wind:2,gust:10,daytime:90}).state,'held');
  assert.equal(run(next.entry,1,{b:21}).state,'paused');
  assert.equal(run(next.entry,2,{b:21}).state,'worse');
  const missing=build(1,issued+12*HOUR);
  missing.bySite.b.days[1].hours[12].gust=null;
  assert.equal(P.assess(next.entry,camps,missing,issued+12*HOUR).state,'paused');
});
test('an arrival-bound move monitors the destination from setup onward',()=>{
  const entry=start({},{arrival:{origin:'a',destination:'b',date:'Jan 1, 2027',hour:12}});
  const noon=Date.parse('2027-01-01T20:00Z');
  const early=run(entry,1,{b:t=>t<noon?30:6});
  assert.equal(early.state,'held');
  assert.equal(early.entry.checkedHours[0][0],noon);
  assert.equal(run(entry,1,{b:t=>t<noon+2*HOUR?30:6}).state,'worse');
});
test('gradual drift compares to original hours, flags once and never silently reissues',()=>{
  const entry=start();
  const one=run(entry,1,{b:11});
  assert.equal(one.state,'held');
  const two=run(one.entry,2,{b:14},{wind:12,gust:30,daytime:50});
  assert.equal(two.state,'worse');
  assert.equal(two.entry.flag.type,'daytime');
  assert.equal(two.entry.flag.date,'Jan 1, 2027');
  assert.equal(two.entry.plan.target,'b');
  assert.deepEqual(run(two.entry,3,{b:4}).entry,two.entry);
});
test('stay decisions monitor the current camp, ignoring a single bad sample and past hours',()=>{
  const entry=start({a:5});
  assert.equal(entry.plan.kind,'stay');
  const current=Date.parse('2027-01-01T22:00Z');
  const except=times=>({a:t=>times.includes(t)?21:5});
  const check=times=>run(entry,2,except(times),undefined,current+30*60000);
  assert.equal(check([current]).state,'held');
  assert.equal(check([current,current+3*HOUR]).state,'held'); // Second low is outside daytime.
  assert.equal(check([current,current+2*HOUR]).entry.flag.type,'daytime'); // Two of three remaining hours.
  assert.equal(check([current-2*HOUR,current-HOUR]).state,'held');
  const severe=check([current,current+HOUR]);
  assert.equal(severe.state,'worse');
  assert.equal(severe.entry.flag.type,'consecutive');
});
test('both saved actions pause for stale, missing, failed and changed location data',()=>{
  for(const entry of [start(),start({a:5})]){
    const now=issued+12*HOUR,model=build(1,now);
    const inspect=(fc,sites=camps)=>P.assess(entry,sites,fc,now);
    for(const fc of [null,{...model,warning:true},{...model,stale:true}]){
      assert.equal(inspect(fc).state,'paused');
    }
    const id=entry.plan.target;
    assert.equal(inspect(model,camps.filter(s=>s.id!==id)).state,'access');
    const missing=structuredClone(model);
    missing.bySite[id].days[0].hours.pop();
    assert.equal(inspect(missing).state,'paused');
    model.bySite[id].cell='changed';
    assert.equal(inspect(model).state,'paused');
    for(const prefs of [null,{}, {wind:50,gust:99,daytime:80}]){
      assert.equal(P.assess({...entry,plan:{...entry.plan,prefs}},camps,model,now).state,'paused');
    }
  }
});
test('beach-only plans require a matching beach tag after every refresh',()=>{
  const entry=start({},{scope:'beach'});
  const updated=camps.map(s=>s.id==='b'?{...s,shore:'other'}:s);
  assert.equal(P.assess(entry,updated,build(0,issued),issued).state,'access');
});
test('a camp without a comparable alternative can be watched without recommending a stay',()=>{
  const entry=start({a:6},{radius:10});
  assert.equal(entry.plan.kind,'watch');
  assert.equal(entry.plan.target,'a');
  assert.equal(entry.plan.alternatives.length,0);
  assert.equal(run(entry,1,{a:15}).state,'worse');
});
test('unreadable saved comparisons and broken timestamps pause the check',()=>{
  for(const corrupt of [
    e=>e.checked--,e=>e.checked=1e28,e=>e.plan.home.daily[0].date=null,
    e=>e.plan.alternatives[0].misses=null,e=>e.plan.baseline[0].hours[3].utc++,
    e=>e.flag={type:'daytime',date:false,before:80,after:10,init:e.checked}
  ]){
    const entry=start();
    corrupt(entry);
    assert.equal(P.validEntry(entry),false);
    assert.equal(run(entry,1).state,'paused');
  }
});
test('use the extra Jan 8 date for a seven-day BC destination from BCS during midnight rollover',()=>{
  const sites=camps.map(s=>s.id==='a'?{...s,state:'BCS'}:s);
  const now=Date.parse('2027-01-01T07:30Z');
  const fc=build(0,now,{},undefined,sites);
  assert.equal(fc.bySite.b.days.length,8);
  const plan=P.issue(sites,fc,{origin:'a',days:7},now);
  assert.equal(plan.target,'b');
  assert.equal(plan.baseline.at(-1).date,'Jan 8, 2027');
  assert.equal(new Date(plan.reviewAt).toISOString(),'2027-01-09T01:00:00.000Z');
});

test('a later stay monitors every earlier date at home and only then switches camps',()=>{
  const arrival={origin:'a',destination:'b',date:'Jan 5, 2027',hour:12};
  const entry=start({a:11,b:5},{days:7,wait:4,arrival});
  const p=entry.plan,now=issued+12*HOUR;
  assert.equal(p.kind,'move');
  const fresh=build(1,now,{a:11,b:5});
  const trip=P.savedTrip(P.assess(entry,camps,fresh,now),fresh,now);
  assert.deepEqual(trip.stops.map(s=>[s.camp.id,s.first,s.last]),
    [['a',p.dates[0],p.dates[3]],['b',p.dates[4],p.dates[6]]]);
  assert.equal(P.checkMove(entry,camps,fresh,now).required,3);
  assert.equal(P.checkMove(entry,camps,fresh,now,{...arrival,date:p.dates[1]}).state,'unavailable');
  assert.equal(P.checkMove(entry,camps,fresh,now,arrival).outcome,'enough');
  for(let i=0;i<7;i++){
    const day=p.baseline[i],here=i<4,site=here?'a':'b';
    const at=day.hours.find(h=>h.hour===12).utc;
    const wind=k=>t=>t>=at&&t<at+2*HOUR?27:k;
    const obs=here?{a:wind(11),b:5}:{a:11,b:wind(5)};
    const updated=build(1,now,obs);
    const result=P.assess(entry,camps,updated,now);
    assert.equal(result.state,'worse');
    assert.equal(result.entry.flag.date,p.dates[i]);
    assert.equal(P.windReview(result.entry,camps,updated,now).camp.id,site);
    assert.deepEqual(result.entry.plan,p);
    assert.equal(run(entry,1,here?{a:11,b:wind(5)}:{a:wind(11),b:5}).state,'held');
  }
  const at=p.baseline[4].hours.find(h=>h.hour===12).utc;
  assert.equal(run(entry,1,{a:11,b:t=>t<at?27:5}).state,'held');
  assert.equal(P.driveClosed(p,at-1),false);
  assert.equal(P.driveClosed(p,at+1),true);
  assert.equal(P.assess(entry,camps,fresh,p.reviewAt).state,'due');
});

test('a delayed move watches home first, then the new camp, without changing either',()=>{
  const entry=start({a:11,b:5},{wait:true});
  assert.equal(entry.plan.kind,'move');
  const split=Date.parse('2027-01-02T08:00Z');
  const other=run(entry,1,{a:t=>t<split?11:25,b:t=>t<split+9*HOUR?25:5});
  assert.equal(other.state,'held');
  assert.ok(P.validEntry(other.entry));
  const first=run(entry,1,{a:25,b:5});
  assert.equal(first.state,'worse');
  assert.equal(first.entry.flag.date,entry.plan.dates[0]);
  const second=run(entry,1,{a:11,b:25});
  assert.equal(second.state,'worse');
  assert.equal(second.entry.flag.date,entry.plan.dates[1]);
  assert.equal(second.entry.plan.target,'b');
  assert.equal(P.assess(entry,camps.map(s=>s.id==='a'?{...s,review:'hold'}:s),build(1,issued+12*HOUR),
    issued+12*HOUR).changedId,'a');
  const missing=build(1,issued+12*HOUR);
  delete missing.bySite.a;
  assert.equal(P.assess(entry,camps,missing,issued+12*HOUR).state,'paused');
  const after=split+10*HOUR;
  const current=build(4,after,{a:25,b:5});
  delete current.bySite.a;
  assert.equal(P.assess(entry,camps,current,after).state,'held');
});

test('delayed moves across winter zone boundaries keep local dates and unique monitored hours',()=>{
  for(const north of [true,false]){
    const sites=camps.map(s=>s.id===(north?'a':'b')?{...s,state:'BCS'}:s);
    const model=build(0,issued,{a:12,b:5},undefined,sites);
    const plan=P.issue(sites,model,{origin:'a',days:7,wait:true},issued);
    const entry={plan,checked:plan.init};
    assert.ok(P.validEntry(entry));
    assert.equal(P.assess(entry,sites,model,issued).state,'held');
    const now=issued+12*HOUR;
    const next=P.assess(entry,sites,build(1,now,{a:12,b:5},undefined,sites),now);
    assert.equal(next.state,'held');
    assert.ok(P.validEntry(next.entry));
    const start=Date.parse('2027-01-01T0'+(north?'7':'8')+':00Z');
    const homeLeft=24-(now-start)/HOUR;
    assert.equal(next.entry.checkedHours[homeLeft][0],Date.parse('2027-01-02T'+(north?'17':'16')+':00Z'));
    assert.equal(next.entry.checkedHours[0][0],now);
    assert.equal(plan.baseline[0].hours[0].utc,start);
  }
});


// The 00 and 12 UTC runs are both available on the day before travel.
function early(options={},sites=camps,wind={}){
  const now=base-2*HOUR;
  const plan=P.issue(sites,build(-1,now,wind,undefined,sites),{origin:'a',...options},now);
  assert.equal(plan.kind,'move');
  return JSON.parse(JSON.stringify({plan,checked:plan.init}));
}
const byNoon={origin:'a',destination:'b',date:'Jan 1, 2027',hour:12};

test('a delayed move keeps every missed rule and pairs only the selected daily gains',()=>{
  const entry=early({days:6,wait:true}),before=structuredClone(entry);
  const dates=entry.plan.dates.slice(1);
  const m=build(0,issued,{a:t=>W.local(t,'BC').date===dates[2]?5:10,b:8});
  const r=P.checkMove(entry,camps,m,issued);
  assert.equal(r.state,'full');
  assert(!r.review);
  assert.deepEqual(r.misses,['already-comfortable','daytime','general','worse-day']);
  assert.equal(r.shortfall.needed,3);
  assert.equal(r.shortfall.wins,4);
  assert.deepEqual(r.shortfall.days,dates.map((date,i)=>({date,saved:40,gain:i===2?-15:10})));
  const justBelow=build(0,issued,{a:10,b:8.001});
  const near=P.checkMove(entry,camps,justBelow,issued);
  assert.equal(near.shortfall.wins,0);
  assert(near.misses.includes('consistency'));
  assert.deepEqual(entry,before);
});

test('new daily gains never replace a warning or a partial or unchanged forecast',()=>{
  const entry=early(),current=build(0,issued),flagged=build(0,issued,{b:25});
  const alert=P.assess(entry,camps,flagged,issued).entry;
  assert(alert.flag);
  const later=issued+12*HOUR;
  const checks=[P.checkMove(entry,camps,current,issued),
    P.checkMove(entry,camps,flagged,issued),
    P.checkMove(entry,camps,build(-1,issued),issued,{...byNoon,km:1000}),
    P.checkMove(entry,camps,build(1,later,{a:6}),later)];
  assert.deepEqual(checks.map(r=>r.state),['full','full','full','remaining']);
  assert(checks[1].review&&checks[2].trial.same&&checks[3].outcome==='short');
  for(const r of checks)assert.equal(r.shortfall,undefined);
});

test('a trial can fail road and comfort together even with the original direct gain',()=>{
  const entry=early(),m=build(0,issued,{a:9,b:5});
  const r=P.checkMove(entry,camps,m,issued,{...byNoon,km:101});
  assert.deepEqual(r.misses,['already-comfortable','road','hours']);
  assert.equal(r.shortfall.requiredGain,15+.05*101);
  assert.equal(r.shortfall.gain,20);
  assert.equal(r.shortfall.generalGain,20);
});

test('the morning check uses the earlier 9 AM at either end and preserves the saved decision',()=>{
  for(const states of [['BC','BCS'],['BCS','BC'],['BC','BC'],['BCS','BCS']]){
    const pair=camps.slice(0,2).map((s,i)=>({...s,state:states[i]}));
    const entry=early({},pair),saved=JSON.stringify(entry);
    const hour=states.includes('BCS')?16:17;
    const first=Date.UTC(2027,0,1,hour);
    for(const now of [first-9*HOUR,first-1,first,first+1,first+HOUR]){
      const m=build(1,now,{},undefined,pair);
      const result=P.checkMove(entry,pair,m,now);
      const started=states.includes('BCS')||now>=Date.UTC(2027,0,1,8);
      if(!started){assert.equal(result.state,'full');continue}
      assert.equal(result.state,'remaining');
      assert.equal(!!result.morning,now<=first);
      if(result.morning){
        const z=result.morning;
        assert.deepEqual([z.here,z.there,z.gain,z.wins,z.needed,z.misses],[55,95,40,3,2,[]]);
        assert.equal(result.scores,null);
        assert.equal(z.limit,500);
      }
    }
    assert.equal(JSON.stringify(entry),saved);
  }
});

test('the replay keeps the first 9 AM unchanged, with saved settings even on a later first visit',()=>{
  for(const states of [['BC','BCS'],['BCS','BC'],['BC','BC'],['BCS','BCS']]){
    const pair=camps.slice(0,2).map((s,i)=>({...s,state:states[i]}));
    const road={...byNoon,km:100,blocked:false};
    delete road.hour;
    const entry=early({road,arrival:byNoon},pair);
    const edge=Date.UTC(2027,0,1,states.includes('BCS')?16:17);
    const fc=weather(1,{a:12.6,b:9},pair);
    const atEdge=P.checkMove(entry,pair,W.build(fc,pair,edge),edge);
    assert.deepEqual(atEdge.morning.misses,['road']);
    for(const delay of [-1,0,1])for(const dt of [1,2*HOUR]){
      fc.fetched=new Date(edge+delay).toISOString();
      const now=edge+dt,live=W.build(fc,pair,now,{wind:2,gust:10,daytime:90});
      const current=P.assess(entry,pair,live,now).entry;
      const r=P.checkMove(current,pair,live,now);
      const saved=JSON.stringify([current,live,r,fc]);
      const result=S.morningReplay(current,pair,fc,live,now,r);
      if(delay===1)assert.deepEqual(result,{state:'late'});
      else{
        assert.deepEqual(result.morning,atEdge.morning);
        assert.equal(result.at,edge);
        assert.deepEqual(result.clocks.map(s=>s.state),states);
      }
      assert.equal(JSON.stringify([current,live,r,fc]),saved);
    }
  }
});

test('a conflicting past hour, a warning or a different issue cannot supply morning evidence',()=>{
  const edge=Date.UTC(2027,0,1,17),now=edge+3*HOUR;
  const fc=weather(1),live=W.build(fc,camps,now);
  const entry=P.assess(early(),camps,W.build(fc,camps,edge),edge).entry;
  const r=P.checkMove(entry,camps,live,now);
  const read=(file,result=r)=>S.morningReplay(entry,camps,file,live,now,result);
  assert.equal(read(fc).state,'available');
  for(const flag of ['failed','conflict'])assert.equal(read({...fc,[flag]:true}),null);
  for(const change of [{review:true},{trial:{}},{state:'same'},{morning:{}},{setups:[]}])
    assert.equal(read(fc,{...r,...change}),null);
  for(const alter of [v=>v.data.a.speed[17]=1,v=>v.data.b.speed[17]=null,
    v=>v.data.a.lat++,v=>v.data.a.gust[22]++,v=>v.data.b.speed.pop()]){
    const bad=structuredClone(fc);
    alter(bad);
    assert.equal(read(bad),null);
  }
  assert.equal(read(weather(2)),null);
  const previous=weather(1,{b:t=>t>=edge&&t<edge+2*HOUR?30:6});
  const late=W.build(previous,camps,now);
  const visits=P.assess(early(),camps,late,now);
  assert.equal(visits.state,'held');
  assert.equal(S.morningReplay(visits.entry,camps,previous,late,now,P.checkMove(visits.entry,camps,late,now)),null);
});

test('daytime honors saved road, direction, preferences and date limits even when hours look good',()=>{
  const now=Date.UTC(2027,0,1,15),road={...byNoon,km:100,blocked:false};
  delete road.hour;
  const m=build(1,now,{a:12.6,b:9},{wind:2,gust:10,daytime:90});
  const trip=early({road,arrival:byNoon});
  const r=P.checkMove(trip,camps,m,now);
  assert.equal(r.state,'remaining');
  assert.equal(r.current.high-r.current.stay,21);
  assert.deepEqual(r.morning.misses,['road']);
  assert.equal(r.morning.requiredGain,20);
  assert.ok(Math.abs(r.morning.gain-18)<1e-8);
  assert.equal(r.morning.limit,P.roadLimit(trip.plan.alternatives[0],r.morning.gain));
  assert.deepEqual(P.checkMove(early(),camps,m,now).morning.misses,[]);
  const reverse=P.checkMove(early({direction:'north'}),camps,m,now);
  assert.deepEqual(reverse.morning.misses,['daytime']);
  assert.equal(reverse.morning.limit,null);
  const later=early({days:5,wait:2});
  const third=Date.UTC(2027,0,3,16);
  const after=build(5,third,{a:t=>new Date(t-8*HOUR).getUTCDate()===4?5:14,b:8});
  const x=P.checkMove(later,camps,after,third);
  assert.equal(x.morning.worstDate,'Jan 4, 2027');
  assert.equal(x.morning.gain,15);
  assert.deepEqual([x.morning.worst,x.morning.wins,x.morning.needed,x.morning.misses],
                   [-15,2,2,['daytime','worse-day']]);
});

test('morning comparisons cannot outlive a warning, missing hour or conflicting point',()=>{
  const entry=early(),t=Date.UTC(2027,0,1,14);
  const read=model=>P.checkMove(entry,camps,model,t).morning;
  const original=build(1,t);
  assert.ok(read(original));
  for(const m of [build(1,t,{b:25}),{...original,warning:true},{...original,stale:true},null])
    assert.equal(read(m),undefined);
  for(const id of ['a','b']){
    for(const change of [d=>d.hours.splice(4,1),d=>d.hours[4].hour++,d=>d.hours[4].gust=null]){
      const m=structuredClone(original);
      change(m.bySite[id].days[0]);
      assert.equal(read(m),undefined);
    }
    const m=structuredClone(original);
    m.bySite[id].cell='changed';
    assert.equal(read(m),undefined);
  }
  const checked=P.assess(entry,camps,original,t).entry;
  assert.equal(P.checkMove(checked,camps,build(1,t,{a:5}),t).morning,undefined);
  const warning=P.assess(entry,camps,build(1,t,{b:25}),t).entry;
  assert.equal(P.checkMove(warning,camps,original,t).morning,undefined);
});

test('only a matching destination ID and pin identify the current camp as the saved destination',()=>{
  const entry=early({arrival:byNoon}),copy=structuredClone(entry);
  const model=build(0,issued),review=P.assess(entry,camps,model,issued);
  const [start,target,other]=camps;
  assert.equal(entry.plan.kind,'move');
  for(const [home,location,drive] of [
    [null,'unset',true],[start,'origin',true],[target,'destination',false],
    [{...target,name:'New label'},'destination',false],
    [{...target,id:other.id},'elsewhere',false],[other,'elsewhere',false],
    [{...target,lat:target.lat+.001},'changed',false],
    [{...target,state:'BCS'},'changed',false],[{...start,lon:start.lon+.001},'changed',false]
  ]){
    const trip=P.savedTrip(review,model,issued,home);
    assert.equal(trip.location,location);
    assert.equal(!!trip.early,location==='destination');
    assert.equal(trip.closed,false);
    assert.equal(trip.checkDrive,drive);
    assert.equal(trip.reference,!drive);
    assert.equal(trip.compare,true);
    const check=P.checkMove(entry,camps,model,issued,undefined,home);
    assert.equal(check.state,drive?'full':'unavailable');
    if(location==='destination')assert.match(check.message,/current camp is the saved destination/);
  }
  assert.deepEqual(entry,copy);
});

test('early wind includes the current hour and stops exactly where the original check starts',()=>{
  for(const [options,count] of [[{},10],[{arrival:byNoon},22],[{wait:true},43],
    [{wait:2,days:5,arrival:{...byNoon,date:'Jan 3, 2027'}},70]]){
    const end=issued+count*HOUR;
    const wind={b:t=>t===end?30:t<issued?26:6};
    const entry=start(wind,options),snapshot=structuredClone(entry);
    const at=(now,cycle)=>{
      const model=build(cycle,now,wind);
      const review=P.assess(entry,camps,model,now);
      assert.equal(review.state,'held');
      return P.savedTrip(review,model,now,camps[1]).early;
    };
    const result=at(issued+HOUR-1,0);
    assert.equal(result.count,count);
    assert.equal(result.until.utc,end);
    assert.equal(result.peak.utc,issued);
    assert.equal(result.low,undefined);
    const cycle=Math.floor((end-base-7*HOUR)/(12*HOUR));
    assert.equal(at(end-1,cycle).count,1);
    assert.equal(at(end,cycle),null);
    assert.deepEqual(entry,snapshot);
  }
});

test('a dip can cross midnight but cannot bridge an exact 80 or start at the scheduled boundary',()=>{
  const midnight=issued+10*HOUR;
  const wind={b:t=>t===issued?13:t===issued+HOUR?9:t===issued+2*HOUR?12:
    t===midnight-HOUR?9.02:t===midnight?25:6};
  const entry=start(wind,{arrival:byNoon}),copy=structuredClone(entry);
  function summary(prefs){
    const model=build(0,issued,wind,prefs);
    const review=P.assess(entry,camps,model,issued);
    assert.equal(review.state,'held');
    return P.savedTrip(review,model,issued,camps[1]).early;
  }
  const {low,peak}=summary();
  assert.equal(low.utc,midnight-HOUR);
  assert.equal(low.dayIndex,0);
  assert.equal(Math.round(low.score),80);
  assert.equal(peak.utc,midnight);
  assert.equal(peak.dayIndex,1);
  assert.equal(summary({wind:12,gust:30}).low,undefined);
  assert.deepEqual(entry,copy);
  const first=start(wind);
  assert.equal(P.savedTrip(run(first,0,wind),build(0,issued,wind),issued,camps[1]).early.low,undefined);
});

test('an incomplete, stale, conflicting or shifted early window never reports a partial peak',()=>{
  const entry=start({},{wait:true});
  for(const change of [
    m=>{m.bySite.b.days[0].hours.splice(3,1)},
    m=>{m.bySite.b.days[1].hours[4].gust=NaN},
    m=>{m.bySite.b.days[0].hours[3].score=0},
    m=>{m.bySite.b.days[0].hours[5].offset='GMT'},
    m=>{m.bySite.b.cell='other'},
    m=>{m.hour++},m=>{m.fetched=issued+HOUR},m=>{m.warning=true},m=>{m.stale=true}
  ]){
    const model=build(0,issued);
    const review=P.assess(entry,camps,model,issued);
    change(model);
    const result=P.savedTrip(review,model,issued,camps[1]).early;
    assert.ok(result.unavailable&&!result.peak&&!result.low);
  }
});

test('the two 1 AM samples during the fall clock change have distinct offsets and links',()=>{
  const init=Date.parse('2026-10-31T12:00Z'),now=init+10*HOUR;
  const repeat=Date.parse('2026-11-01T08:00Z');
  const wind={b:t=>t===repeat?16:t===repeat+HOUR?24:6};
  const model=build((init-base)/(12*HOUR),now,wind);
  const plan=P.issue(camps,model,{origin:'a',wait:true},now);
  const review=P.assess({plan,checked:init},camps,model,now);
  const {low,peak,count}=P.savedTrip(review,model,now,camps[1]).early;
  assert.equal(count,43);
  assert.ok(low.repeated&&peak.repeated);
  assert.equal(low.hour,1);
  assert.equal(peak.hour,1);
  assert.notEqual(low.offset,peak.offset);
  assert.equal(peak.utc-low.utc,HOUR);
});

test('arrival keeps scheduled warnings, review dates, access changes and outage states intact',()=>{
  const original=start({a:11},{wait:true}),now=issued+12*HOUR;
  const current=build(1,now,{a:26}),target=camps[1];
  const warning=P.assess(original,camps,current,now);
  assert.equal(warning.state,'worse');
  assert.equal(P.windReview(warning.entry,camps,current,now).camp.id,camps[0].id);
  const entry=warning.entry,copy=structuredClone(entry);
  for(const [input,roster,model,t,state] of [
    [entry,camps,current,now,'worse'],
    [entry,camps,null,now,'worse'],
    [original,camps,null,now,'paused'],
    [entry,[camps[0],{...target,fee_status:'paid'}],current,now,'access'],
    [entry,camps,null,entry.plan.reviewAt,'due']
  ]){
    const review=P.assess(input,roster,model,t);
    const result=P.savedTrip(review,model,t,target);
    assert.equal(review.state,state);
    assert.equal(result.location,'destination');
    assert.equal(result.checkDrive,false);
    assert.equal(result.reference,true);
    assert.equal(result.compare,!!model);
    assert.deepEqual(result.stops,P.savedTrip(review,model,t).stops);
    assert.deepEqual(review.entry,input);
  }
  assert.deepEqual(entry,copy);
});

test('a stay or watch never turns into an arrival at a rejected alternative',()=>{
  for(const entry of [start({a:5}),start({},{radius:10})]){
    const model=build(0,issued,entry.plan.kind==='stay'?{a:5}:{});
    assert.notEqual(entry.plan.kind,'move');
    const review=P.assess(entry,camps,model,issued);
    const current=P.savedTrip(review,model,issued,camps[0]);
    assert.equal(current.location,'origin');
    assert.equal(current.checkDrive,false);
    const other=P.savedTrip(review,model,issued,camps[1]);
    assert.equal(other.location,'elsewhere');
    assert.equal(other.reference,true);
    assert.equal(other.checkDrive,false);
  }
});

test('an offline summary uses the saved dates and camps, including a veto or a watch',()=>{
  const veto={origin:'a',destination:'b',date:'Jan 2, 2027',km:50,blocked:true};
  const cases=[
    [start(),'move',[['a',null,null],['b','Jan 1, 2027','Jan 3, 2027']]],
    [start({},{wait:true}),'move',[['a','Jan 1, 2027','Jan 1, 2027'],['b','Jan 2, 2027','Jan 3, 2027']]],
    [start({},{wait:true,road:veto}),'stay',[['a','Jan 1, 2027','Jan 3, 2027']]],
    [start({},{radius:10}),'watch',[['a','Jan 1, 2027','Jan 3, 2027']]]
  ];
  for(const [entry,kind,stops] of cases){
    assert.equal(entry.plan.kind,kind);
    const original=structuredClone(entry);
    for(const model of [null,{warning:true},{stale:true}]){
      const review=P.assess(entry,camps,model,issued);
      const trip=P.savedTrip(review,model,issued);
      assert.equal(trip.reference,true);
      assert.equal(trip.compare,false);
      assert.equal(trip.checkDrive,false);
      assert.deepEqual(trip.stops.map(s=>[s.camp.id,s.first,s.last]),stops);
    }
    const restored=P.savedTrip(run(entry,0),build(0,issued),issued);
    assert.equal(restored.reference,false);
    assert.equal(restored.compare,true);
    assert.equal(restored.checkDrive,kind==='move');
    assert.deepEqual(entry,original);
  }
});

test('a saved warning remains visible through an outage, access change and later review',()=>{
  const now=issued+12*HOUR,entry=run(start(),1,{b:24}).entry,copy=structuredClone(entry);
  const current=build(1,now,{b:24});
  for(const [sites,model,t,state,checkDrive,compare] of [
    [camps,current,now,'worse',true,true],
    [camps,{...current,warning:true},now,'worse',false,false],
    [camps.filter(s=>s.id!=='b'),current,now,'access',false,true],
    [camps,null,entry.plan.reviewAt,'due',false,false]
  ]){
    const review=P.assess(entry,sites,model,t);
    const saved=P.savedTrip(review,model,t);
    assert.equal(review.state,state);
    assert.equal(saved.reference,true);
    assert.equal(saved.checkDrive,checkDrive);
    assert.equal(saved.compare,compare);
    assert.equal(saved.stops.at(-1).camp.id,'b');
    assert.deepEqual(review.entry,copy);
  }
});

test('the saved travel window ends after setup without ending the stay or changing the plan',()=>{
  const entry=early({arrival:byNoon}),original=structuredClone(entry);
  const noon=Date.parse('2027-01-01T20:00Z');
  for(const t of [noon-1,noon,noon+1,noon+2*HOUR]){
    const model=build(2,t),review=P.assess(entry,camps,model,t);
    const trip=P.savedTrip(review,model,t);
    assert.equal(review.state,'held');
    assert.equal(trip.checkDrive,t<=noon);
    assert.equal(trip.reference,t>noon);
    assert.equal(P.checkMove(entry,camps,model,t).state,t<=noon?'remaining':'unavailable');
    assert.equal(trip.compare,true);
    assert.deepEqual(review.entry.plan,original.plan);
  }
});

test('a delayed saved move closes at the earlier local 5 PM in either direction',()=>{
  for(const origin of ['a','b']){
    const sites=camps.map(s=>s.id===origin?{...s,state:'BCS'}:s);
    const entry=early({wait:true},sites),end=Date.parse('2027-01-03T00:00Z');
    for(const now of [end-24*HOUR,end-1,end,end+1]){
      const model=build(now<end-HOUR?2:4,now,{},undefined,sites);
      const trip=P.savedTrip(P.assess(entry,sites,model,now),model,now);
      assert.equal(trip.closed,now>=end);
      assert.equal(trip.checkDrive,now<end);
      assert.equal(P.checkMove(entry,sites,model,now).state==='unavailable',now>=end);
    }
  }
});

test('a calmer starting camp can erase the benefit while the saved decision holds',()=>{
  const entry=early({arrival:byNoon}),original=structuredClone(entry);
  const model=build(0,issued,{a:6,b:6,c:1},{wind:2,gust:10,daytime:90});
  assert.equal(P.assess(entry,camps,model,issued).state,'held');
  const r=P.checkMove(entry,camps,model,issued);
  assert.equal(r.state,'full');
  assert.equal(r.outcome,'short');
  assert.equal(r.misses[0],'already-comfortable');
  assert.deepEqual(r.original,{stay:0,low:21,high:21});
  assert.deepEqual(r.current,{stay:24,low:21,high:21});
  assert.equal(r.scores[0].daytime,95);
  assert.equal(r.review,false);
  assert.deepEqual(entry,original);
});

test('never rerank or shift dates, even if a new favorite qualifies',()=>{
  const entry=early(),model=build(0,issued,{b:8,c:4});
  assert.equal(P.issue(camps,model,{origin:'a'},issued).target,'c');
  const r=P.checkMove(entry,camps,model,issued);
  assert.equal(r.outcome,'enough');
  assert.equal(r.scores[1].daytime,85);
  assert.equal(r.required,3);
  assert.deepEqual(r.current,{stay:0,low:16,high:24});
  assert.equal(entry.plan.target,'b');
  assert.equal(P.checkMove(entry,camps.slice(0,2),model,issued).scores[1].daytime,85);
});

test('the saved arrival can veto a move, while unknown setup keeps the range',()=>{
  const end=Date.parse('2027-01-01T20:00Z');
  const model=build(0,issued,{a:16,b:t=>t<end?7:10});
  const known=P.checkMove(early({arrival:byNoon}),camps,model,issued);
  assert.equal(known.outcome,'short');
  assert.equal(known.setupBy,undefined);
  assert.deepEqual(known.misses,['travel']);
  assert.deepEqual(known.current,{stay:0,low:0,high:0});
  const unknown=P.checkMove(early(),camps,model,issued);
  assert.equal(unknown.outcome,'conditional');
  assert.equal(unknown.setupBy,9);
  assert.deepEqual(unknown.current,{stay:0,low:0,high:3});
});

test('new forecast checks the same drive with a different cutoff without changing the original',()=>{
  const wind=hours=>({a:16,b:t=>hours.includes((t-base)/HOUR)?7:10});
  // At the destination January 1, 09, 11, 13 and 15 are originally comfortable.
  const entry=early({},camps,wind([29,31,33,35]));
  const copy=structuredClone(entry);
  assert.equal(P.setupCutoff(entry.plan),11);
  const newer=build(0,issued,wind([29,30,33,34,35]));
  const r=P.checkMove(entry,camps,newer,issued);
  assert.equal(r.outcome,'conditional');
  assert.equal(r.originalSetupBy,11);
  assert.equal(r.setupBy,13);
  assert.equal(P.checkMove(entry,camps,build(0,issued),issued).setupBy,undefined);
  assert.equal(P.checkMove(entry,camps,build(0,issued,{a:6}),issued).setupBy,undefined);
  assert.deepEqual(entry,copy);
  assert.equal(P.setupCutoff(entry.plan),11);
});

test('departure setup choices compare both issues at the same unelapsed hour in destination time',()=>{
  const sites=camps.map(s=>s.id==='b'?{...s,state:'BCS'}:s);
  const wind={a:16,b:t=>[28,30,32,33,35].includes((t-base)/HOUR)?7:10};
  for(const arrival of [undefined,byNoon]){
    const entry=early({arrival},sites),copy=structuredClone(entry);
    const t=Date.parse('2027-01-01T18:30Z');
    const result=P.checkMove(entry,sites,build(2,t,wind,undefined,sites),t);
    assert.deepEqual(result.first,[11,12]);
    assert.deepEqual(result.setups,[
      {hour:12,saved:21,latest:3},{hour:13,saved:20,latest:3},
      {hour:14,saved:19,latest:2},{hour:15,saved:18,latest:1},
      {hour:16,saved:17,latest:1},{hour:17,saved:16,latest:0}
    ]);
    assert.equal(result.current.stay,0);
    assert.equal(result.scores,null);
    assert.equal(result.trial,undefined);
    assert.equal(result.windTest,undefined);
    assert.equal(result.roadLimit,undefined);
    assert.deepEqual(entry,copy);
    const at=t+HOUR/2;
    const check=now=>P.checkMove(entry,sites,build(2,now,wind,undefined,sites),now);
    assert.equal(check(at).setups[0].hour,12);
    if(arrival)assert.equal(check(at+1).state,'unavailable');
    else assert.equal(check(at+1).setups[0].hour,13);
  }
});

test('departure hours for a later stay exclude all waiting days, past hours and the in-progress hour',()=>{
  const entry=early({days:5,wait:2});
  const now=Date.parse('2027-01-03T21:10Z');
  const model=build(6,now);
  const check=P.checkMove(entry,camps,model,now);
  assert.equal(check.state,'remaining');
  assert.deepEqual(check.first,[14,14]);
  assert.equal(check.required,3);
  assert.equal(check.current.stay,0);
  assert.deepEqual(check.setups.map(s=>[s.hour,s.saved,s.latest]),[[14,19,19],[15,18,18],[16,17,17],[17,16,16]]);
  const last=Date.parse('2027-01-04T00:01Z');
  assert.deepEqual(P.checkMove(entry,camps,build(6,last),last).setups,[{hour:17,saved:16,latest:16}]);
});

test('a bad or conflicting update cannot yield arrival options',()=>{
  const now=Date.parse('2027-01-01T18:30Z');
  const model=build(2,now),entry=early();
  const copy=P.assess(entry,camps,model,now).entry;
  assert.equal(P.checkMove(copy,camps,model,now).state,'remaining');
  for(const id of ['a','b']){
    const changed=build(2,now,{[id]:10});
    assert.equal(P.checkMove(copy,camps,changed,now).state,'unavailable');
    const bad=structuredClone(model);
    bad.bySite[id].days[0].hours[2].gust=null;
    assert.equal(P.checkMove(copy,camps,bad,now).state,'unavailable');
  }
  for(const update of [null,{...model,warning:true},{...model,stale:true},build(2,now,{b:23})])
    assert.equal(P.checkMove(entry,camps,update,now).setups,undefined);
  const latched=P.assess(entry,camps,build(1,issued+12*HOUR,{b:24}),issued+12*HOUR).entry;
  assert(latched.flag);
  assert.equal(P.checkMove(latched,camps,model,now).setups,undefined);
});

test('on the travel date only future whole hours count toward the destination cutoff',()=>{
  const sites=camps.map(s=>s.id==='b'?{...s,state:'BCS'}:s);
  const entry=early({},sites);
  const wind={a:16,b:t=>[28,30,32,33,35].includes((t-base)/HOUR)?7:10};
  const check=t=>P.checkMove(entry,sites,build(2,t,wind,undefined,sites),t);
  const t=Date.parse('2027-01-01T18:30Z'); // 11:30 at destination, first full hour 12
  const r=check(t);
  assert.equal(r.state,'remaining');
  assert.deepEqual(r.first,[11,12]);
  const outside=P.outdoorTime(entry.plan,undefined,r);
  assert.equal(outside.rows[0].stay.from,11);
  assert.equal(outside.rows[0].move.from,12);
  assert.deepEqual(outside.rows[0].move.longest,{start:13,end:15});
  assert.deepEqual(P.outdoorTime(entry.plan,14,r).rows[0].move.longest,{start:14,end:15});
  assert.equal(P.outdoorTime(entry.plan,17,r).rows[0].move.longest,null);
  assert.deepEqual([r.outcome,r.setupBy],['conditional',13]);
  assert.equal(check(Date.parse('2027-01-01T20:00Z')).setupBy,13);
  const late=check(Date.parse('2027-01-01T20:00Z')+1);
  assert.deepEqual([late.outcome,late.setupBy],['short',undefined]);
});

test('the saved column also drops elapsed comfortable time at the origin',()=>{
  const wind={a:t=>t===base+29*HOUR?7:16,b:t=>[29,31,33,35,36].includes((t-base)/HOUR)?7:10};
  const entry=early({},camps,wind);
  assert.equal(P.setupCutoff(entry.plan),11);
  const now=Date.parse('2027-01-01T18:30Z');
  const result=P.checkMove(entry,camps,build(2,now,wind),now);
  assert.equal(result.state,'remaining');
  assert.deepEqual(result.original,{stay:0,low:0,high:4});
  assert.equal(result.originalSetupBy,13);
  assert.equal(result.setupBy,13);
  assert.equal(P.setupCutoff(entry.plan),11);
  const shift=P.departureChange(entry.plan,result,12);
  assert.deepEqual(shift,{elapsed:1,min:0,max:0,rows:[
    {hour:12,initial:2,remaining:3,updated:3,revision:0}
  ]});
});

test('a revision can exactly cancel elapsed time and vary between identical endpoint effects',()=>{
  const first=base+29*HOUR;
  const pattern=(hours,other)=>t=>hours.includes((t-first)/HOUR)?7:other;
  const original={a:pattern([0,3],18),b:pattern([0,1,2,3,5,6,7],10)};
  const next={a:pattern([3,4],18),b:pattern([0,1,2,4,5,6,7],10)};
  const entry=early({},camps,original),copy=structuredClone(entry);
  const now=first+HOUR*1.5;
  const result=P.checkMove(entry,camps,build(2,now,next),now);
  const at=h=>P.departureChange(entry.plan,result,h);
  assert.equal(result.state,'remaining');
  assert.deepEqual(at(12).rows,[{hour:12,initial:2,remaining:3,updated:2,revision:-1}]);
  const all=at();
  assert.equal(all.elapsed,1);
  assert.deepEqual([all.min,all.max],[-1,0]);
  assert.equal(at(11).min,-1);
  assert.equal(at(13).min,0);
  assert.equal(at(17).min,-1);
  assert.equal(at(10),null);
  for(const x of [null,{state:'full'},{...result,review:true},{...result,init:entry.plan.init},
    {...result,first:[9,9]},{...result,setups:[{hour:12,saved:0,latest:3}]}])
    assert.equal(P.departureChange(entry.plan,x,12),null);
  assert.deepEqual(entry,copy);
});

test('both clocks, the selected setup and only the destination dates determine the effect',()=>{
  const sites=camps.map(s=>s.id==='b'?{...s,state:'BCS'}:s);
  const first=Date.parse('2027-01-02T17:00Z');
  const wind={a:t=>t<=first+HOUR?7:15,b:5};
  const entry=early({wait:true,days:5},sites,wind);
  for(const [now,elapsed] of [[first,0],[first+1,1],[first+HOUR,1],[first+HOUR+1,2]]){
    const current=build(3,now,{a:15,b:5},undefined,sites);
    const r=P.checkMove(entry,sites,current,now);
    assert.equal(r.state,'remaining');
    const change=P.departureChange(entry.plan,r,12);
    assert.equal(change.elapsed,elapsed);
    assert.deepEqual(change.rows,[{hour:12,initial:27,remaining:27+elapsed,updated:29,revision:2-elapsed}]);
    assert.equal(P.departureChange(entry.plan,r).rows[0].hour,10+elapsed);
  }
});

test('waiting excludes the shared day and preserves a fixed two-day trip',()=>{
  const entry=early({wait:true,arrival:{...byNoon,date:'Jan 2, 2027'}});
  const next=issued+12*HOUR;
  const r=P.checkMove(entry,camps,build(1,next,{a:t=>t<Date.parse('2027-01-02T08:00Z')?5:14}),next);
  assert.equal(r.state,'full');
  assert.equal(r.required,2);
  assert.deepEqual(r.original,{stay:0,low:13,high:13});
  assert.deepEqual(r.current,r.original);
  assert.equal(r.outcome,'enough');
});

test('departure day uses only full hours still ahead at each end, never full-day tests',()=>{
  const sites=camps.map(s=>s.id==='b'?{...s,state:'BCS'}:s);
  const entry=early({},sites);
  const now=Date.parse('2027-01-01T18:30Z'); // 10:30 at home, 11:30 away
  const r=P.checkMove(entry,sites,build(2,now,{a:6},undefined,sites),now);
  assert.equal(r.state,'remaining');
  assert.equal(r.scores,null);
  assert.deepEqual(r.first,[11,12]);
  assert.deepEqual(r.original,{stay:0,low:16,high:21});
  assert.deepEqual(r.current,{stay:22,low:16,high:21});
  assert.equal(r.outcome,'short');
  const timed=early({arrival:byNoon},sites);
  const noon=Date.parse('2027-01-01T19:00Z');
  const check=t=>P.checkMove(timed,sites,build(2,t,{},undefined,sites),t);
  assert.equal(check(noon).current.low,21);
  assert.equal(check(noon+1).state,'unavailable');
  assert.equal(P.checkMove(entry,sites,build(2,noon),entry.plan.reviewAt).state,'unavailable');
});

test('no guidance with no new issue, changed evidence, stale data or an incomplete route',()=>{
  const entry=early();
  const same=build(-1,issued);
  assert.equal(P.checkMove(entry,camps,same,issued).state,'same');
  const model=build(0,issued);
  const check=(m,sites=camps)=>P.checkMove(entry,sites,m,issued);
  for(const m of [null,{...model,warning:true},{...model,stale:true},{...model,fetched:issued+HOUR}]){
    assert.equal(check(m).state,'unavailable');
  }
  for(const id of ['a','b']){
    const x=structuredClone(model);
    x.bySite[id].days[1].hours[12].gust=null;
    assert.equal(check(x).state,'unavailable');
    x.bySite[id].cell='shifted';
    assert.equal(check(x).state,'unavailable');
    delete x.bySite[id];
    assert.equal(check(x).state,'unavailable');
    assert.equal(check(model,camps.map(s=>s.id===id?{...s,access_notes:'Gate closed'}:s)).state,'unavailable');
  }
  const morning=issued+12*HOUR,m=build(1,morning);
  m.bySite.a.days[0].hours.shift();
  assert.equal(P.checkMove(entry,camps,m,morning).state,'unavailable');
  assert.equal(P.checkMove(start({a:5}),camps,model,issued).state,'unavailable');
});

test('conflicting copies of the same update pause the drive check at either endpoint',()=>{
  const entry=early({arrival:byNoon});
  const saved=P.assess(entry,camps,build(0,issued),issued).entry;
  const before=JSON.stringify(saved);
  for(const revision of [{a:7},{b:8},{b:t=>t<Date.parse('2027-01-01T20:00Z')?11:6}]){
    const check=P.checkMove(saved,camps,build(0,issued,revision),issued);
    assert.equal(check.state,'unavailable');
    assert.match(check.message,/Conflicting/);
  }
  assert.equal(P.checkMove(saved,camps,build(0,issued,{c:1}),issued).state,'full');
  assert.equal(JSON.stringify(saved),before);
});

test('a warning survives a better later forecast without replacing the trip or dismissing the alert',()=>{
  const warning=P.assess(early(),camps,build(0,issued,{b:24}),issued).entry;
  const copy=structuredClone(warning);
  assert.ok(warning.flag);
  const now=issued+12*HOUR;
  const r=P.checkMove(warning,camps,build(1,now),now);
  assert.equal(r.review,true);
  assert.equal(r.state,'remaining');
  const wind={a:16,b:t=>[29,30,32,34].includes((t-base)/HOUR)?7:10};
  const conditional=P.checkMove(warning,camps,build(1,now,wind),now);
  assert.equal(conditional.outcome,'conditional');
  assert.equal(conditional.review,true);
  assert.equal(conditional.setupBy,undefined);
  assert.equal(conditional.originalSetupBy,undefined);
  assert.equal(P.checkMove(warning,camps,null,now).state,'unavailable');
  assert.deepEqual(warning,copy);
});

test('latest what-ifs use original settings and leave every saved comparison unchanged',()=>{
  const entry=early({arrival:byNoon});
  const frozen=structuredClone(entry);
  const model=build(0,issued,{b:7,c:1},{wind:12,gust:30,daytime:50});
  const result=P.checkMove(entry,camps,model,issued);
  assert.equal(result.state,'full');
  assert.equal(result.outcome,'enough');
  assert.ok(P.readableTest(entry.plan,result.windTest));
  assert.deepEqual(result.windTest.forecast,{low:21,high:21,result:'passes'});
  assert.deepEqual(result.windTest.windier,{low:0,high:0,result:'hours'});
  assert.deepEqual(result.windTest.split,{low:21,high:21,result:'passes'});
  const shifted=P.checkMove(entry,camps,build(0,issued,{b:8},{wind:12,gust:30,daytime:50}),issued);
  assert.deepEqual(shifted.windTest.split,{low:0,high:0,result:'hours'});
  assert.equal(entry.plan.windTest.split.result,'passes');
  assert.equal(entry.plan.windTest.windier.result,'passes');
  assert.deepEqual(entry,frozen);
});

test('a forecast update and a later setup recompute deadlines without changing the original examples',()=>{
  const entry=start({a:15,b:6},{arrival:byNoon}),p=entry.plan;
  const old=JSON.stringify(entry);
  const now=base+18*HOUR; // The next run is available before local midnight.
  const model=build(1,now,{a:15,b:t=>[29,31,33,34,35].includes((t-base)/HOUR)?6:7},
    {wind:12,gust:25,daytime:80});
  assert.equal(P.windDeadlines(p,p.windTest,p.windSetup).windier,17);
  for(const hour of [12,13,14]){
    const r=P.checkMove(entry,camps,model,now,{...byNoon,hour});
    assert.equal(r.outcome,'enough');
    const limits=P.windDeadlines(p,r.windTest,r.windSetup,hour);
    assert.equal(limits.windier,13);
    assert.equal(r.windTest.windier.result,hour<=13?'passes':'travel');
  }
  assert.equal(JSON.stringify(entry),old);
});

test('wind distance uses the trial kilometres, matching forecast and saved settings without changing the plan',()=>{
  const wind={a:13,b:7},entry=start(wind,{arrival:byNoon}),p=entry.plan;
  const copy=structuredClone(entry);
  assert.deepEqual(P.windRoads(p),{});
  for(const newer of [false,true]){
    const now=newer?base+18*HOUR:issued,cap=newer?200:100;
    const model=newer?build(1,now,{a:14,b:7},{wind:11,gust:20,daytime:85}):build(0,now,wind);
    for(const km of [cap,cap+1]){
      const r=P.checkMove(entry,camps,model,now,{...byNoon,km});
      assert.equal(r.outcome,'enough');
      assert.deepEqual(P.windRoads(p,r).calmer,km===cap?undefined:{reason:'road',km:cap,by:17});
    }
  }
  assert.deepEqual(entry,copy);
});

test('suppress new examples for a warning, shortfall, incomplete data or a partial travel day',()=>{
  const entry=early();
  const later=issued+12*HOUR;
  const current=wind=>build(0,issued,wind);
  const withWarning=P.assess(entry,camps,current({b:24}),issued).entry;
  assert.ok(withWarning.flag);
  const missing=current({});
  missing.bySite.a.days[1].hours[9].speed=null;
  for(const [saved,model,now] of [[entry,current({a:5}),issued],[entry,missing,issued],
      [entry,build(1,later),later],[withWarning,current({b:24}),issued]]){
    const result=P.checkMove(saved,camps,model,now);
    assert.equal(result.windTest,undefined);
    assert.equal(result.windSetup,undefined);
    assert.equal(result.windDistance,undefined);
  }
});

const drive={origin:'a',destination:'b',date:'Jan 1, 2027',km:150,blocked:false};

test('try distance and setup against the saved forecast without changing the saved comparison',()=>{
  const wind={a:12,b:8},entry=early({},camps,wind),before=structuredClone(entry);
  const model=build(-1,issued,wind);
  const test=change=>P.checkMove(entry,camps,model,issued,{...byNoon,...change});
  assert.equal(P.checkMove(entry,camps,model,issued).state,'same');
  const at=test({km:100}),over=test({km:101});
  assert.equal(at.outcome,'enough');
  assert.equal(at.roadLimit,100);
  assert.deepEqual(at.trial,{km:100,hour:12,same:true});
  assert.deepEqual(at.original,{stay:0,low:16,high:24});
  assert.deepEqual(at.current,{stay:0,low:21,high:21});
  assert.deepEqual(over.current,at.current);
  assert.deepEqual(over.misses,['road']);
  assert.equal(over.outcome,'short');
  assert.equal(over.windTest,undefined);
  assert.deepEqual(entry,before);
});

test('two passing changes can jointly fail on road distance, preserving original inputs',()=>{
  const saved=early({},camps,{a:13,b:8}),latest=build(0,issued,{a:12,b:8,c:1});
  const entry=P.assess(saved,camps,latest,issued).entry;
  const before=structuredClone(entry);
  const check=params=>P.checkMove(entry,camps,latest,issued,params);
  assert.equal(check().outcome,'enough');
  const result=check({...byNoon,km:150});
  assert.deepEqual(result.trial,{km:150,hour:12,same:false,travelOnly:'enough',weatherOnly:'enough'});
  assert.equal(result.outcome,'short');
  assert.deepEqual(result.misses,['road']);
  assert.equal(result.roadLimit,100);
  assert.equal(check({...byNoon,km:100}).outcome,'enough');
  assert.deepEqual(entry,before);
});

test('a trial retains unspecified road or setup, and a different arrival can reverse the hours test',()=>{
  const wind={a:13,b:8};
  const e=early({arrival:byNoon,road:drive},camps,wind);
  const model=build(0,issued,wind);
  const road=P.checkMove(e,camps,model,issued,{...drive,km:190});
  assert.equal(road.trial.hour,12);
  assert.equal(road.current.high,21);
  assert.equal(road.original.high,21);
  const setup=P.checkMove(e,camps,model,issued,{...byNoon,hour:17});
  assert.equal(setup.trial.km,150);
  assert.equal(setup.current.high,16);
  assert.equal(setup.original.high,21);
  const tight={a:15,b:t=>W.local(t,'BC').hour===9?7:10};
  const earlyOnly=early({},camps,tight);
  const after=P.checkMove(earlyOnly,camps,build(0,issued,tight),issued,byNoon);
  assert.equal(after.trial.weatherOnly,'conditional');
  assert.equal(after.trial.travelOnly,'short');
  assert.equal(after.outcome,'short');
  assert.deepEqual(after.misses,['travel']);
});

test('road trials bind to the original trip including delayed departure and direction cost',()=>{
  const wind={a:13,b:8};
  const entry=early({direction:'north',wait:true},camps,wind);
  const check=x=>P.checkMove(entry,camps,build(-1,issued,wind),issued,x);
  assert.equal(check(byNoon).state,'unavailable');
  const t={...byNoon,date:'Jan 2, 2027',km:100};
  assert.equal(check(t).required,2);
  assert.equal(check(t).roadLimit,100);
  assert.equal(check(t).outcome,'enough');
  assert.equal(check({...t,km:101}).outcome,'short');
  for(const bad of [{origin:'b'},{destination:'c'},{km:1},{km:null},{km:30.5},{km:'100'},
    {hour:8},{hour:18},{hour:null},{km:undefined,hour:undefined}])
    assert.equal(check({...t,...bad}).state,'unavailable');
  assert.equal(check(null).state,'unavailable');
});

test('never try new travel details on a stale, conflicting or partial forecast or a warning',()=>{
  const entry=early(),model=build(-1,issued);
  for(const m of [{...model,stale:true},{...model,warning:true},build(-1,issued,{a:11}),
      build(-1,issued,{b:9}),build(0,issued,{b:25})])
    assert.equal(P.checkMove(entry,camps,m,issued,byNoon).state,'unavailable');
  const changed=camps.map(c=>c.id==='a'?{...c,access_notes:'Updated'}:c);
  assert.equal(P.checkMove(entry,changed,model,issued,byNoon).state,'unavailable');
  const warning=P.assess(entry,camps,build(0,issued,{b:25}),issued).entry;
  const now=issued+12*HOUR,newer=build(1,now);
  assert.equal(P.checkMove(warning,camps,newer,now,byNoon).state,'unavailable');
  const mixed=camps.map(c=>c.id==='a'?{...c,state:'BCS'}:c);
  const trip=early({},mixed);
  const midnight=Date.parse('2027-01-01T07:00Z');
  assert.equal(P.canTryDrive(trip.plan,midnight-1),true);
  assert.equal(P.canTryDrive(trip.plan,midnight),false);
  const current=build(1,midnight,{},W.defaults,mixed);
  assert.equal(P.checkMove(trip,mixed,current,midnight,byNoon).state,'unavailable');
  assert.equal(P.checkMove(trip,mixed,current,midnight).state,'remaining');
});

test('a saved detour can fail only the distance test on a new issue',()=>{
  const e=early({road:drive,arrival:byNoon});
  const copy=structuredClone(e);
  const model=build(0,issued,{a:12,b:8,c:1});
  const checked=P.checkMove(e,camps,model,issued);
  assert.equal(checked.state,'full');
  assert.deepEqual(checked.misses,['road']);
  assert.equal(checked.roadLimit,100);
  assert.equal(checked.outcome,'short');
  assert.equal(checked.windTest,undefined);
  assert.equal(P.checkMove(early({arrival:byNoon}),camps,model,issued).outcome,'enough');
  assert.equal(P.assess(e,camps,model,issued).state,'held');
  const partial=Date.parse('2027-01-01T18:30Z');
  const r=P.checkMove(e,camps,build(2,partial),partial);
  assert.equal(r.state,'remaining');
  assert.equal(r.roadLimit,undefined);
  assert.deepEqual(e,copy);
});

test('both ends of a road check matter even for a saved stay',()=>{
  for(const road of [drive,{...drive,blocked:true,km:null},{...drive,km:700}]){
    const entry=start({},{road});
    for(const i of [0,1]){
      const edited=structuredClone(camps);
      edited[i].access_notes='Changed access';
      assert.equal(P.assess(entry,edited,build(0,issued),issued).state,'access');
    }
    const worse=entry.plan.kind==='move'?{b:35}:{a:35};
    assert.equal(run(entry,1,worse).state,'worse');
  }
});

test('access review explains both endpoints without overwriting saved evidence or an existing alert',()=>{
  const entry=early({scope:'beach',arrival:byNoon});
  const alert=P.assess(entry,camps,build(0,issued,{b:34}),issued);
  assert.equal(alert.state,'worse');
  const before=structuredClone(alert.entry),latest=structuredClone(camps);
  Object.assign(latest[0],{lat:30.1,precision:'area',coast:'Gulf',access_notes:'Approach moved'});
  Object.assign(latest[1],{review:'hold',fee_status:'unknown',shore:'other',access_notes:'Disputed entrance',
    overnight_evidence:'Parking only',fee_detail:'Rates unavailable'});
  const expected=[
    {id:'a',fields:['pin','precision','coast','access_notes']},
    {id:'b',fields:['eligibility','fee','shore','access_notes','overnight_evidence','fee_detail']}
  ];
  const review=P.assess(alert.entry,latest,null,issued);
  assert.equal(review.state,'access');
  assert.equal(review.changedId,'a');
  assert.deepEqual(review.changes,expected);
  const drive=P.checkMove(alert.entry,latest,null,issued);
  assert.equal(drive.state,'unavailable');
  assert.deepEqual(drive.changes,expected);
  assert.deepEqual(review.entry,before);
  assert.deepEqual(alert.entry,before);
  assert.equal(P.assess(review.entry,camps,null,issued).state,'worse');
});

test('pin removal, hold alone and fee uncertainty remain distinct from a source refresh',()=>{
  const original=structuredClone(camps);
  original[1].access_notes='Check gate';
  const entry=early({},original),model=build(0,issued);
  function assess(update){
    const rows=structuredClone(original);
    if(update)Object.assign(rows[1],update);
    else rows.splice(1,1);
    return P.assess(entry,rows,model,issued);
  }
  assert.deepEqual(assess().changes,[{id:'b',fields:['missing']}]);
  assert.deepEqual(assess({review:'hold'}).changes,[{id:'b',fields:['eligibility']}]);
  assert.deepEqual(assess({fee_status:'unknown'}).changes,[{id:'b',fields:['fee']}]);
  assert.equal(assess({checked_on:'2026-12-31',source_date:'2026',check_url:'https://example.org/',
    access_notes:'  Check  gate  ',shore:'other'}).state,'held');
  assert.deepEqual(P.assess(early({scope:'beach'},original),original.map(s=>({...s,shore:'other'})),model,issued)
    .changes,[{id:'b',fields:['shore']}]);
});

test('the optional trip check also explains changes to an origin outside routine monitoring',()=>{
  const entry=early(),before=structuredClone(entry),model=build(0,issued);
  const latest=structuredClone(camps);
  latest[0].access_notes='New entrance';
  latest[2].review='hold';
  assert.equal(P.assess(entry,latest,model,issued).state,'held');
  const result=P.checkMove(entry,latest,model,issued);
  assert.equal(result.state,'unavailable');
  assert.deepEqual(result.changes,[{id:'a',fields:['access_notes']}]);
  assert.deepEqual(entry,before);
});

test('an access review cannot hide a new decline at an unchanged pin or suppress conflict checks',()=>{
  const entry=early(),original=structuredClone(entry),latest=structuredClone(camps);
  latest[1].access_notes='Verify parking';
  const check=(saved,model,sites=latest)=>P.assess(saved,sites,model,issued);
  const calm=check(entry,build(0,issued));
  assert.equal(calm.state,'access');
  assert.equal(calm.windState,'held');
  assert.ok(calm.entry.checked>entry.checked);
  const bad=build(0,issued,{b:36});
  const conflict=check(calm.entry,bad);
  assert.equal(conflict.windState,'paused');
  assert.match(conflict.message,/Conflicting/);
  assert.equal(conflict.entry,calm.entry);
  const worse=check(entry,bad);
  assert.equal(worse.state,'access');
  assert.equal(worse.windState,'worse');
  assert.match(worse.message,/worsened/);
  assert.deepEqual(worse.entry.flag,check(entry,bad,camps).entry.flag);
  assert.equal(check(worse.entry,null).entry.flag,worse.entry.flag);
  assert.deepEqual(entry,original);
  assert.deepEqual(worse.entry.plan,entry.plan);
  for(const changed of [latest.filter(s=>s.id!=='b'),latest.map(s=>s.id==='b'?{...s,lon:-115.1}:s)]){
    const review=check(entry,bad,changed);
    assert.equal(review.windState,'paused');
    assert.equal(review.entry,entry);
    assert.match(review.message,/location changed/);
  }
});

test('the first alert follows the affected camp across midnight even after another update',()=>{
  const now=issued+12*HOUR,second=Date.parse('2027-01-02T08:00Z');
  const wind={b:t=>[second-HOUR,second].includes(t)?25:5};
  const model=build(1,now,wind,{wind:12,gust:30,daytime:80});
  const {entry}=P.assess(start(),camps,model,now);
  const copy=structuredClone(entry);
  const r=P.windReview(entry,camps,model,now);
  assert.equal(r.state,'trigger');
  assert.equal(r.camp.id,'b');
  assert.equal(r.repeats,null);
  assert.deepEqual(r.rows.map(h=>[h.date,h.hour,h.before,h.after]),
    [['Jan 1, 2027',23,95,15],['Jan 2, 2027',0,95,15]]);
  assert.equal(r.end.hour,1);
  assert.ok(r.latest.every(h=>h.score===15&&h.speed===25&&h.gust===25));
  for(const [change,repeats] of [[wind,true],[{b:6},false],[{b:t=>t===second?22:5},false]]){
    const t=now+12*HOUR;
    const update=P.windReview(entry,camps,build(2,t,change),t);
    assert.equal(update.state,'newer');
    assert.deepEqual(update.rows,r.rows);
    assert.equal(update.repeats,repeats);
  }
  const some=P.windReview(entry,camps,build(3,second,wind),second+HOUR/2);
  assert.equal(some.latest.length,1);
  assert.equal(some.repeats,null);
  const past=P.windReview(entry,camps,null,second+HOUR);
  assert.equal(past.state,'past');
  assert.equal(past.latest,undefined);
  assert.deepEqual(entry,copy);
});

test('partial daytime and setup limits reconstruct only the first warning window',()=>{
  const entry=early({arrival:byNoon});
  const now=issued;
  const model=build(0,now,{b:15});
  const result=P.assess(entry,camps,model,now);
  assert.equal(result.entry.flag.type,'daytime');
  const r=P.windReview(result.entry,camps,model,now);
  assert.deepEqual(r.rows.map(h=>h.hour),[12,13,14,15,16]);
  assert.equal(r.end.hour,17);
  const next=now+12*HOUR;
  assert.equal(P.windReview(result.entry,camps,build(1,next,{b:15}),next).repeats,true);
  const check=Date.parse('2027-01-01T22:30Z');
  const partial=build(2,check,{b:15});
  const first=P.assess(entry,camps,partial,check).entry;
  const warning=P.windReview(first,camps,partial,check);
  assert.deepEqual(warning.rows.map(h=>h.hour),[14,15,16]);
  assert.equal(warning.latest.length,3);
});

test('a delayed move identifies a warning at home and respects access and data problems',()=>{
  const t=issued+12*HOUR;
  const model=build(1,t,{a:26});
  const e=P.assess(start({a:11},{wait:true}),camps,model,t).entry;
  assert.equal(P.windReview(e,camps,model,t).camp.id,'a');
  const moved=camps.map(s=>s.id==='a'?{...s,lat:28}:s);
  const changed=camps.map(s=>s.id==='a'?{...s,review:'hold'}:s);
  assert.equal(P.windReview(e,changed,model,t).state,'trigger');
  assert.equal(P.windReview(e,moved,model,t).state,'paused');
  for(const broken of [null,{...model,warning:true},{...model,stale:true},build(0,t),build(1,t,{a:5})]){
    const r=P.windReview(e,camps,broken,t);
    assert.equal(r.state,'paused');
    assert.equal(r.latest,undefined);
    assert.equal(r.rows.length,2);
  }
  for(const change of [g=>g.days[0].hours.pop(),g=>g.cell='other',g=>g.days[0].hours[0].speed=null,
      g=>g.days[0].hours.push(g.days[0].hours[0])]){
    const copy=structuredClone(model);
    change(copy.bySite.a);
    assert.equal(P.windReview(e,camps,copy,t).state,'paused');
  }
});

test('unverifiable warning details preserve the saved alert without inventing times',()=>{
  const t=issued+12*HOUR,model=build(1,t,{b:25});
  const original=start();
  assert.equal(P.windReview(original,camps,model,t),null);
  const {entry}=P.assess(original,camps,model,t);
  for(const edit of [e=>delete e.checkedHours,e=>delete e.flag.detected,e=>e.flag.utc+=1,
      e=>e.flag.before--,e=>e.checkedHours[0][1]++,e=>e.flag.detected+=12*HOUR]){
    const bad=structuredClone(entry);
    edit(bad);
    assert.equal(P.windReview(bad,camps,model,t),null);
    assert.equal(P.assess(bad,camps,model,t).state,'worse');
  }
});

test('a new date can meet a different test after the first warning subsides',()=>{
  const t=issued+12*HOUR,next=t+12*HOUR;
  const first=Date.parse('2027-01-02T08:00Z');
  const day=Date.parse('2027-01-03T17:00Z');
  const entry=run(start(),1,{b:h=>h===first||h===first+HOUR?25:6}).entry;
  const copy=structuredClone(entry);
  const changed={b:h=>h>=day&&h<day+8*HOUR?15:6};
  const model=build(2,next,changed,{wind:20,gust:30,daytime:90});
  const r=P.windReview(entry,camps,model,next);
  assert.equal(r.repeats,false);
  assert.equal(r.rest.init,model.init);
  const w=r.rest.window;
  assert.equal(w.type,'daytime');
  assert.equal(w.overlap,false);
  assert.equal(w.camp.id,'b');
  assert.deepEqual(w.rows.map(row=>row.hour),[9,10,11,12,13,14,15,16]);
  assert.equal(w.before,95);
  assert.equal(w.after,50);
  assert(w.rows.every(h=>h.speed===15&&h.gust===15));
  assert.equal(P.windReview(entry,camps,build(2,next),next).rest.window,undefined);
  assert.deepEqual(entry,copy);
  assert.equal(P.assess(entry,camps,model,next).entry,entry);
});

test('a continuing pair needs a new hour and a subset of the first daytime warning is excluded',()=>{
  const t=issued+12*HOUR,next=t+12*HOUR;
  const first=Date.parse('2027-01-02T17:00Z');
  const burst=(n,speed)=>({b:h=>h>=first&&h<first+n*HOUR?speed:6});
  const entry=run(start(),1,burst(2,25)).entry;
  const inspect=(e,wind)=>P.windReview(e,camps,build(2,next,wind),next);
  assert.equal(inspect(entry,burst(2,25)).rest.window,undefined);
  const r=inspect(entry,burst(3,25));
  assert(r.repeats);
  assert(r.rest.window.overlap);
  assert.deepEqual(r.rest.window.rows.map(h=>h.hour),[10,11]);
  const full=run(start(),1,burst(8,15)).entry;
  assert.equal(full.flag.type,'daytime');
  assert.equal(inspect(full,burst(4,25)).rest.window,undefined);
});

test('elapsed and partial alerts still check the rest, with no all-clear on bad data',()=>{
  const startAt=Date.parse('2027-01-01T11:00Z'),next=Date.parse('2027-01-02T18:00Z');
  const entry=run(start(),1,{b:h=>[startAt,startAt+HOUR].includes(h)?25:6}).entry;
  const saved=structuredClone(entry);
  const later={b:h=>[next,next+HOUR].includes(h)?25:6};
  for(const now of [startAt+HOUR,startAt+2*HOUR]){
    const r=P.windReview(entry,camps,build(1,now,{b:h=>[startAt,startAt+HOUR].includes(h)?25:6}),now);
    assert.equal(r.state,now===startAt+HOUR?'trigger':'past');
    assert.equal(r.rest.window,undefined);
  }
  const now=issued+24*HOUR,model=build(2,now,later);
  const r=P.windReview(entry,camps,model,now);
  assert.equal(r.state,'past');
  assert.equal(r.latest,undefined);
  assert.deepEqual(r.rest.window.rows.map(h=>h.utc),[next,next+HOUR]);
  for(const bad of [null,{...model,warning:true},{...model,stale:true},build(0,now)]){
    const check=P.windReview(entry,camps,bad,now);
    assert.equal(check.rest,undefined);
    assert(check.restPaused);
  }
  for(const edit of [g=>g.cell='other',g=>g.days[1].hours.pop(),g=>g.days[1].hours.push(g.days[1].hours[0])]){
    const bad=structuredClone(model);
    edit(bad.bySite.b);
    assert.equal(P.windReview(entry,camps,bad,now).rest,undefined);
  }
  assert.equal(P.windReview(entry,camps.map(s=>({...s,lat:s.lat+1})),model,now).rest,undefined);
  assert.equal(P.windReview(entry,camps,model,entry.plan.reviewAt).rest,undefined);
  assert.deepEqual(entry,saved);
});

test('a warning while waiting can extend to another camp without counting pre-setup hours',()=>{
  const entry=start({a:11},{wait:true});
  const t=issued+12*HOUR,now=t+12*HOUR;
  const first=P.assess(entry,camps,build(1,t,{a:26}),t).entry;
  assert.equal(entry.plan.kind,'move');
  const startAt=Date.parse('2027-01-02T17:00Z');
  const later=P.windReview(first,camps,build(2,now,{a:11,b:h=>h<startAt+2*HOUR?25:6}),now);
  assert.equal(later.camp.id,'a');
  assert.equal(later.rest.window.camp.id,'b');
  assert(later.rest.window.rows.every(h=>h.speed===25&&h.gust===25));
  assert.deepEqual(later.rest.window.rows.map(h=>h.hour),[9,10]);
  assert.equal(later.rest.window.overlap,false);
});
