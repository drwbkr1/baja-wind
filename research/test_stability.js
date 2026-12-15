// Run without a private campaign, local clock, network or saved browser state.
const test=require('node:test');
const assert=require('node:assert/strict');
const R=require('./stability.js');
const D=require('./drive_study.js');
const L=require('./local_picks.js');

function simulation(speed=()=>5,state='BC',shared=false){
  const a={id:'a',name:'A',state,lat:29,lon:-114,kind:'dispersed',
    fee_status:'free_reported',review:'check_local',precision:'site',coast:'Gulf'};
  const sites=[a,{...a,id:'b',name:'B',lat:29.1}];
  const weeks=[Array.from({length:8},(_,i)=>{
    const t=Date.parse('2026-11-02T00:00:00Z')+12*i*3600000;
    const data={};
    for(const s of sites){
      const series=Array.from({length:216},(_,j)=>speed(s.id,i,12*i+j)*1.609344);
      data[s.id]={lat:shared?a.lat:s.lat,lon:s.lon,km:0,speed:series,
        gust:series.map(x=>Math.max(x,15*1.609344)),direction:series.map(()=>270)};
    }
    return {init:new Date(t).toISOString(),hours:216,data};
  })];
  return {sites,weeks,delays:[10,8,11]};
}

test('local weekend uses Friday through Sunday on every issue and keeps the Friday baseline',()=>{
  const {sites,weeks}=simulation((id,i,h)=>id==='a'?(h<128?5:17):7);
  const frames=L.weekend(weeks[0],sites);
  const comparison=L.search(frames,sites,sites[0],100);
  assert.equal(comparison.friday,'a');
  assert.deepEqual(comparison.leaders,Array(8).fill('b'));
  for(const f of frames){
    assert.deepEqual(f.dates,['Nov 6, 2026','Nov 7, 2026','Nov 8, 2026']);
    assert.equal(f.forecasts.a.hours,8);
    assert.equal(f.forecasts.b.hours,24);
  }
  weeks[0][6].data.a.gust[50]=null;
  assert.throws(()=>L.weekend(weeks[0],sites));
});

test('two camps sharing one forecast do not count as alternative weekend forecasts',()=>{
  const {sites,weeks}=simulation(undefined,'BC',true);
  const frames=L.weekend(weeks[0],sites);
  const comparison=L.search(frames,sites,sites[0],100);
  assert.equal(comparison.points.length,1);
  assert.equal(comparison.ids.length,2);
  assert.equal(comparison.leaders,undefined);
});

test('second drive is the nearest other passing trip, chosen before the next issue',()=>{
  const data=simulation(id=>id==='a'?15:5);
  for(const [id,lat,speed] of [['c',29.4,6],['d',29.2,8]]){
    data.sites.push({...data.sites[1],id,name:id,lat});
    for(const [i,run] of data.weeks[0].entries()){
      const s=i===1&&id==='d'?24:speed;
      run.data[id]={...run.data.b,lat,speed:Array(216).fill(s*1.609344)};
    }
  }
  const copy=structuredClone(data);
  const {rows}=D.run(data);
  assert.equal(rows.length,4*4*2);
  const {drives,selected}=rows[0].comparisons[0];
  assert.deepEqual(drives.map(d=>d.id),['b','c','d']);
  assert.equal(selected,'d');
  assert.equal(drives[0].update.pass,true);
  assert.equal(drives[1].update,undefined);
  assert.equal(drives[2].update.pass,false);
  assert.equal(drives[2].update.review,true);
  assert.equal(drives[2].net,21);
  assert.equal(drives[2].lost,3);
  assert.equal(drives[2].km,73);
  assert.deepEqual(data,copy);
});

test('trip tests separate passing at noon, a detour veto, and lack of any choice',()=>{
  const data=simulation(id=>id==='a'?12:8);
  const cases=D.run(data).rows[0].comparisons;
  assert.deepEqual(cases.map(c=>c.drives[0].pass),[true,true,false,true]);
  assert.deepEqual(cases.map(c=>c.drives[0].net),[21,21,21,18]);
  assert.deepEqual(cases[2].drives[0].misses,['road']);
  assert(cases.every(c=>c.selected===null));
  const {rows}=D.run(simulation(()=>8,'BC',true));
  assert(rows.every(r=>r.kind==='watch'&&r.comparisons.every(c=>!c.drives.length)));
  data.weeks[0][1].data.b.lat+=.001;
  assert.throws(()=>D.run(data),/cell mismatch/);
});

