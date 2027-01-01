'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const P=require('./planner.js'),W=require('./wind.js'),M=require('./score_margin.js'),R=require('./setup_range.js');
const Stay=require('./stay_time.js');

function fixture(a=16,b=3,prefs=W.defaults){
  const sites=['a','b'].map((id,i)=>({id,name:id,kind:'dispersed',state:i?'BCS':'BC',
    review:'check_local',lat:25+i/10,lon:-112,fee_status:'free_reported',coast:'Gulf'}));
  const fc={init:'2026-12-31T12:00:00Z',fetched:'2026-12-31T19:00:00Z',hours:216,data:{}};
  sites.forEach((s,i)=>{
    const vals=Array.from({length:216},(_,lead)=>typeof [a,b][i]==='number'?[a,b][i]:[a,b][i](lead));
    fc.data[s.id]={lat:s.lat,lon:s.lon,km:0,direction:vals.map(()=>170),
      speed:vals.map(v=>1.609344*v),gust:vals.map(()=>20)};
  });
  const model=W.build(fc,sites,Date.parse(fc.fetched),prefs);
  const plan=P.evaluate(sites,model,{origin:'a',days:5},{preview:true});
  const [x,y]=sites;
  function map(h=undefined){
    const r=P.outing(x,y,model,plan.dates,h);
    return M.outing(x,y,model,plan.dates,h,r);
  }
  return {sites,model,plan,map};
}

test('a stay can gain every hour at 80 with two averages both displayed as 80.0',()=>{
  const {sites,model,plan}=fixture(9.001,9);
  const view=p=>M.stay(p,model,Stay.compare(sites,model,p,{}));
  const r=view(plan);
  assert.deepEqual(r.counts,[[40,40],[0,40],[0,0]]);
  assert.equal(r.sensitive,75);
  assert.deepEqual(r.averages.map(v=>v.toFixed(1)),['80.0','80.0']);
  assert(r.averages[0]<80&&r.averages[1]===80);
  for(const wait of [true,2,3]){
    const delayed=P.evaluate(sites,model,{...plan.options,wait});
    const a=view(delayed),hours=(5-Number(wait))*8;
    assert.equal(a.hours,hours);
    assert.deepEqual(a.counts[1],[0,hours]);
  }
});

test('show the stricter example only if the regular gain clears the hours requirement',()=>{
  const {sites,model,plan}=fixture(11,8.6);
  const check=Stay.compare(sites,model,plan,{});
  assert.equal(M.stay(plan,model,check).sensitive,85);
  const few=fixture(11,i=>i===28?8.6:11);
  const limited=M.stay(few.plan,few.model,Stay.compare(few.sites,few.model,few.plan,{}));
  assert.deepEqual(limited.counts[1],[0,1]);
  assert.equal(limited.sensitive,null);
  for(const patch of [{warning:true},{stale:true},{status:'failed'}])
    assert.equal(M.stay(plan,{...model,...patch},check),null);
  for(const patch of [{version:1},{kind:'move'},{kind:'watch'},{options:{...plan.options,road:{}}}])
    assert.equal(M.stay({...plan,...patch},model,check),null);
  assert.equal(M.stay(plan,model,{...check,start:'stale'}),null);
  assert.equal(M.stay(plan,model,null),null);
  assert.equal(M.stay(plan,{...model,prefs:{...model.prefs,wind:10}},check),null);
});

test('both camps use the same unrounded cutoff, including a near miss displayed as 80',()=>{
  const r=fixture(9.001,9).map(12);
  assert.deepEqual(r.rows.map(v=>v.net[0]),[-3,37,0]);
  assert.deepEqual(r.miss,{hour:12,score:75,base:37,gain:-3});
  assert.deepEqual(fixture(10,8).map(9).rows.map(v=>v.net[0]),[0,40,40]);
  const custom=fixture(10,8,{wind:6,gust:15,daytime:70}).map(9);
  assert.deepEqual(custom.rows.map(v=>v.net[0]),[0,0,40]);
});

