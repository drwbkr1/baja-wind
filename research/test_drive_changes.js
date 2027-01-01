'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const P=require('./planner.js'),W=require('./wind.js'),Changes=require('./drive_changes.js');

function fixture(reason,wait=false,wind=5){
  const sites=['home','away'].map((id,i)=>({id,name:id,kind:'dispersed',review:'check_local',
    fee_status:'free_reported',state:i?'BC':'BCS',lat:28+i*.1,lon:-114,coast:'Pacific'}));
  const init=Date.parse('2026-12-30T12:00:00Z'),H=3600000;
  const prefs={...W.defaults,wind};
  const first=init+(24+(wait?24:0))*H;
  function model(later){
    const start=init+(later?12:0)*H,now=start+6*H;
    const data={};
    for(const s of sites){
      const away=s.id==='away';
      const speed=Array.from({length:216},(_,i)=>{
        const t=start+i*H,{hour}=W.local(t,s.state);
        const day=Math.floor((t-first)/(24*H));
        let mph=wind+1;
        if(hour>=9&&hour<17){
          if(reason==='general'||reason==='daytime'){
            mph=wind+(away?3.6:later&&reason==='daytime'?6.4:7);
          }else if(day<3){
            mph=wind+(away?0:later&&day===0?1.999:7);
          }else if(later&&away&&reason==='worse-day')mph=wind+4.4;
        }else if(later&&away&&reason==='general')mph=wind+4;
        return mph*1.609344;
      });
      data[s.id]={lat:s.lat,lon:s.lon,km:0,speed,gust:Array(216).fill(14*1.609344),direction:Array(216).fill(0)};
    }
    return W.build({init:new Date(start).toISOString(),fetched:new Date(now).toISOString(),hours:216,data},
      sites,now,later?W.defaults:prefs);
  }
  const m=model(false),next=model(true);
  const plan=P.issue(sites,m,{origin:'home',days:wait?6:5,wait},m.fetched);
  assert.equal(plan.kind,'move');
  const a=P.assess({plan,checked:plan.init},sites,next,next.fetched);
  assert.equal(a.state,'held');
  const r=P.checkMove(a.entry,sites,next,next.fetched);
  assert(r.misses.includes(reason));
  return [plan,r];
}

test('use saved wind settings, skip pre-departure days and keep a sub-ten loss of a win',()=>{
  const [p,r]=fixture('consistency',true,7),prior=structuredClone([p,r]);
  const focus=Changes.focus(p,r);
  assert.equal(focus.reason,'consistency');
  assert.equal(focus.date,p.dates[1]);
  assert.deepEqual(focus.before,[65,100]);
  assert.equal((focus.after[1]-focus.after[0]).toFixed(1),'10.0');
  assert(focus.after[1]-focus.after[0]<10);
  assert.deepEqual([p,r],prior);
});

test('a loss over ten comes first, taking the first of tied dates',()=>{
  const [p,r]=fixture('worse-day');
  assert(r.misses.includes('consistency'));
  const value=Changes.focus(p,r);
  assert.equal(value.reason,'worse-day');
  assert.equal(value.date,p.dates[3]);
  assert.deepEqual(value.before,[95,95]);
  assert.deepEqual(value.after,[95,78]);
});

test('overall scores use the failed metric and the travel window',()=>{
  for(const key of ['general','daytime']){
    const [p,r]=fixture(key,true);
    assert.deepEqual(r.misses,[key]);
    assert.deepEqual(Changes.focus(p,r),{reason:key,date:null,
      before:[p.home[key],p.alternatives[0][key]],after:r.scores.map(v=>v[key])});
  }
});

test('never explain a partial day, warning, road-only trial, conflict or missing data',()=>{
  const original=fixture('consistency');
  for(const change of [
    (p,r)=>r.state='remaining',(p,r)=>r.review=true,(p,r)=>r.init=p.init,
    (p,r)=>r.misses=['road'],(p,r)=>r.misses=['hours'],(p,r)=>r.misses=['travel'],
    (p,r)=>r.outcome='enough',(p,r)=>delete r.shortfall,(p,r)=>delete r.daySlots,
    (p,r)=>r.daySlots[1][1].wind[10].gust=null,(p,r)=>delete r.daySlots[0][4].wind[16],
    (p,r)=>r.daySlots[1][0].date=p.dates[2],(p,r)=>r.scores[1].daytime++,
    (p,r)=>r.shortfall.days[0].saved++,(p,r)=>r.shortfall.days[1].gain++,
    p=>p.home.daily[1].date=p.dates[2],p=>delete p.prefs,p=>p.home.daily[1].general++
  ]){
    const args=structuredClone(original);
    change(...args);
    assert.equal(Changes.focus(...args),null,String(change));
  }
});