test('nearest other drive skips vetoes and keeps the original wind order in a tie',()=>{
  const tests=[1,3,2,2].map((direct,id)=>({details:{direct,id,pass:true}}));
  assert.equal(D.nearestOther(tests).id,2);
  tests[2].details.pass=false;
  assert.equal(D.nearestOther(tests).id,3);
  assert.equal(D.nearestOther(tests.slice(0,1)),null);
});

test('fresh advice can flip when home improves without triggering a review',()=>{
  const data=simulation((id,i)=>id==='a'&&!i?15:5);
  const original=structuredClone(data);
  for(const {rows:[a,b]} of R.run(data).series){
    assert.equal(a.kind,'move');
    assert.equal(a.windTest.calmer.result,'passes');
    assert.equal(a.windTest.windier.result,'passes');
    assert.equal(b.kind,'stay');
    assert.equal(b.windTest,undefined);
    assert.equal(b.detours,undefined);
    assert.deepEqual(a.detours,{directCeiling:12,limit:700,short:[false,false]});
    assert.equal(a.first.kind,'stay');
    assert.deepEqual([a.first.homeHours,a.first.updatedHomeHours],[0,24]);
    assert(a.first.originalMoveMisses.includes('hours'));
    assert.deepEqual([a.first.top,a.first.newTop],['b','a']);
    assert(a.checks.every(c=>c.state==='held'&&c.before===c.after));
    assert.equal(a.review,null);
  }
  assert.deepEqual(data,original);
});

test('a 50 km detour can preserve the original move while 100 km rules it out',()=>{
  const [a]=R.run(simulation(id=>id==='a'?12:8)).series[0].rows;
  assert.equal(a.kind,'move');
  assert.deepEqual(a.detours,{directCeiling:12,limit:100,short:[false,true]});
});

test('Daytime rank swaps independently of the recommendation',()=>{
  const data=simulation((id,i)=>id==='a'?7:i?6:8);
  const [row]=R.run(data).series[0].rows;
  assert.deepEqual([row.kind,row.first.kind],['stay','stay']);
  assert.deepEqual([row.first.top,row.first.newTop],['a','b']);
  assert.equal(row.checks[0].remaining,24);
  assert.equal(row.checks.at(-1).remaining,3);
});

test('same-cell watch is separate and the first alert survives a recovery',()=>{
  const data=simulation((id,i)=>i===2?15:5,'BCS',true);
  const {rows}=R.run(data).series[0];
  for(const row of rows){
    assert.equal(row.kind,'watch');
    assert.equal(row.review.index,2);
    assert.equal(row.review.type,'daytime');
    assert.equal(row.review.hours,8);
    assert.equal(row.review.simulated,'2026-11-03T10:00:00.000Z');
    assert.equal(row.checks[1].after,0);
    assert.equal(row.checks[2].after,row.checks[2].before);
    assert(row.checks.slice(1).every(c=>c.state==='worse'));
    assert.equal(row.checks.at(-1).remaining,2);
  }
});

test('a night warning is distinct from a daytime hour loss',()=>{
  const data=simulation((id,i,h)=>i===1&&[32,33].includes(h)?22:5);
  const [row]=R.run(data).series[0].rows;
  assert.equal(row.review.type,'consecutive');
  assert.equal(row.review.secondHour,'2026-11-03T09:00:00.000Z');
  assert.equal(row.checks[0].after,24);
  assert.equal(row.morning.simulated,'2026-11-02T16:00:00.000Z');
  assert.equal(row.morning.checks.length,3);
  assert.equal(row.morning.review,null);
});

test('morning checks follow only 00 UTC runs and compare remaining daytime hours',()=>{
  const data=simulation((id,i,h)=>i===2&&h>=40?16:5);
  const [row]=R.run(data).series[0].rows;
  assert.equal(row.review.index,2);
  assert.equal(row.morning.review.index,1);
  assert.equal(row.morning.review.init,row.review.init);
  assert.equal(row.morning.review.simulated,'2026-11-03T16:00:00.000Z');
  assert.deepEqual(row.morning.checks.map(c=>c.remaining),[24,16,8]);
});

test('an earlier check can still catch a severe interval in progress',()=>{
  const data=simulation((id,i,h)=>i===3&&[44,45].includes(h)?23:5);
  const [usual,early,later]=R.run(data).series;
  assert.equal(early.rows[0].review.index,3);
  assert.equal(usual.rows[0].review,null);
  assert.equal(later.rows[0].review,null);
});

