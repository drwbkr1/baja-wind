// Run with node --test research/test_wind.js. Synthetic data only.
const test = require('node:test');
const assert = require('node:assert/strict');
const Wind = require('./wind.js');
const LocalMap = require('./local-map.js');
test('strong upwind contrasts require agreement on both maps in each direction',()=>{
  const site={id:'a',lat:26,lon:-111};
  const model={bySite:{a:{cell:'26.1,-111'}}};
  const profile=(lat,ray)=>({point:[lat,-111],land:true,rays:Array(16).fill(ray.repeat(10))});
  const pair={pin:profile(26,'3330'),cell:profile(26.1,'3000')};
  const other={pinCounts:Array(16).fill(90),cellCounts:Array(16).fill(30),localLand:true};
  const hour=Object.freeze({direction:360,speed:10});
  const check=(h=hour)=>Wind.directionCheck(model,site,pair,h,other);
  const expected={holds:true,directions:['NNW','N','NNE'].map(from=>({from,more:'pin'}))};
  assert.deepEqual(check(),expected);
  assert.deepEqual(check({...hour,direction:348.75}),expected);
  assert.deepEqual(check({...hour,direction:11.25}).directions.map(d=>d.from),['N','NNE','NE']);
  other.pinCounts[15]=89;
  assert.deepEqual(check().directions[0],{from:'NNW',more:null});
  assert.equal(check().holds,false);
  pair.pin.rays[15]='2'.repeat(40);
  assert.equal(check().directions[0].more,'');
  pair.cell.rays[1]='3'.repeat(40);
  pair.pin.rays[1]='0'.repeat(40);
  other.pinCounts[1]=30;
  other.cellCounts[1]=90;
  assert.deepEqual(check().directions[2],{from:'NNE',more:'model point'});
  assert.equal(check().holds,false);
  assert.equal(check({...hour,speed:0}),null);
  assert.equal(check({...hour,direction:null}),null);
  for(const [obj,key,value] of [[model,'warning',true],[model,'stale',true],[pair.pin,'land',false],
    [other,'localLand',false],[other.pinCounts,0,89],[other.pinCounts,15,121],
    [pair.cell.rays,1,'bad'],[pair.cell.point,0,26.2],[pair.pin.point,0,26.01]]){
    const saved=obj[key];obj[key]=value;
    assert.equal(check(),null);
    obj[key]=saved;
  }
  other.pinCounts[0]=40;
  pair.pin.rays[0]='1'.repeat(40);
  assert.equal(check(),null);
});
test('upwind uses the forecast source sector and only the matching point pair',()=>{
  const site={id:'a',lat:26,lon:-111};
  const model={bySite:{a:{cell:'26.1,-111'}}};
  const make=(lat,n)=>({point:[lat,-111],land:true,rays:Array(16).fill(String(n).repeat(40))});
  const pair={pin:make(26,0),cell:make(26.1,3)};
  pair.pin.rays[0]='3330'.repeat(10);
  pair.cell.rays[0]='1000'.repeat(10);
  const check=(direction,speed=10)=>Wind.upwind(model,site,pair,{direction,speed});
  for(const deg of [348.75,0,360,11.249]){
    assert.equal(check(deg).from,'N');
    assert.equal(check(deg).more,'pin');
    assert.deepEqual(check(deg).water,[.75,1/12]);
  }
  assert.equal(check(11.25).from,'NNE');
  assert.equal(check(180).more,'model point');
  const other={pinCounts:Array(16).fill(90),cellCounts:Array(16).fill(30),localLand:true};
  const compare=direction=>Wind.upwind(model,site,pair,{direction,speed:10},other);
  assert.equal(compare(0).changed,false);
  assert.equal(compare(180).changed,true);
  other.pinCounts[0]=89;
  assert.equal(compare(0).changed,true);
  other.pinCounts[0]=121;
  assert.equal(compare(0).local,null);
  assert.equal(compare(0).changed,false);
  pair.pin.rays[0]='3330'.repeat(9)+'3320';
  assert.equal(check(0).more,'');
  for(const d of [-1,361,null,undefined,NaN,Infinity])assert.equal(check(d),null);
  for(const v of [0,null,NaN,-1])assert.equal(check(0,v),null);
  for(const issue of ['stale','warning']){
    model[issue]=true;
    assert.equal(check(0),null);
    delete model[issue];
  }
  pair.pin.point[1]=-110;
  assert.equal(check(0),null);
  pair.pin.point[1]=-111;
  model.bySite.a.cell='26.101,-111';
  assert.equal(check(0),null);
  model.bySite.a.cell='26.1,-111';
  pair.cell.rays[0]='4'.repeat(40);
  assert.equal(check(0),null);
});
test('local road information distinguishes a mapped track, a road and a gap at either zoom',()=>{
  const line=(kind,x,y,u,v)=>[kind,'',[[x,y],[u,v]]];
  const track=line('track',-380,-100,500,-100);
  const coast=line('shore',-2000,1,2000,1);
  const missed=line('paved',1,251,1,500);
  assert.equal(LocalMap.coverage([]),'none');
  assert.equal(LocalMap.coverage([coast,missed]),'none');
  assert.equal(LocalMap.coverage([coast,missed,track]),'track');
  for(const kind of ['paved','unpaved','unknown']){
    const tangent=line(kind,-900,250,600,250);
    assert.equal(LocalMap.coverage([track,tangent]),'road');
    assert.equal(LocalMap.coverage([tangent,track]),'road');
    assert.equal(LocalMap.coverage([line(kind,150,200,160,200)]),'road');
    assert.equal(LocalMap.coverage([line(kind,151,200,160,200)]),'none');
    assert.equal(LocalMap.coverage([line(kind,0,0,0,0)]),'none');
  }
});
test('the same forecast expires on each Baja clock even if the device is elsewhere',()=>{
  const cutoff=Date.parse('2026-12-16T12:00:00Z');
  assert.equal(Wind.localCutoff(cutoff,'BC'),'Dec 16 at 4 AM BC');
  assert.equal(Wind.localCutoff(cutoff,'BCS'),'Dec 16 at 5 AM BCS');
  assert.equal(Wind.localCutoff(cutoff),'Dec 16 at 4 AM BC / 5 AM BCS');
  assert.equal(Wind.localCutoff(Date.parse('2027-01-01T00:00:00Z')),'Dec 31 at 4 PM BC / 5 PM BCS');
  assert.equal(Wind.localCutoff(Date.parse('2026-07-01T00:00:00Z')),'Jun 30 at 5 PM BC & BCS');
  assert.equal(Wind.localCutoff(Date.parse('2026-11-01T12:00:00Z'),'BC'),'Nov 1 at 4 AM BC');
});
test('fixed mph shading and missing cells',()=>{
  assert.equal(Wind.heat(null),null);
  assert.equal(Wind.heat(NaN),null);
  assert.equal(Wind.heat(0),Wind.heat(4.9));
  assert.equal(Wind.heat(30),Wind.heat(58));
  assert.equal(new Set([0,5,10,15,20,25,30].map(Wind.heat)).size,7);
});
test('hourly table keeps repeated local hours and bearings in forecast order',()=>{
  const table=Wind.hourly([
    {hour:1,offset:'GMT-7',score:79.89,direction:90,speed:5,gust:30},
    {hour:1,offset:'GMT-8',score:null,direction:null,speed:null,gust:null}]);
  assert.match(table,/1 AM<br>GMT-7.*1 AM<br>GMT-8/);
  assert.match(table,/Score.*&lt;80.*From.*rotate\(90deg\).*Wind.*5\.0.*Gust.*30\.0/);
  assert.equal(table.match(/background:#/g).length,9); // two values and seven legend swatches
  assert.doesNotMatch(table,/null|NaN|undefined/);
});
test('forecast steps follow UTC lead, including both changes in spacing',()=>{
  for(const h of [null,undefined,NaN,1.2,-1])assert.equal(Wind.modelStep(h),null);
  for(const [lead,hours,between] of [[0,1,false],[90,1,false],[91,3,true],[92,3,true],
    [93,3,false],[144,3,false],[145,6,true],[147,6,true],[150,6,false],[215,6,true]]){
    assert.deepEqual(Wind.modelStep(lead),{hours,between});
  }
  const h={hour:1,lead:143,offset:'GMT-7',speed:1,direction:0,gust:3,score:100};
  const table=Wind.hourly([h,{...h,lead:144,offset:'GMT-8'}]);
  assert.match(table,/aria-label="1 AM GMT-7, interpolated">≈1 AM/);
  assert.match(table,/data-hour="1">1 AM<br>GMT-8/);
  assert.doesNotMatch(Wind.hourly([{...h,lead:90}]),/≈/);
});
test('linear sensitivity preserves the supplied steps and handles opposing winds',()=>{
  const {linear}=require('./step_study.js');
  const g={speed:Array(216).fill(10),gust:Array(216).fill(2),direction:Array(216).fill(0)};
  g.gust[90]=21;g.gust[93]=33;
  g.direction[144]=180;g.direction[150]=0;
  g.direction[156]=350;g.direction[162]=10;
  const alt=linear(g,true);
  assert.deepEqual(alt.gust.slice(90,94),[21,25,29,33]);
  assert.equal(alt.gust[211],2);
  assert.ok(alt.speed[147]<1e-12&&alt.speed[159]>9.8);
  assert.deepEqual(linear(g,false).speed,g.speed);
  assert.equal(g.gust[91],2);
  assert.equal(g.speed[147],10);
});
const HOUR = 3600000;
const sites = [
  {id:'north',name:'A',state:'BC'},
  {id:'south',name:'B',state:'BCS'},
  {id:'nearby',name:'C',state:'BCS'},
  {id:'opt-out',name:'D',state:'BC'}
];

function example(date='2026-12-14') {
  const init = date+'T12:00:00Z';
  const fetched = date+'T22:24:00Z';
  const values = Array.from({length:216},(_,i)=>i*1.609344);
  const cell = {lat:25,lon:-112,km:3.1,speed:values,gust:values.map(x=>2*x),direction:values.map(()=>315)};
  return {init,fetched,hours:216,data:{north:{...cell,lat:31},south:cell,nearby:cell}};
}
const atCapture = fc => Wind.build(fc,sites,Date.parse(fc.fetched));

test('a low day needs eight unrounded scores below 80, with the first daytime gust maximum',()=>{
  const fc=example(),s=sites[1],grid=fc.data[s.id],clock=Date.parse(fc.fetched);
  const start=Wind.build(fc,sites,clock).bySite[s.id].days[1].hours[0].lead;
  grid.speed.fill(0);grid.gust.fill(0);
  for(let i=9;i<=16;i++)grid.speed[start+i]=9.01*1.609344;
  grid.gust[start+7]=60*1.609344;
  grid.gust[start+12]=grid.gust[start+15]=25*1.609344;
  const get=profile=>Wind.build(fc,sites,clock,profile);
  const check=(model=get(),day=1,n=5)=>Wind.lowDays(model,s,day,n);
  const low=check();
  assert.equal(low.length,1);
  assert.equal(low[0].offset,1);
  assert.equal(low[0].peak.hour,12);
  assert.equal(low[0].peak.utc,Date.parse(fc.init)+(start+12)*3600000);
  assert.equal(Wind.num(get().bySite[s.id].days[1].hours[9].score),80);
  assert.deepEqual(check(get({wind:6})),[]);
  assert.deepEqual(check(get(),2,3),[]);
  assert.deepEqual(check(get(),1,1),[]);
  grid.speed[start+16]=9*1.609344;
  assert.equal(get().bySite[s.id].days[1].hours[16].score,80);
  assert.deepEqual(check(),[]);
});
test('multi-day notes follow calendar changes and withhold incomplete or stale coverage',()=>{
  const fc=example('2026-10-30'),s=sites[0],model=atCapture(fc);
  const check=(m=model)=>Wind.lowDays(m,s,1,5);
  assert.equal(model.bySite[s.id].days[2].hours.length,25);
  assert.deepEqual(check().map(r=>r.offset),[1,2,3,4,5]);
  assert.deepEqual(Wind.lowDays(model,s,3,2).map(r=>r.offset),[3,4]);
  assert.deepEqual(check({...model,status:'due'}).map(r=>r.offset),[1,2,3,4,5]);
  for(const patch of [{stale:true},{warning:true},{status:'conflict'},{bySite:{}}])
    assert.deepEqual(check({...model,...patch}),[]);
  const day=model.bySite[s.id].days[5],h=day.hours[10];
  for(const key of ['score','utc','speed','gust','date','lead']){
    const original=h[key];h[key]=null;
    assert.deepEqual(check(),[]);
    h[key]=original;
  }
  day.hours.pop();
  assert.deepEqual(check(),[]);
});

test('forecast links need another eligible camp in the current results, not just an equal score',()=>{
  const camps=sites.map(s=>({...s,kind:'dispersed',review:'check_local',precision:'site'}));
  const [other,selected,peer,missing]=camps;
  const fc=example(),model=Wind.build(fc,camps,Date.parse(fc.fetched));
  const links=(s=selected,rows=camps,m=model)=>Wind.sharedCamps(s,rows,m,1,'daytime',5);
  assert.deepEqual(links(),[peer]);
  assert.deepEqual(links(peer),[selected]);
  assert.deepEqual(links(missing),[]);
  assert.deepEqual(links(other),[]);
  assert.deepEqual(links(selected,[selected]),[]);
  assert.deepEqual(links(selected,camps,{...model,warning:true}),[]);
  assert.deepEqual(links(selected,camps,{...model,stale:true}),[]);
  peer.review='hold';
  assert.deepEqual(links(),[]);
  peer.review='check_local';
  peer.kind='parking';
  assert.deepEqual(links(),[]);
});

test('compare only complete and identical hours of the selected stay at the same point',()=>{
  const camps=sites.slice(1,3).map(s=>({...s,kind:'dispersed',review:'check_local'}));
  const fc=example(),model=Wind.build(fc,camps,Date.parse(fc.fetched));
  const links=(n=1)=>Wind.sharedCamps(camps[0],camps,model,1,'general',n);
  const grid=model.bySite.nearby,hour=grid.days[2].hours[5];
  assert.deepEqual(links(7),[camps[1]]);
  for(const key of ['speed','gust','direction','utc']){
    const original=hour[key];
    hour[key]++;
    assert.deepEqual(links(2),[]);
    assert.deepEqual(links(),[camps[1]]);
    hour[key]=original;
  }
  grid.cell='a different point';
  assert.deepEqual(links(),[]);
  grid.cell=model.bySite.south.cell;
  grid.days[1].hours[0].score=null;
  assert.deepEqual(links(),[]);
});

function twoPins(){
  const [a,b]=sites.slice(1,3).map((s,i)=>({...s,lat:25+i/100,lon:-112,kind:'dispersed',review:'check_local'}));
  const fc=example(),model=Wind.build(fc,[a,b],Date.parse(fc.fetched));
  const profile=(s,n)=>({point:[s.lat,s.lon],land:true,rays:Array(16).fill(String(n).repeat(40))});
  const cell=profile(a,2);
  const local=n=>({localLand:true,pinCounts:Array(16).fill(n),cellCounts:Array(16).fill(60)});
  const layers={upwind:{south:{pin:profile(a,3),cell},nearby:{pin:profile(b,0),cell}},
    upwindPair:{south:local(90),nearby:local(30)}};
  const compare=(day=1,length=1)=>Wind.peerShore(a,b,model,day,length,layers);
  return {a,b,model,layers,compare};
}
test('compare the two pins over the selected dates, requiring the same side on both maps',()=>{
  const {a,b,model,layers,compare}=twoPins();
  const stats={first:8,both:8,disagree:0,used:8,total:8,between:0};
  assert.deepEqual(compare(),stats);
  assert.deepEqual(Wind.peerShore(b,a,model,1,1,layers),stats);
  assert.equal(compare(1,5).both,40);
  assert.ok(compare(1,5).between>0);
  // All NW. Remove the first km contrast and leave a strong one over 10 km.
  layers.upwind.south.pin.rays[14]='0000'+'3'.repeat(36);
  assert.deepEqual(compare(),{...stats,first:0});
  layers.upwindPair.south.pinCounts[14]=89;
  assert.deepEqual(compare(),{...stats,first:0,both:0,disagree:8});
  layers.upwindPair.south.pinCounts[14]=30;
  layers.upwindPair.nearby.pinCounts[14]=90;
  assert.equal(compare().both,0);
  assert.equal(compare().disagree,8);
});
test('inspect a specific source hour in both pin orders, at each distance',()=>{
  const {a,b,model,layers}=twoPins();
  const inspect=(left=a,right=b)=>Wind.peerProfile(left,right,model,2,3,layers);
  const {stats,contrasts}=inspect();
  assert.equal(stats.used,24);
  assert.equal(contrasts.length,48);
  for(const [i,c] of contrasts.entries()){
    assert.equal(c.km,i%2?10:1);
    assert.equal(c.offset,2+Math.floor(i/16));
    assert.equal(c.hour,9+Math.floor(i/2)%8);
    assert.equal(c.utc,model.bySite[a.id].days[c.offset].hours[c.hour].utc);
    assert.deepEqual(c.water,[1,0]);
    assert.deepEqual(c.osm,i%2?[.75,.25]:null);
    assert.deepEqual(c.turns,[{from:'WNW',side:1},{from:'NNW',side:1}]);
  }
  const swapped=inspect(b,a).contrasts[1];
  assert.deepEqual(swapped.water,[0,1]);
  assert.equal(swapped.side,-1);
  assert.deepEqual(swapped.turns.map(t=>t.side),[-1,-1]);
  const pin=layers.upwind.south.pin,other=layers.upwind.nearby.pin;
  pin.rays[13]='0'.repeat(40);other.rays[13]='3'.repeat(40);
  pin.rays[15]='2'.repeat(40);
  layers.upwindPair.south.pinCounts[15]=72;
  assert.deepEqual(inspect().contrasts[0].turns.map(t=>t.side),[-1,0]);
  assert.deepEqual(inspect().contrasts[1].turns.map(t=>t.side),[null,0]);
  pin.rays[13]='bad';
  assert.equal(inspect().contrasts[0].turns,null);
  assert.equal(inspect().stats.both,24);
  for(const s of [a,b]){
    const hs=model.bySite[s.id].days[2].hours;
    hs[9].speed=0;
    hs[10].direction=360;
  }
  const next=inspect().contrasts[0];
  assert.equal(next.hour,10);
  assert.equal(next.from,'N');
  assert.deepEqual(next.turns.map(t=>t.from),['NNW','NNE']);
  assert.equal(inspect().stats.used,23);
});
test('no hourly comparison for a mismatch, a calm day or a failed update',()=>{
  const {a,b,model,layers}=twoPins();
  const view=()=>Wind.peerProfile(a,b,model,1,1,layers);
  for(const flag of ['stale','warning']){
    model[flag]=true;assert.equal(view(),null);delete model[flag];
  }
  const hour=model.bySite[b.id].days[1].hours[22];
  hour.gust+=1;assert.equal(view(),null);hour.gust-=1;
  for(const s of [a,b])for(const h of model.bySite[s.id].days[1].hours)h.speed=0;
  assert.equal(view(),null);
});
test('skip calm hours and suppress geographic evidence with unreliable inputs',()=>{
  const {a,b,model,layers,compare}=twoPins();
  for(const s of [a,b]){
    const hours=model.bySite[s.id].days[1].hours;
    hours[9].speed=0;
  }
  assert.equal(compare().used,7);
  for(const s of [a,b])for(const h of model.bySite[s.id].days[1].hours)h.speed=0;
  assert.equal(compare(),null);
  assert.equal(compare(2).used,8);
  assert.equal(compare(0),null);
  assert.equal(compare(7,2),null);
  for(const [obj,key,value] of [[model,'warning',true],[model,'stale',true],[a,'lat',28],
    [layers.upwind.south.pin,'land',false],[layers.upwindPair.nearby,'localLand',false],
    [layers.upwind,'south',null],[layers,'upwindPair',null],
    [layers.upwindPair.nearby.pinCounts,14,121],[layers.upwind.nearby.pin.rays,14,'bad'],
    [model.bySite.nearby.days[2].hours[2],'gust',44],[model.bySite.nearby,'cell','changed']]){
    const original=obj[key];obj[key]=value;
    assert.equal(compare(2),null);obj[key]=original;
  }
});

function campSeries() {
  const fc=example();
  const g=fc.data.north;
  g.speed=Array(216).fill(0);g.gust=Array(216).fill(0);
  return {fc,g};
}
function pairedForecasts(date='2026-12-14'){
  const prev=example(date),latest=example(date);
  prev.init=date+'T00:00:00Z';
  prev.fetched=date+'T06:30:00Z';
  latest.fetched=date+'T20:05:00Z';
  for(const run of [prev,latest])for(const g of Object.values(run.data)){
    g.gust.fill(0);g.speed.fill(0);
  }
  return [latest,prev];
}
test('compare the same daytime hours only, two complete scores and earliest longest tie',()=>{
  const [a,b]=pairedForecasts();
  const first=29; // Tomorrow at 9 AM in northern Baja.
  b.data.north.speed[first+12]=9.01*1.609344;
  b.data.north.speed[first+15]=13*1.609344;
  b.data.north.speed[first+18]=11*1.609344;
  const c=Wind.dayAgreement(atCapture(a),atCapture(b),sites[0],1);
  assert.deepEqual(c.current,{start:9,end:17});
  assert.deepEqual(c.shared,{start:10,end:12});
  assert.equal(Wind.hourLabel(c.rows[0].before),'&lt;80');
  assert.equal(c.rows[0].utc,Date.parse('2026-12-15T17:00Z'));
  assert.equal(c.rows.length,8);
  const d=Wind.dayAgreement(atCapture(a),atCapture(b),sites[1],1);
  assert.equal(d.rows[0].utc,c.rows[0].utc-HOUR);
  for(const h of [10,13])a.data.north.speed[first+h-9]=15*1.609344;
  const next=Wind.dayAgreement(atCapture(a),atCapture(b),sites[0],1);
  assert.equal(next.shared,null);
  assert.deepEqual(next.current,{start:14,end:17});
});
test('apply current settings to both runs and exclude an hour already underway',()=>{
  const [a,b]=pairedForecasts();
  b.data.north.speed.fill(9.01*1.609344);
  const old=atCapture(b);
  const actual=t=>Wind.dayAgreement(Wind.build(a,sites,Date.parse(a.init)+t*HOUR,
    {wind:7,gust:15,daytime:75}),old,sites[0],0);
  assert.equal(Wind.dayAgreement(atCapture(a),old,sites[0],0).shared,null);
  assert.deepEqual(actual(8.5).shared,{start:13,end:17});
  assert.deepEqual(actual(10.5).shared,{start:15,end:17});
  assert.equal(actual(11),null);
});
test('retain the seventh date and local daytime after the spring and fall clock changes',()=>{
  for(const date of ['2026-12-31','2026-03-07','2026-10-31']){
    const [a,b]=pairedForecasts(date);
    for(const offset of [1,7]){
      const c=Wind.dayAgreement(atCapture(a),atCapture(b),sites[0],offset);
      assert.deepEqual(c.shared,{start:9,end:17});
      assert.equal(Wind.local(c.rows[0].utc,'BC').hour,9);
    }
  }
});
test('suppress agreement across a missing run, clock or grid changes and damaged samples',()=>{
  const [a,b]=pairedForecasts();
  const x=atCapture(a),prev=atCapture(b);
  const check=(y,m=x)=>Wind.dayAgreement(m,y,sites[0],1);
  assert.equal(check(null),null);
  for(const change of [m=>m.init-=12*HOUR,m=>m.fetched=x.fetched,m=>m.status='invalid',
      m=>m.stale=true,m=>m.warning=true,m=>m.bySite.north.cell='other',
      m=>m.bySite.north.days[2].hours[9].utc+=HOUR,m=>m.bySite.north.days[2].hours[10].speed=null,
      m=>m.bySite.north.days[2].hours[10].gust=-1,m=>m.bySite.north.days[2].hours[10].direction=null]){
    const altered=structuredClone(prev);
    change(altered);assert.equal(check(altered),null);
  }
  assert.equal(check(prev,{...x,status:'superseded'}),null);
  assert.equal(check(prev,{...x,warning:true}),null);
  assert.equal(check(prev,{...x,stale:true}),null);
});
test('current camp keeps the current local hour and does not join evenings to mornings',()=>{
  const {fc,g}=campSeries();
  // In BC these lead hours are today at 1, 2 and 4 PM, then tomorrow at 9 AM.
  for(const i of [9,10,12,29])g.speed[i]=10*1.609344;
  let w=Wind.campWindow(atCapture(fc),'north');
  assert.equal(w.rows.length,6);
  assert.deepEqual(w.rows[0].hours.map(h=>h.hour),[14,15,16]);
  assert.equal(w.dip,undefined);
  assert.equal(w.isolated,true);
  g.gust[11]=39*1.609344;
  w=Wind.campWindow(atCapture(fc),'north');
  assert.deepEqual([w.dip.offset,w.dip.start,w.dip.end,Math.round(w.dip.peak)],[0,14,17,39]);
  assert.deepEqual([w.calmer.offset,w.calmer.start,w.calmer.end],[1,10,17]);
  const later=Wind.build(fc,sites,Date.parse(fc.init)+13*HOUR);
  w=Wind.campWindow(later,'north');
  assert.equal(w.rows[0].offset,1);
  assert.equal(w.dip,undefined);
});
test('first dip and next calmer interval use exact scores, preferences and five future dates',()=>{
  const {fc,g}=campSeries();
  // A pair at exactly 80 qualifies as calmer. An unrounded 79.95 does not.
  for(const i of [29,30,33,34])g.gust[i]=35*1.609344;
  for(const i of [31,32,35,36,149,150])g.gust[i]=35.05*1.609344;
  let w=Wind.campWindow(atCapture(fc),'north');
  assert.deepEqual([w.dip.offset,w.dip.start,w.dip.end],[1,11,13]);
  assert.deepEqual([w.calmer.offset,w.calmer.start,w.calmer.end],[1,13,15]);
  const custom=Wind.build(fc,sites,Date.parse(fc.fetched),{wind:5,gust:30,daytime:75});
  assert.equal(Wind.campWindow(custom,'north').dip,undefined);
  g.gust.fill(0,29,37);
  assert.equal(Wind.campWindow(atCapture(fc),'north').dip,undefined);
  g.gust[125]=g.gust[126]=40*1.609344;
  w=Wind.campWindow(atCapture(fc),'north');
  assert.equal(w.dip.offset,5);
});
test('no live current-camp summary when coverage or time is suspect',()=>{
  const {fc,g}=campSeries();
  assert.equal(Wind.campWindow(atCapture(fc),'opt-out'),null);
  assert.equal(Wind.campWindow(atCapture({...fc,failed:true}),'north'),null);
  for(const age of [0,24,300]){
    const model=Wind.build(fc,sites,Date.parse(fc.init)+age*HOUR);
    assert.equal(Wind.campWindow(model,'north'),null);
  }
  const broken=atCapture(fc);
  broken.bySite.north.days[0].hours.shift();
  assert.equal(Wind.campWindow(broken,'north'),null);
  g.gust[12]=null;
  assert.equal(Wind.campWindow(atCapture(fc),'north'),null);
  g.gust[12]=0;g.speed[29]=null;
  assert.equal(Wind.campWindow(atCapture(fc),'north'),null);
  g.speed.pop();
  assert.equal(Wind.campWindow(atCapture(fc),'north'),null);
});
test('daytime rows respect both Baja clocks, year boundaries and daylight changes',()=>{
  for(const date of ['2026-03-07','2026-10-31','2026-12-31']){
    const fc=example(date),m=atCapture(fc);
    const n=Wind.campWindow(m,'north'),s=Wind.campWindow(m,'south');
    assert.equal(n.rows[1].hours.length,8);
    assert.equal(s.rows[1].hours.length,8);
    assert.equal(n.rows[1].hours[0].hour,9);
    assert.equal(s.rows[1].hours[0].hour,9);
    if(date==='2026-12-31'){
      assert.equal(n.rows[1].day.date,'Jan 1, 2027');
      assert.equal(n.rows[0].hours.length,3);
      assert.equal(s.rows[0].hours.length,2);
    }
  }
});

test('remainder and seven local days use site time, with separate daytime statistics',()=>{
  const model = atCapture(example());
  assert.equal(model.warning,false);
  for(const [id,first] of [['north',14],['south',15]]) {
    const days = model.bySite[id].days;
    assert.equal(days.length,8);
    assert.equal(days[0].hours.length,24-first);
    assert.equal(days[0].hours[0].hour,first);
    assert.equal(days[0].hours[0].lead,10);
    assert.equal(Wind.num(days[0].peak),2*(10+23-first));
    assert.equal(days[7].date,'Dec 21, 2026');
    for(const [i,day] of days.slice(1).entries()){
      assert.equal(day.hours.length,24);
      const morning = 10+24-first+9+24*i;
      assert.ok(Math.abs(day.mean-(morning+3.5))<1e-9);
      assert.equal(Wind.num(day.peak),2*(morning+7));
      assert.equal(day.hours[9].lead,morning);
    }
  }
});

test('shared grids, missing sites and wind direction',()=>{
  const m = atCapture(example());
  assert.deepEqual(m.bySite.south.shares,['B','C']);
  assert.deepEqual(m.bySite.north.shares,['A']);
  assert.equal(m.bySite['opt-out'],undefined);
  assert.deepEqual([0,22,90,180,270,315,359,360,null].map(Wind.direction),
    ['N','NNE','E','S','W','NW','N','N','—']);
  assert.equal(Wind.build(null,sites).warning,true);
});

test('BC daylight saving transitions preserve elapsed hours and distinct offsets',()=>{
  for(const [date,n] of [['2026-03-07',23],['2026-10-31',25]]) {
    const {north,south} = atCapture(example(date)).bySite;
    const hours = north.days[1].hours;
    assert.equal(hours.length,n);
    assert.equal(south.days[1].hours.length,24);
    assert.equal(new Set(hours.map(h=>h.hour+h.offset)).size,n);
    assert.equal(new Set(hours.map(h=>h.utc)).size,n);
    assert.equal(north.days[7].hours.length,24);
  }
});

test('fresh window rolls at local midnight and old snapshots retain actual dates',()=>{
  const fc = example('2026-12-31');
  const init = Date.parse(fc.init);
  const m = Wind.build(fc,sites,init+19*HOUR);
  assert.equal(m.bySite.north.days[0].hours.length,1);
  assert.equal(m.bySite.south.days[0].date,'Jan 1, 2027');
  assert.equal(m.bySite.north.days[7].date,'Jan 7, 2027');
  assert.equal(m.bySite.south.days[7].date,'Jan 8, 2027');
  assert.match(atCapture({...fc,failed:true}).message,/Refresh failed/);
  for(const [age,status] of [[-1,/Check device time/],[24,/Old forecast/],[220,/Expired forecast/]]) {
    const old = Wind.build(fc,sites,init+age*HOUR);
    assert.ok(old.warning && old.stale);
    assert.match(old.message,status);
    assert.equal(old.bySite.south.days[0].date,'Dec 31, 2026');
  }
});

test('a later download never resets the run age or the next full-run check',()=>{
  for(const utc of [0,12]){
    const init=Date.UTC(2026,11,31,utc);
    const fc={...example(),init:new Date(init).toISOString(),fetched:new Date(init+17*HOUR).toISOString()};
    const next=init+18*HOUR,pause=init+24*HOUR;
    for(const [clock,status,age,warning] of [[next-1,'current',17,false],[next,'due',18,false],
        [pause-1,'due',23,false],[pause,'old',24,true],[init+216*HOUR-1,'old',215,true],
        [init+216*HOUR,'expired',216,true]]){
      const m=Wind.freshness(fc,clock);
      assert.deepEqual([m.status,m.age,m.warning,m.next,m.pause],[status,age,warning,next,pause]);
    }
    const late=Wind.build({...fc,fetched:new Date(pause-1000).toISOString()},sites,pause);
    assert.equal(late.status,'old');
    assert.equal(late.bySite.north.days[0].hours[0].lead,23);
  }
});

test('a device time correction can restore the forecast within one clock hour',()=>{
  const fc=example(),saved=Date.parse(fc.fetched);
  const early=Wind.freshness(fc,saved-300001),ok=Wind.freshness(fc,saved-300000);
  assert.equal(early.hour,ok.hour);
  assert.equal(early.status,'clock');
  assert.equal(early.age,null);
  assert.equal(ok.status,'current');
  assert.equal(ok.warning,false);
});

test('reject missing, truncated or contradictory run metadata before building a calendar',()=>{
  const fc=example();
  assert.equal(Wind.build(null,sites).status,'missing');
  for(const changed of [{init:'2026-12-14T12:00:00'},{init:'2026-12-14T12:01:00Z'},
      {fetched:0},{fetched:'2026-12-14T11:59:59Z'},{fetched:'2026-12-15T12:00:00Z'},
      {init:'2026-02-30T00:00:00Z',fetched:'2026-03-02T10:00:00Z'},{hours:215},{data:null},{data:{}}]){
    const m=Wind.build({...fc,...changed},sites,Date.parse(fc.fetched));
    assert.equal(m.status,'invalid');
    assert.equal(m.warning,true);
    assert.deepEqual(m.bySite,{});
  }
});

test('an incomplete site series cannot break the rest of the offline atlas',()=>{
  for(const damage of [{speed:null},{gust:[0]},{direction:undefined}]){
    const fc=example();
    Object.assign(fc.data.north,damage);
    const model=atCapture(fc);
    assert.equal(model.bySite.north,undefined);
    assert.equal(model.bySite.south.days.length,8);
    assert.equal(model.warning,false);
  }
});

test('the partial date never hides a pause or describes historical hours as today',()=>{
  const fc=example(),init=Date.parse(fc.init);
  for(const [status,age] of [['failed',18],['clock',9],['old',24],['expired',216]]){
    const m=Wind.build({...fc,failed:status==='failed'},sites,init+age*HOUR);
    assert.equal(m.status,status);
    for(const day of [0,1,7]){
      const result=Wind.shortlist(sites,m,day,'daytime');
      assert.match(result.reason,/paused/);
      assert.doesNotMatch(result.reason,/today/i);
      assert.deepEqual(result.picks,[]);
    }
  }
});

function calm(date) {
  const fc=example(date);
  for(const cell of Object.values(fc.data)){
    cell.speed.fill(0);
    cell.gust.fill(0);
  }
  return fc;
}
function setMph(cell,lead,wind,gust) {
  cell.speed[lead]=wind*1.609344;
  cell.gust[lead]=gust*1.609344;
}
const close=(actual,expected)=>assert.ok(Number.isFinite(actual)&&Math.abs(actual-expected)<1e-9,
  `expected ${expected}, got ${actual}`);

test('calm full days score 100, while the remainder has no daily scores',()=>{
  const [today,day]=atCapture(calm()).bySite.south.days;
  assert.equal(today.comfort.general,null);
  assert.equal(today.comfort.daytime,null);
  assert.equal(today.hours[0].score,100);
  assert.equal(day.comfort.general,100);
  assert.equal(day.comfort.daytime,100);
  assert.equal(day.comfort.comfortable,8);
});

test('separate wind and gust caps, unrounded comfort cutoff and shared grid scores',()=>{
  const fc=calm(), cell=fc.data.south;
  const midnight=atCapture(fc).bySite.south.days[1].hours[0].lead;
  for(const [hour,wind,gust] of [[8,10,15],[9,9,15],[10,9.04,15],[11,0,60],[16,22,25],[17,60,80]])
    setMph(cell,midnight+hour,wind,gust);
  const {south,nearby}=atCapture(fc).bySite;
  const {hours,comfort}=south.days[1];
  for(const [hour,score] of [[8,75],[9,80],[10,79.8],[11,75],[16,15],[17,0]])close(hours[hour].score,score);
  assert.equal(comfort.comfortable,5);
  assert.deepEqual(comfort.longest,{start:12,end:16});
  close(comfort.daytime,649.8/8);
  close(comfort.other,1475/16);
  close(comfort.general,.75*649.8/8+.25*1475/16);
  assert.deepEqual(comfort,nearby.days[1].comfort);
});

test('tuning thresholds and daytime weight recomputes the same forecast',()=>{
  const fc=calm(), cell=fc.data.south;
  const start=atCapture(fc).bySite.south.days[1].hours[9].lead;
  for(let i=0;i<8;i++)setMph(cell,start+i,10,20);
  const tuned=Wind.build(fc,sites,Date.parse(fc.fetched),{wind:8,gust:18,daytime:60});
  const c=tuned.bySite.south.days[1].comfort;
  close(c.daytime,88);
  close(c.general,92.8);
  close(atCapture(fc).bySite.south.days[1].comfort.general,77.5);
});

test('missing wind or gust never counts as calm, even outside daytime',()=>{
  for(const [hour,field] of [[9,'speed'],[16,'gust'],[17,'speed'],[23,'gust']]){
    const fc=calm();
    fc.data.south[field][atCapture(fc).bySite.south.days[1].hours[hour].lead]=null;
    const {hours,comfort}=atCapture(fc).bySite.south.days[1];
    assert.equal(hours[hour].score,null);
    assert.equal(comfort.general,null);
    assert.equal(comfort.daytime,hour<17?null:100);
    assert.equal(comfort.comfortable,hour<17?null:8);
  }
});

test('clock changes keep eight daytime samples and weight every other elapsed hour',()=>{
  for(const [date,n] of [['2026-03-07',15],['2026-10-31',17]]){
    const fc=calm(date), hours=atCapture(fc).bySite.north.days[1].hours;
    setMph(fc.data.north,hours.find(h=>h.hour===9).lead,10,15);
    setMph(fc.data.north,hours.at(-1).lead,60,80);
    const c=atCapture(fc).bySite.north.days[1].comfort;
    close(c.daytime,100-25/8);
    close(c.other,100-100/n);
    close(c.general,.75*(100-25/8)+.25*(100-100/n));
  }
});

test('scores respond monotonically and malformed stored settings fall back to defaults',()=>{
  assert.deepEqual(Wind.settings(null),Wind.defaults);
  assert.deepEqual(Wind.settings({wind:0,gust:100,daytime:87}),Wind.defaults);
  assert.deepEqual(Wind.settings({wind:6,gust:'12',daytime:90}),{wind:6,gust:15,daytime:90});
  for(let speed=0;speed<=30;speed++){
    for(let gust=0;gust<=50;gust++){
      const score=Wind.scoreHour({speed,gust});
      assert.ok(score>=0&&score<=100);
      assert.ok(Wind.scoreHour({speed:speed+1,gust})<=score);
      assert.ok(Wind.scoreHour({speed,gust:gust+1})<=score);
    }
  }
});

test('one brief gust has less impact than repeated high values or a windy afternoon',()=>{
  const fc=calm(), cell=fc.data.south;
  const first=atCapture(fc).bySite.south.days[1].hours[9].lead;
  const stats=()=>atCapture(fc).bySite.south.days[1].comfort;
  setMph(cell,first,5,40);
  const single=stats();
  close(single.daytime,100-25/8);
  for(let i=0;i<8;i++)setMph(cell,first+i,5,40);
  assert.ok(stats().daytime<single.daytime);
  assert.equal(stats().longest,null);
  for(let i=0;i<8;i++)setMph(cell,first+i,20,40);
  close(stats().daytime,0);
  close(stats().general,25);
});

function ranking(rows) {
  const model={bySite:{}};
  const camps=rows.map(([id,daytime,general,extra={}])=>{
    const d={date:'Jan 1',comfort:{daytime,general}};
    model.bySite[id]={cell:id,days:[null,d]};
    return {id,kind:'dispersed',review:'check_local',fee_status:'free_reported',
      precision:'area',shore:'beach',...extra};
  });
  const top=(mode='daytime',day=1)=>Wind.shortlist(camps,model,day,mode).picks.map(s=>s.id);
  return {model,camps,top};
}

test('rank only full forecasts for eligible camps, one per cell, with no automatic reordering of input',()=>{
  const {model,camps,top}=ranking([
    ['a',93,91],['b',96,90],['c',95,89],['d',90,92],['e',94,88],
    ['hold',100,100,{review:'hold'}],['host',100,100,{review:'confirm_host'}],
    ['stop',100,100,{kind:'overnight'}],['missing',null,null],['optout',100,100]
  ]);
  model.bySite.c.cell='b';
  delete model.bySite.optout;
  assert.deepEqual(top(),['b','e','a']);
  assert.deepEqual(top('general'),['d','a','b']);
  assert.equal(camps[0].id,'a');
  assert.deepEqual(top('daytime',0),[]);
  model.stale=true;
  assert.deepEqual(top(),[]);
  model.stale=false;
  model.warning=true;
  assert.deepEqual(top(),[]);
  model.warning=false;
  model.bySite.a.days[1].date='Jan 2';
  assert.deepEqual(top(),[]);
  assert.deepEqual(Wind.shortlist([],model,1,'daytime').picks,[]);
});

test('tie breaks use displayed scores and the free beach filter requires explicit evidence',()=>{
  const {camps,top}=ranking([
    ['other',90.4,89,{shore:'other'}],['beach',89.8,90],['paid',90,90,{fee_status:'paid'}],
    ['unclear',80,80,{fee_status:'variable'}],['old',91,95,{review:'hold'}],
    ['lot',95,95,{kind:'overnight'}],['host',97,96,{kind:'host'}],
    ['no-tag',79,80,{shore:undefined}],['verified',81,82,{fee_status:'free_verified',kind:'campground'}]
  ]);
  assert.deepEqual(top(),['beach','other','paid']);
  assert.deepEqual(camps.filter(Wind.freeBeach).map(s=>s.id),['beach','verified']);
  assert.deepEqual(Wind.beachSummary(camps,false,false).rows,camps.filter(Wind.freeBeach));
  assert.deepEqual(Wind.beachSummary(camps,false,true).rows.map(s=>s.id),['beach','paid','unclear','verified']);
});

test('all camps tied at the displayed top score remain discoverable across and within forecast points',()=>{
  const {camps,model,top}=ranking([
    ['first',99.6,84],['paid',99.7,84,{fee_status:'paid'}],['third',99.5,81],
    ['second',100,88],['shared',99.6,84],['lower',99.49,96],['held',100,100,{review:'hold'}]
  ]);
  model.bySite.shared.cell='first';
  const compare=(rows=camps,metric='daytime')=>Wind.shortlist(rows,model,1,metric);
  assert.deepEqual(top(),['first','second','third']);
  const tie=compare().tie;
  assert.deepEqual([tie.score,tie.count],[100,5]);
  assert.deepEqual(tie.points.map(group=>group.map(s=>s.id)),[['first','shared'],['second'],['third'],['paid']]);
  assert.deepEqual(compare([...camps].reverse()).tie,tie);
  assert.equal(compare(camps,'general').tie,null);
  const pair=compare(camps.filter(s=>['shared','first','lower'].includes(s.id)));
  assert.equal(pair.tie.points.length,1);
  assert.deepEqual(pair.picks.map(s=>s.id),['first','lower']);
});

test('never present a tie during a pause or across mismatched dates',()=>{
  const {model,camps}=ranking([['a',83,82],['b',83,82],['missing',null,null]]);
  const tied=(day=1)=>Wind.shortlist(camps,model,day,'general').tie;
  assert.equal(tied().count,2);
  assert.equal(tied(0),undefined);
  model.warning=true;
  assert.equal(tied(),undefined);
  model.warning=false;
  model.bySite.b.days[1].date='Jan 2';
  assert.equal(tied(),undefined);
});

function stayRanking(date){
  const model=atCapture(example(date));
  const camps=sites.slice(0,3).map(s=>({...s,kind:'dispersed',review:'check_local',precision:'site',
    fee_status:'free_reported',shore:s.id==='nearby'?'other':'beach'}));
  // The two southern leads use a common point. North leads on day one only.
  for(const s of camps){
    for(const [i,d] of model.bySite[s.id].days.slice(1).entries()){
      const north=s.id==='north';
      d.comfort={daytime:north?(i===0?100:60):85,general:north?89:83,comfortable:north?(i?3:8):6};
      d.mean=i+4;d.peak=i===1?30:15;
    }
  }
  const top=(start=1,n=3,metric='daytime')=>Wind.shortlist(camps,model,start,metric,n);
  return {camps,model,top};
}

test('stay averages, total hours and maximum daytime gust agree across full local days',()=>{
  for(const date of ['2026-03-07','2026-10-31','2026-12-29']){
    const {model,top}=stayRanking(date);
    assert.equal(top(1,1).picks[0].id,'north');
    assert.deepEqual(top().picks.map(s=>s.id),['south','north']);
    assert.equal(top(1,3,'general').picks[0].id,'north');
    const p=Wind.period(model.bySite.north,1,3);
    assert.deepEqual(p.comfort,{daytime:220/3,general:89,comfortable:14});
    assert.equal(p.mean,5);
    assert.equal(p.peak,30);
    assert.equal(p.days[2],model.bySite.north.days[3]);
    assert.equal(Wind.period(model.bySite.north,1),model.bySite.north.days[1]);
    assert.equal(top(1,7).picks.length,2);
    assert.equal(top(6,2).picks.length,2);
    assert.match(top(6,3).reason,/earlier start/);
    assert.deepEqual(top(0,3).picks,[]);
  }
});

test('average unrounded scores first, then group displayed ties by point',()=>{
  const {model,top}=stayRanking();
  const {north,south,nearby}=model.bySite;
  // Averaging the integer displays would round to 86 instead of 85.
  [85.51,85.51,84.51].forEach((v,i)=>north.days[i+1].comfort.daytime=v);
  assert.equal(top().tie.count,3);
  assert.equal(top().tie.score,85);
  assert.deepEqual(top().tie.points.map(group=>group.map(s=>s.id)),[['north'],['south','nearby']]);
  south.days[2].hours[12].score=nearby.days[2].hours[12].score=null;
  assert.deepEqual(top().picks.map(s=>s.id),['north']);
  assert.equal(top().tie,null);
  north.days[3].comfort.general=null;
  assert.deepEqual(top().picks,[]);
  assert.match(top().reason,/complete forecast for the full stay/);
  assert.match(Wind.shortlist([],model,1,'daytime',3).reason,/filter/);
});

test('a stay never borrows hours or padded dates and cannot bridge a gap',()=>{
  const {model,top}=stayRanking();
  const grid=model.bySite.north;
  grid.extraDate={...grid.days[7],date:'Dec 22, 2026'};
  for(const [start,n] of [[7,2],[1,8],[1,0],[1,1.5],[0,2],[-1,2],[2.5,2]]){
    assert.equal(Wind.period(grid,start,n),null);
  }
  grid.days[2].hours.forEach(h=>h.utc+=HOUR);
  assert.equal(Wind.period(grid,1,3),null);
  assert.deepEqual(top().picks.map(s=>s.id),['south']);
  delete model.bySite.south;
  model.bySite.nearby.days[2].hours.pop();
  assert.deepEqual(top().picks,[]);
});

test('different local calendars, a partial day and stale forecasts pause stay rankings',()=>{
  const {model,top}=stayRanking();
  const day=model.bySite.north.days[2],date=day.date;
  day.date='another date';
  assert.match(top().reason,/Local dates differ/);
  day.date=date;
  assert.match(top(0).reason,/full day/);
  for(const flag of ['stale','warning']){
    model[flag]=true;
    assert.deepEqual(top().picks,[]);
    assert.equal(top().tie,undefined);
    model[flag]=false;
  }
  assert.equal(top().picks.length,2);
});

test('beach counts follow the selected region and pin type independently of wind coverage and fees',()=>{
  const {camps}=ranking([
    ['reported',null,null],['listed',90,85,{fee_status:'free_verified',kind:'campground'}],
    ['paid',70,70,{fee_status:'paid',precision:'site'}],['unknown',80,80,{fee_status:'unknown'}]
  ]);
  const summary=(siteOnly,allFees,scope=camps)=>Wind.beachSummary(scope,siteOnly,allFees);
  const strict=summary(true,false);
  assert.deepEqual(strict,{rows:[],free:0,total:1,allPaid:true,listed:0,reported:0,paid:0,areas:0,hiddenAreas:2});
  assert.deepEqual(summary(true,true).rows,[camps[2]]);
  assert.equal(summary(true,true).hiddenAreas,3);
  const free=summary(false,false);
  assert.deepEqual(free.rows,camps.slice(0,2));
  assert.deepEqual([free.free,free.listed,free.reported,free.areas,free.hiddenAreas],[2,1,1,2,0]);
  const all=summary(false,true);
  assert.deepEqual([all.free,all.paid,all.total,all.areas,all.allPaid],[2,1,4,3,false]);
  assert.equal(summary(false,false,camps.slice(1)).free,1);
  assert.equal(summary(false,false,[]).total,0);
});

test('full camp hours exclude the one underway and use the earliest tied stretch at 80+',()=>{
  const {fc,g}=campSeries();
  const current=Date.parse(fc.init)+7*HOUR; // 11 AM in BC
  fc.fetched=new Date(current).toISOString();
  g.gust[8]=35*1.609344;g.gust[10]=35.05*1.609344;
  const model=Wind.build(fc,sites,current);
  const r=Wind.campRemainder(model,sites[0]);
  assert.deepEqual(r.daytime.map(h=>h.hour),[12,13,14,15,16]);
  assert.equal(r.comfortable,4);
  assert.deepEqual(r.longest,{start:12,end:14});
  assert.equal(r.start.utc,current+HOUR);
  assert.match(Wind.campLinks(r),/4 of 5 full hours at 80\+/);
  const custom=Wind.build(fc,sites,current,{wind:5,gust:30,daytime:75});
  assert.equal(Wind.campRemainder(custom,sites[0]).comfortable,5);
  g.speed.fill(20*1.609344);
  const none=Wind.campRemainder(Wind.build(fc,sites,current),sites[0]);
  assert.equal(none.comfortable,0);
  assert.equal(none.start.hour,12);
  assert.match(Wind.campLinks(none),/See hours/);
});

test('today ends at 5 PM on each camp clock, even across the year boundary',()=>{
  const fc=example('2026-12-31');
  const at=h=>Wind.build(fc,sites,Date.parse(fc.init)+h*HOUR);
  const n=Wind.campRemainder(at(11),sites[0]),s=Wind.campRemainder(at(11),sites[1]);
  assert.deepEqual(n.daytime.map(h=>h.hour),[16]);
  assert.equal(s.daytime.length,0);
  assert.match(Wind.campLinks(s),/Last hour underway/);
  const evening=Wind.campRemainder(at(12),sites[1]);
  assert.doesNotMatch(Wind.campLinks(evening),/data-camp-hour="day"/);
  assert.equal(evening.peak.date,'Jan 1, 2027');
  assert.equal(evening.peak.hour,9);
  const morning=Wind.campRemainder(at(23),sites[1]);
  assert.equal(morning.daytime.length,8);
  assert.deepEqual(morning.night.map(h=>h.hour),[5,6,7,8,9]);
});

test('night uses forecast timestamps after 5 PM through 9 AM and explains ties',()=>{
  const {fc,g}=campSeries();
  for(const h of [13,30])g.gust[h]=60; // 5 PM and 10 AM
  g.gust[14]=g.gust[29]=40;
  const r=Wind.campRemainder(atCapture(fc),sites[0]);
  assert.deepEqual(r.night.map(h=>h.hour),[18,19,20,21,22,23,0,1,2,3,4,5,6,7,8,9]);
  assert.equal(r.peak.hour,18);
  assert.equal(r.peakTime,'6 PM');
  assert.equal(r.peakCount,2);
  assert.match(Wind.campLinks(r),/6 PM forecast.*first of 2 hours tied for peak gust/);
  assert.doesNotMatch(Wind.campLinks(r),/3 PM–6 PM|3-hour gust/);
  const after=Wind.campRemainder(Wind.build(fc,sites,Date.parse(fc.init)+14*HOUR),sites[0]);
  assert.equal(after.peak.hour,9);
  assert.equal(after.peakTime,'9 AM');
  assert.equal(after.peakCount,1);
  assert.doesNotMatch(Wind.campLinks(after),/tied/);
  assert.equal(after.night[0].hour,19);
});

test('gust values that round to the same mph remain distinct',()=>{
  const {fc,g}=campSeries();
  g.gust[14]=22.1*1.609344;
  g.gust[23]=22.3*1.609344;
  const r=Wind.campRemainder(atCapture(fc),sites[0]);
  assert.equal(r.peakCount,1);
  assert.equal(r.peak.lead,23);
  assert.match(Wind.campLinks(r),/Gusts to 22 mph.*3 AM forecast/);
});

test('the last check before 9 AM includes the 9 AM gust, then rolls to tonight',()=>{
  const fc=example();
  fc.init='2026-12-14T00:00:00Z';
  fc.fetched='2026-12-14T10:00:00Z';
  const at=hour=>Wind.campRemainder(Wind.build(fc,sites,Date.parse(fc.init)+hour*HOUR),sites[0]);
  assert.deepEqual(at(16).night.map(h=>h.hour),[9]);
  assert.equal(at(16).daytime.length,8);
  assert.equal(at(17).daytime.length,7);
  assert.equal(at(17).night[0].hour,18);
  assert.equal(at(17).peak.date,'Dec 15, 2026');
});

test('overnight gust timestamps distinguish both occurrences of the repeated hour',()=>{
  for(const [date,count,lead,label] of [
    ['2026-03-07',15,22,'3 AM'],
    ['2026-10-31',17,20,'1 AM GMT-7'],
    ['2026-10-31',17,21,'1 AM GMT-8']]){
    const fc=example(date),g=fc.data.north;
    g.gust.fill(0);g.gust[lead]=40;
    const r=Wind.campRemainder(atCapture(fc),sites[0]);
    assert.equal(r.night.length,count);
    assert.equal(r.peak.lead,lead);
    assert.equal(r.peakTime,label);
    assert.equal(Wind.campRemainder(atCapture(fc),sites[1]).night.length,16);
  }
});

test('suppress current guidance when data are stale, shifted, missing or in conflict',()=>{
  const m=()=>atCapture(example());
  for(const status of ['clock','expired','old','invalid','failed','conflict','superseded'])
    assert.equal(Wind.campRemainder({...m(),status},sites[0]),null);
  for(const action of [
    d=>d[0].hours.splice(2,1),d=>d[1].hours.splice(3,1),d=>d[1].hours.splice(9),
    d=>d[0].hours[1].gust=null,d=>d[1].hours[5].speed=-1,d=>d[1].hours[8].offset='bad',
    d=>d[1].hours[5].score=99,d=>d[1].hours[9].utc+=1,d=>d[1].hours[18].score=null,d=>d[1]=null]){
    const model=m();
    action(model.bySite.north.days);
    assert.equal(Wind.campRemainder(model,sites[0]),null);
  }
  assert.equal(Wind.campRemainder(m(),sites[3]),null);
  assert.equal(Wind.campRemainder(m(),{...sites[0],state:'BCS'}),null);
  assert.equal(Wind.campLinks(null),'');
});

test('saved wind jumps to the local hour, including different dates on the two coasts',()=>{
  const fc={...example('2026-12-31'),failed:true},init=Date.parse(fc.init);
  for(const age of [18.9,19,19.99,20,23.999,24,25,65.75,121,166]){
    const clock=init+age*HOUR,m=Wind.build(fc,sites,clock);
    for(const s of sites.slice(0,2)){
      const target=Wind.savedHour(m,s,fc,clock);
      assert.equal(target.utc,init+Math.floor(age)*HOUR);
      const shift=s.state==='BC'?4:5;
      const index=age<24?0:Math.floor((age+shift)/24);
      assert.equal(target.age,Math.floor(age));
      assert.equal(target.offset,index);
      const date=m.bySite[s.id].days[target.offset];
      const hour=date.hours.find(h=>h.utc===target.utc);
      assert.equal(hour.hour,(Math.floor(age)+shift)%24);
      assert.equal(hour.speed,fc.data[s.id].speed[Math.floor(age)]/1.609344);
      assert.equal(Wind.campRemainder(m,s),null);
      assert.equal(Wind.campWindow(m,s.id),null);
      if(age===19)assert.equal(target.label,s.state==='BC'?'Dec 31 · 11 PM':'Jan 1 · 12 AM');
    }
  }
});

test('reference only follows the displayed dates and never borrows a hidden eighth date',()=>{
  const fc=example(),s=sites[0],init=Date.parse(fc.init);
  const seek=age=>Wind.savedHour(Wind.build(fc,sites,init+age*HOUR),s,fc,init+age*HOUR);
  assert.equal(seek(187).offset,7);
  assert.equal(seek(188),null);
  assert.equal(seek(215),null);
  assert.equal(seek(216),null);
  assert.equal(seek(23.999),null);
  assert.equal(seek(24).offset,1);
  assert.equal(seek(1),null);
});

test('saved fall hours stay distinct and a skipped spring hour has no link',()=>{
  const s=sites[0];
  for(const [date,leads,expected] of [
    ['2026-10-31',[20,21],['Nov 1 · 1 AM GMT-7','Nov 1 · 1 AM GMT-8']],
    ['2026-03-07',[21,22],['Mar 8 · 1 AM','Mar 8 · 3 AM']],
    ['2026-10-30',[44,45],['Nov 1 · 1 AM GMT-7','Nov 1 · 1 AM GMT-8']]]){
    const fc={...example(date),failed:true};
    for(const [i,h] of leads.entries()){
      const clock=Date.parse(fc.init)+h*HOUR,m=Wind.build(fc,sites,clock);
      const t=Wind.savedHour(m,s,fc,clock);
      assert.equal(t.utc,clock);
      assert.equal(t.label,expected[i]);
    }
  }
});

test('saved links exclude conflicting, replaced, incomplete and mismatched inputs even after expiry of picks',()=>{
  const fc={...example(),failed:true},s=sites[0],init=Date.parse(fc.init);
  for(const lead of [19,42]){
    const clock=init+lead*HOUR;
    const model=Wind.build(fc,sites,clock);
    const seek=(f=fc,m=model,site=s,now=clock)=>Wind.savedHour(m,site,f,now);
    assert.ok(seek());
    assert.equal(seek({...fc,fetched:new Date(init+17*HOUR).toISOString()}),null);
    for(const flags of [{newerFile:init+12*HOUR},{conflict:true},{data:{}},{hours:215}]){
      const f={...fc,...flags};
      assert.equal(seek(f),null);
      assert.equal(seek(f,Wind.build(f,sites,clock)),null);
    }
    assert.equal(seek(fc,model,s,clock+HOUR),null);
    assert.equal(seek(fc,model,sites[3]),null);
    assert.equal(seek(fc,model,{...s,state:'BCS'}),null);
    for(const bad of [{speed:NaN},{score:null},{direction:null},{gust:0},{date:'Jan 1'},{utc:clock+1}]){
      const m=structuredClone(model);
      const row=m.bySite[s.id].days.flatMap(d=>d.hours).find(h=>h.utc===clock);
      Object.assign(row,bad);
      assert.equal(seek(fc,m),null);
    }
    const other=structuredClone(fc);
    other.data.north.speed[lead]++;
    assert.equal(seek(other),null);
  }
});