test('a stricter score can erase a gain even when a looser one preserves it',()=>{
  const r=fixture(16,8.5).map();
  assert.deepEqual(r.rows[1].net,[40,39,38,37,36,35,34,33,32]);
  assert.deepEqual(r.miss,{hour:9,score:85,base:40,gain:0});
  assert.match(M.render(r,true),/Extra time can disappear at 85/);
  assert.equal(M.render(null),'');
});

test('the first failure can be later than the first possible setup',()=>{
  // Local 9 AM at the destination is lead 28. The next hour is 82.5.
  const {model,plan}=fixture(16,i=>i===29?8.5:i===28||i>=52&&i<56?3:16);
  const away=plan.alternatives[0];
  assert.equal(away.hoursGained,6);
  const balance=R.compare(plan);
  const view=M.preview(plan,model,balance);
  assert.deepEqual(view.miss,{hour:10,score:85,base:5,gain:4});
  assert.equal(view.last,balance.cutoff??17);
  assert.equal(view.rows[1].net.at(-1),balance.low-balance.stay);
});

test('all valid waits and setup hours across two local clocks keep the original dates',()=>{
  const {sites,model}=fixture();
  for(const days of [2,3,4,5,6,7])for(let wait=0;wait<=days-2;wait++){
    const options={origin:'a',days,wait:wait<2?Boolean(wait):wait};
    const base=P.evaluate(sites,model,options);
    assert.equal(base.kind,'move');
    for(let h=9;h<=17;h++){
      const arrival={origin:'a',destination:'b',date:base.dates[wait],hour:h};
      const plan=P.evaluate(sites,model,{...options,arrival});
      const old=JSON.stringify(plan);
      const v=M.preview(plan,model,R.compare(plan));
      assert.equal(v.required,days-wait);
      for(const row of v.rows)assert.deepEqual(row.net,[8*(days-wait)+9-h]);
      assert.equal(v.miss,null);
      assert.equal(old,JSON.stringify(plan));
    }
  }
});

test('a saved record, blocked route, altered slots or mismatched totals suppress the comparison',()=>{
  const {plan,model}=fixture();
  const balance=R.compare(plan);
  assert(M.preview(plan,model,balance));
  assert.equal(M.preview({...plan,version:1},model,balance),null);
  assert.equal(M.preview(plan,model,{...balance,low:3}),null);
  plan.options.road={blocked:true};
  assert.equal(M.preview(plan,model,balance),null);
  delete plan.options.road;
  plan.alternatives[0].daily[2].slots.shift();
  assert.equal(M.preview(plan,model,balance),null);
});

test('mixed forecast issues, settings, dates, cell identity and invalid hours fail closed',()=>{
  const {model,plan,sites:[a,b]}=fixture();
  const r=P.outing(a,b,model,plan.dates,12);
  const check=m=>M.outing(a,b,model,plan.dates,12,r,m);
  for(const change of [{warning:true},{stale:true},{status:'failed'},{init:model.init-3600000},
     {prefs:{...W.defaults,wind:12}},{hour:model.hour+1},{bySite:{}}])assert.equal(check({...model,...change}),null);
  for(const edit of [g=>g.cell=model.bySite.b.cell,g=>g.days[1].hours[10].score=79.9,
     g=>g.days[2].hours.pop(),g=>g.days[3].hours[11].lead++,g=>g.days[4].date='wrong']){
    const other=structuredClone(model);
    edit(other.bySite.a);
    assert.equal(check(other),null);
  }
  assert.equal(M.outing(a,b,model,plan.dates,18,r),null);
  assert.equal(M.outing(a,b,model,plan.dates,9,r),null);
  assert.equal(M.outing(a,b,model,[plan.dates[0],plan.dates[0]],12,r),null);
});