test('fail on missing cycles, incomparable dates, changing cells or an incomplete forecast',()=>{
  const data=simulation();
  data.weeks[0].splice(3,1);
  assert.throws(()=>R.run(data));
  const changed=simulation();
  changed.weeks[0][1].data.b.lat+=0.1;
  assert.throws(()=>R.run(changed),/grid changed/);
  const gap=simulation();
  gap.weeks[0][3].data.b.speed[12]=null;
  assert.throws(()=>R.run(gap),/interruption/);
  assert.throws(()=>R.compare({dates:['a']},{dates:['b']}),/dates changed/);
});

test('catalog revision removes an origin and a move while preserving the wind review',()=>{
  const data=simulation((id,i)=>id==='a'?15:i?32:5);
  data.reviewed=structuredClone(data.sites);
  data.reviewed[1].review='hold';
  const {series}=R.run(data);
  const [a,b]=series[0].rows;
  assert.equal(a.kind,'move');
  assert.equal(a.review.index,1);
  assert.deepEqual(a.catalog,{kind:'watch',target:'a',fields:['eligibility']});
  assert.deepEqual(b.catalog,{kind:'excluded',fields:['eligibility']});
  assert.equal(series[1].rows[0].catalog,undefined);
});

const grid=require('./grid_choice.js');
test('shared grid can remove a comparison without changing the decision on common camps',()=>{
  const {sites,weeks}=simulation(id=>id==='a'?15:5);
  const land=weeks[0][0],nearest=simulation(()=>15,'BC',true).weeks[0][0];
  const data={sites,pairs:[{land,nearest}]},before=structuredClone(data);
  const {plans:[a,b]}=grid.replay(data);
  assert.deepEqual(data,before);
  assert.equal(a.all.land.kind,'move');
  assert.equal(a.all.nearest.kind,'watch');
  assert.deepEqual(a.common.land.alternatives,[]);
  assert.equal(a.common.land.kind,'watch');
  assert.equal(b.common.nearest.kind,'watch');
  assert.equal(b.all.land.kind,'stay');
});

test('changing wind alone can reverse a drive even after fixing the alternatives',()=>{
  const {sites,weeks}=simulation(id=>id==='a'?15:5);
  const land=weeks[0][0],nearest=simulation(id=>id==='a'?5:15).weeks[0][0];
  nearest.data.a.lat+=.02;
  nearest.data.b.lat+=.02;
  const data={sites,pairs:[{land,nearest}]};
  const {plans:[a,b]}=grid.replay(data);
  assert.deepEqual(a.all,a.common);
  assert.deepEqual(b.all,b.common);
  assert.deepEqual([a.common.land.kind,a.common.nearest.kind],['move','stay']);
  assert.deepEqual([b.common.land.kind,b.common.nearest.kind],['stay','move']);
  nearest.init=weeks[0][1].init;
  assert.throws(()=>grid.replay(data),/Issues differ/);
});

test('repeated local hours have distinct offsets in a clock-change warning',()=>{
  const data=simulation((id,i,h)=>i===1&&[32,33].includes(h)?22:5);
  const P=require('./planner.js');
  for(const [i,run] of data.weeks[0].entries())
    run.init=new Date(Date.parse('2026-10-31T00:00Z')+i*12*3600000).toISOString();
  const [first,second]=data.weeks[0].map(x=>R.frame(data.sites,x,10));
  const plan=R.choice(data.sites,first,'a');
  const {entry}=P.assess({plan,checked:plan.init},data.sites,second.model,second.clock);
  const details=P.windReview(entry,data.sites,second.model,second.clock);
  assert.equal(details.state,'trigger');
  assert.deepEqual(details.rows.map(h=>h.hour),[1,1]);
  assert.notEqual(details.rows[0].offset,details.rows[1].offset);
  assert.equal(details.end.hour,2);
});

test('count a repeated first warning only for the same full interval at the next opening',()=>{
  for(const [hours,result] of [[[32,33],'elapsed'],[[33,34],'partial'],[[35,36],'repeated']]){
    const sim=simulation((id,i,h)=>i>0&&hours.includes(h)?22:5);
    const [a]=R.run(sim).series[0].rows;
    assert.equal(a.review.index,1);
    assert.equal(a.review.followUp,result);
    assert.equal(a.review.localHour,hours[0]-32);
    assert.equal(Date.parse(a.review.firstHour)-Date.parse(a.review.simulated),(hours[0]-22)*3600000);
  }
  const earlier=simulation((id,i,h)=>i===1&&[35,36].includes(h)?22:5);
  assert.equal(R.run(earlier).series[0].rows[0].review.followUp,'below_trigger');
});
