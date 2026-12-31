// Offline synthetic cases for node --test research/test_planner.js.
const test = require('node:test');
const assert = require('node:assert/strict');
const W = require('./wind.js');
const P = require('./planner.js');

function referencePair(){
  const checked='2026-12-31T18:00:00',init='2026-12-31T12:00:00Z';
  const at=Date.parse(checked+'Z'),ms=Date.parse(init);
  const station={lat:25,lon:-110,report_utc:'2026-12-31T15:00:00Z',receipt_utc:'2026-12-31T16:00:00Z',
    point:[25,-110],init};
  const stations={x:station,y:{...station,lat:26,point:[26,-110]}};
  const sites=['x','y'].map((key,i)=>({id:'camp'+i,lat:25+i,lon:-110,state:'BCS',nearest_recent:key,
    station_km:0,station_check_utc:checked,station_report_utc:station.report_utc,station_receipt_utc:station.receipt_utc}));
  const [home,dest]=sites.map(s=>({id:s.id,pin:P.pin(s),cell:[s.lat,s.lon].join(',')}));
  const plan={kind:'move',home,target:dest.id,alternatives:[dest]};
  const model={init:ms,bySite:{[home.id]:{cell:home.cell},[dest.id]:{cell:dest.cell}}};
  const args=[plan,sites,stations,checked,at,ms,model];
  return {sites,stations,plan,model,ms,at,args,read:()=>P.stationPair(...args)};
}

test('distinct stations can share a model point or differ from both camps',()=>{
  const {read,args,at,stations,sites}=referencePair();
  const initial=structuredClone(args);
  assert.deepEqual(read(),{checked:at,km:[0,0],shared:false,sharedGrid:false,match:[true,true]});
  assert.deepEqual(args,initial);
  stations.x.point=stations.y.point;
  sites[0].station_same_point=true;
  assert.deepEqual(read().match,[false,true]);
  assert.equal(read().sharedGrid,true);
  assert.equal(read().shared,false);
  stations.y.point=[24,-110];
  assert.deepEqual(read().match,[false,false]);
});

test('one station is a single reference, even when two distances are shown',()=>{
  const {read,stations,sites}=referencePair();
  delete stations.y;
  sites[1].nearest_recent='x';
  sites[1].station_km=111.2;
  assert.equal(read().shared,true);
  assert.deepEqual(read().km,[0,111.2]);
  delete stations.x.point;
  assert.equal(read().shared,true);
  assert.equal(read().match,null);
});

test('a superseded run, changed grid or missing point suppresses the model claim only',()=>{
  for(const change of [v=>v.stations.x.init='2026-12-31T00:00:00Z',v=>v.model.init+=43200000,
                       v=>v.model.bySite.camp0.cell='new',v=>delete v.model.bySite.camp0,
                       v=>v.stations.y.point=[null,1],v=>v.stations.x.point=[],v=>v.args[5]=v.ms-43200000]){
    const value=referencePair();
    change(value);
    assert.equal(value.read().match,null);
    assert.equal(value.read().sharedGrid,null);
    assert.deepEqual(value.read().km,[0,0]);
  }
});

test('suppress station context for changed pins, mismatched times, missing or inconsistent references',()=>{
  for(const change of [v=>v.sites[1].lon+=.001,v=>v.plan.target='other',v=>v.plan.kind='stay',
     v=>v.sites[0].station_km=1,v=>v.stations.x.lat=26,v=>delete v.stations.x,
     v=>v.sites[1].station_check_utc='old',v=>v.args[4]--,v=>v.sites[0].station_receipt_utc='old',
     v=>v.stations.y.receipt_utc=v.sites[1].station_receipt_utc='2026-12-31T18:00:01Z',
     v=>v.stations.x.report_utc=v.sites[0].station_report_utc='2026-12-30T17:59:59Z',
     v=>v.stations.x.report_utc=v.sites[0].station_report_utc='2026-12-31T17:00:00Z',
     v=>{v.sites[0].nearest_recent='y';v.sites[0].station_km=111.2}]){
    const value=referencePair();
    change(value);
    assert.equal(value.read(),null);
  }
});

test('a shorter earlier wind limit can put either road test over the shared allowance',()=>{
  const p={kind:'move',options:{},home:{id:'a',coast:'Gulf'},target:'b',alternatives:[{id:'b',coast:'Pacific'}]};
  const check={shared:{km:100},previous:{km:100},current:{km:125}};
  const layers={crossings:{'a|b':[104,126,90,115],'b|a':[89,91,82,88]}};
  const before=JSON.stringify([layers,p,check]);
  const result=P.agreementRoad(layers,p,check);
  assert.deepEqual(result,{limit:100,primary:{kind:'over',broad:104,limited:126,earlierOnly:false},
    wider:{kind:'surface',broad:90,limited:115,earlierOnly:true}});
  assert.equal(JSON.stringify([layers,p,check]),before);
  for(const [b,l,kind] of [[0,0,'incomplete'],[90,'disconnected','incomplete'],
      ['endpoint','endpoint','incomplete'],[85,99,'below'],[85,100,'edge'],[100,104,'edge'],
      [100,100,'edge'],[101,101,'over'],[91,103,'surface']]){
    const x=P.agreementRoad({crossings:{'a|b':[b,l,b,l]}},p,check);
    assert.equal(x.primary.kind,kind);
    assert.equal(x.wider.kind,kind);
  }
});

test('map comparison never substitutes for a supplied distance, failed setup, missing or inconsistent evidence',()=>{
  const p={kind:'move',options:{},home:{id:'a',coast:'Inland'},target:'b',alternatives:[{id:'b',coast:'Gulf'}]};
  const check={shared:{km:92},previous:{km:98},current:{km:92}};
  const layers={otherRoads:{'a|b':[99,120,87,92]}};
  const read=(m={},t={},l=layers)=>P.agreementRoad(l,{...p,...m},{...check,...t});
  assert.equal(read().primary.kind,'over');
  for(const edits of [{kind:'stay'},{target:'c'},{alternatives:[]},{options:{road:{km:90}}},
                      {options:{road:{blocked:true}}}])assert.equal(read(edits),null);
  for(const edits of [{shared:null},{shared:{km:null}},{shared:{km:93}},{current:null},
                      {setupMiss:true},{distanceMiss:true}])assert.equal(read({},edits),null);
  for(const l of [{},{crossings:layers.otherRoads},{otherRoads:{'a|b':[99,90,88,89]}}])
    assert.equal(read({},{},l),null);
});

test('road totals use both approaches and keep original distance, sub-km and rounding failures distinct',()=>{
  const a={id:'a',coast:'Pacific'},b={id:'b',coast:'Gulf'};
  function call(raw,totals,cap=100){
    const layers={crossings:{'a|b':raw},roadGaps:{'a|b':totals}};
    const saved=structuredClone(layers);
    const result=P.roadGaps(layers,a,b,cap);
    assert.deepEqual(layers,saved);
    assert.equal(P.roadGaps(layers,b,a,cap),null);
    return result;
  }
  const raw=[99,101,98,100];
  const values=[[99000,100001],[101000,102003],[98000,100000],[100001,100500]];
  assert.deepEqual(call(raw,values),{result:'mixed',states:['gap','over','within','rounded'],km:[101,103,100,101]});
  assert.equal(call(raw,values,103).result,'within');
  assert.equal(call(raw,values,99).result,'over');
  assert.deepEqual(call(['endpoint','endpoint',0,'disconnected'],[null,null,[100,2000],null]),
    {result:'missing',states:['endpoint','endpoint','unmeasured','disconnected'],km:['endpoint','endpoint',0,'disconnected']});
  for(const limit of [0,100.2,1701,NaN])assert.equal(call(raw,values,limit),null);
  for(const wrong of [undefined,{},[],[...values,null],[[99000,98999],...values.slice(1)],
      [[99000,101001],...values.slice(1)],[[98000,99000],...values.slice(1)],
      [[99000,99001],...values.slice(1)],[null,...values.slice(1)]])assert.equal(call(raw,wrong),null);
});

function roadPreview(){
  const sites=['a','b'].map((id,i)=>({id,state:'BCS',coast:'Gulf',lat:25+i,lon:-110}));
  const [home,dest]=sites.map(s=>({id:s.id,coast:s.coast,pin:P.pin(s)}));
  const alt={...dest,km:90,gain:20,backtrack:false};
  const plan={kind:'move',target:'b',home,options:{},alternatives:[alt]};
  const totals=[[100001,100700],[101000,101002],[99000,100001],[100001,100100]];
  const layers={otherRoads:{'a|b':[100,101,99,100]},roadGaps:{'a|b':totals}};
  return {plan,layers,sites,alt,totals,read:()=>P.roadWarning(layers,sites,plan)};
}

test('four complete estimates must exceed the unrounded gain limit to warn that all are over',()=>{
  const {plan,layers,sites,alt,totals,read}=roadPreview();
  const before=structuredClone([plan,layers,sites]);
  assert.deepEqual(read(),{kind:'over',limit:100,shortest:101});
  assert.deepEqual([plan,layers,sites],before);
  totals[2][1]=100000; // Just one test fits, exactly at the limit.
  assert.deepEqual(read(),{kind:'both',limit:100,km:[101,102,100,101]});
  alt.gain=19.999;
  assert.deepEqual(read(),{kind:'over',limit:99,shortest:100});
  alt.gain=25;
  assert.equal(read(),null);
  alt.backtrack=true;
  assert.equal(read().kind,'both');
  totals[2][1]++;
  assert.deepEqual(read(),{kind:'over',limit:100,shortest:101});
  alt.gain=24;
  assert.equal(read(),null);
});

test('hold each road rule fixed when identifying the cause of a mixed result',()=>{
  for(const [km,kind] of [
    [[99,102,98,101],'surface'],[[100,101,100,101],'surface'],
    [[101,102,98,100],'radius'],[[101,102,99,101],'both'],[[100,101,99,100],'both'],
    [[99,100,98,99],null]
  ]){
    const {layers,read,plan}=roadPreview();
    layers.otherRoads['a|b']=km;
    layers.roadGaps['a|b']=km.map(n=>[n*1000,n*1000]);
    const before=structuredClone([layers,plan]);
    assert.deepEqual(read(),kind?{kind,limit:100,km}:null);
    assert.deepEqual([layers,plan],before);
    plan.options.road={km:100,blocked:false};
    assert.equal(read(),null);
    delete plan.options.road;
    layers.otherRoads['a|b'][1]='disconnected';
    layers.roadGaps['a|b'][1]=null;
    assert.equal(read(),null);
  }
});

test('entered roads, changed endpoints and incomplete or reversed evidence suppress the save warning',()=>{
  for(const change of [
    ({plan})=>plan.options.road={km:100,blocked:false},
    ({plan})=>plan.options.road={km:null,blocked:true},
    ({plan})=>plan.kind='stay',({plan})=>plan.target='c',
    ({plan})=>plan.alternatives=[],({plan})=>plan.home=null,
    ({alt})=>alt.km=NaN,({alt})=>alt.gain=Infinity,({alt})=>delete alt.backtrack,
    ({sites})=>sites[0].lat++,({sites})=>sites[1].lon++,({sites})=>sites[0].state='BC',
    ({sites})=>sites[1].coast='Pacific',({sites})=>sites.pop(),
    ({layers})=>delete layers.roadGaps,({layers})=>delete layers.otherRoads,
    ({layers,totals})=>layers.roadGaps={'b|a':totals},
    ({totals})=>totals[1][1]=1,
    ({layers,totals})=>{layers.otherRoads['a|b'][1]='disconnected';totals[1]=null},
    ({layers,totals})=>{layers.otherRoads['a|b'][2]=0;totals[2]=[400,900]}
  ]){
    const setup=roadPreview();
    change(setup);
    assert.equal(setup.read(),null,String(change));
  }
});

test('a saved drive holds roads fixed across forecast changes, including exact cutoff equality',()=>{
  const {plan,layers,sites,alt,totals}=roadPreview();
  plan.init=10;
  totals[2][1]=100000;
  const r={init:20,state:'full',review:false,outcome:'enough',misses:[],roadLimit:99,
    scores:[{daytime:50},{daytime:69.999}]};
  const read=()=>P.roadUpdate(layers,sites,plan,r);
  const original=structuredClone([plan,layers,r]);
  const {before,after,limit}=read();
  assert.equal(limit,99);
  assert.equal(before.result,'mixed');
  assert.equal(after.result,'over');
  assert.deepEqual(after.km,before.km);
  assert.deepEqual([plan,layers,r],original);
  r.roadLimit=102;
  r.scores[1].daytime=70.125;
  r.outcome='conditional';
  assert.equal(read().after.result,'within');
  alt.backtrack=true;
  assert.equal(read(),null);
  alt.gain+=5;
  r.scores[1].daytime+=5;
  assert.equal(read().original,100);
  layers.otherRoads['a|b'][1]='disconnected';
  totals[1]=null;
  assert.equal(read().after.result,'missing');
});

test('a saved road comparison requires both matching pins, full unflagged wind and no user distance',()=>{
  const {plan,layers,sites}=roadPreview();
  plan.init=10;
  const r={init:20,state:'full',review:false,outcome:'enough',misses:[],roadLimit:100,
    scores:[{daytime:50},{daytime:70}]};
  const read=edits=>P.roadUpdate(layers,sites,plan,{...r,...edits});
  assert(read({trial:{hour:9}}));
  assert(read({trial:{same:true,hour:9},init:10}));
  for(const edit of [{state:'remaining'},{state:'unavailable'},{review:true},{review:undefined},
     {init:10},{init:0},{init:NaN},{trial:{same:true}},{trial:{km:99}},{misses:['hours']},
     {outcome:'short'},{scores:null},{roadLimit:99},{roadLimit:101},{roadLimit:100.5}]){
    assert.equal(read(edit),null);
  }
  plan.options.road={km:95};
  assert.equal(read(),null);
  delete plan.options.road;
  sites[0].lat++;
  assert.equal(read(),null);
  sites[0].lat--;
  delete layers.roadGaps;
  assert.equal(read(),null);
});

test('the same adjusted totals drive road warnings, surface comparisons and shared forecast limits',()=>{
  const home={id:'a',coast:'Pacific'},alt={id:'b',coast:'Gulf',km:90,gain:20};
  const p={kind:'move',target:'b',home,options:{},alternatives:[alt]};
  const shared={shared:{km:100},previous:{km:100},current:{km:100}};
  const layers={crossings:{'a|b':[99,99,97,98]},roadGaps:{'a|b':[
    [99000,100000],[99500,100001],[97000,99000],[98000,100000]]}};
  const totals=P.roadTotals(layers,home,alt);
  assert.deepEqual(totals.km,[100,101,99,100]);
  assert.deepEqual(P.roadTest(layers,home,alt).values,totals.km);
  assert.equal(P.roadTest(layers,home,alt).primary,'surface');
  assert.equal(P.agreementRoad(layers,p,shared).primary.kind,'surface');
  assert.equal(P.agreementRoad(layers,p,shared).wider.kind,'edge');
  assert.equal(P.roadComparison([{test:P.roadTest(layers,home,alt),minimum:90}]).rows[0].limited.status,'over');
  delete layers.roadGaps;
  assert.equal(P.agreementRoad(layers,p,shared).primary.kind,'below');
  assert.equal(P.roadTest(layers,home,alt).primary,'within');
});

test('opposite-coast checks separate surfaces, endpoints and missing connections',()=>{
  const home={id:'a',coast:'Gulf'},alt={id:'b',km:55,gain:20,coast:'Pacific'};
  const links={'a|b':[90,102,86,98],'b|a':['endpoint','endpoint',90,'disconnected']};
  const check=(fields={})=>P.crossingTest(links,home,{...alt,...fields});
  const preview=check();
  assert.deepEqual([preview.limit,preview.primary,preview.wider],[100,'surface','within']);
  assert.equal(check({gain:19.5}).primary,'surface');
  assert.equal(check({gain:19.499}).primary,'over');
  assert.equal(check({backtrack:true,gain:24}).primary,'over');
  assert.equal(check({backtrack:true}),null);
  assert.equal(check({coast:'Gulf'}),null);
  const rev=P.crossingTest(links,alt,{...alt,...home});
  assert.deepEqual([rev.primary,rev.wider],['missing','partial']);
  assert.equal(P.crossingTest({},home,alt),null);
  for(const x of [[98,99,95],[98,99,95,100],[92,91,90,94],[null,null,91,100],
      [99,101,102,103],['endpoint',110,90,100],[91,99,-1,97],[91,99,86,91.5]]){
    assert.equal(P.crossingTest({'a|b':x},home,alt),null);
  }
});

test('unpaved comparisons preserve cutoff rounding, missing roads and directed pairs',()=>{
  const home={id:'a',coast:'Pacific'},alt={id:'b',coast:'Gulf',gain:20,km:91};
  const key='a|b',first=[93200000,7100000,16000000],next=[99800000,3200000,18000000],
    last=[100300000,1300000,23900000],beyond=[101000000,0,63500000];
  const layers={crossings:{[key]:[93,127,92,99]},surfaces:{[key]:[first,next,last,beyond]}};
  const checked=(a=alt)=>P.surfaceChoices(layers,home,a);
  const before=JSON.stringify(layers);
  assert.deepEqual(checked(),{shortest:first,least:last,rounded:true,shortRounded:false});
  assert.deepEqual(checked({...alt,gain:19.99}).least,next);
  assert.deepEqual(checked({...alt,gain:20.1}).least,beyond);
  assert.equal(checked({...alt,gain:19.64}),null);
  assert.equal(P.surfaceChoices(layers,alt,{...alt,...home}),null);
  assert.equal(before,JSON.stringify(layers));
  for(const paths of [null,[],['endpoint'],[[93500000,-1,1]],[[93000000,12000000,82000000]],
      [first,first],[first,[94000000,8100000,0]],[first,next,[97e6,0,0]],[next],
      [first,[94e6,0,'?']],[first,[94e6,0,0,0]]]){
    layers.surfaces[key]=paths;
    assert.equal(checked(),null);
  }
  layers.surfaces[key]=[first];
  assert.equal(checked({...alt,gain:19.66}).shortRounded,true);
  delete layers.crossings;
  assert.equal(checked(),null);
});

test('national road checks cover same coast and inland drives separately from crossings',()=>{
  const home={id:'a',coast:'Pacific'},a={id:'b',coast:'Pacific',km:65,gain:21};
  const layers={crossings:{'a|b':[81,90,79,88]},otherRoads:{'a|b':[98,130,94,127]}};
  const test=(b=a,m=layers)=>P.roadTest(m,home,b);
  assert.equal(test().primary,'surface');
  assert.equal(test({...a,coast:'Inland'}).primary,'surface');
  assert.equal(test({...a,coast:'Gulf'}).primary,'within');
  assert.equal(test({...a,coast:'Inland'},{crossings:layers.crossings}),null);
  assert.equal(test({...a,coast:'Gulf'},{otherRoads:layers.otherRoads}),null);
  assert.equal(test({...a,coast:'unknown'}),null);
  assert.equal(test({...a,id:'a'}),null);
  assert.equal(P.roadTest(layers,a,{...a,id:home.id}),null);
  assert.equal(test(a,{otherRoads:{'a|b':[80,60,75,55]}}),null);
});

test('road comparisons use the tighter endpoint, distinguish gaps and never combine a manual drive',()=>{
  const comparison=(values,minimum=30)=>({test:{values,limit:100},minimum});
  const late=comparison([100,121,95,96]),long=comparison([101,110,89,92]);
  const summary=P.roadComparison([late,long]);
  assert(summary.over&&summary.broadFits&&!summary.bothOver);
  assert.deepEqual(summary.rows[0],{limited:{km:121,status:'over'},broad:{km:100,status:'fits'}});
  assert(P.roadComparison([long,long]).bothOver);
  assert(!P.roadComparison([long]).over);
  const gap=comparison(['endpoint','endpoint',95,96]);
  const missing=comparison([99,'disconnected',95,96]);
  for(const item of [gap,missing,{test:null},comparison([78,99,75,92])]){
    assert.equal(P.roadComparison([late,item]).over,false);
  }
  assert.equal(P.roadComparison([gap,missing]).rows[0].broad.status,'endpoint');
  const short=P.roadComparison([comparison([28,29,24,26]),long]);
  assert.deepEqual(short.rows[0].limited,{status:'partial'});
  assert.equal(short.over,false);
});

test('compare paid and free distance order only when both pin allowances agree',()=>{
  const first={values:[80,110,78,109]},next={values:[90,101,88,99]};
  assert.equal(P.roadReversal(first,next),'shorter');
  assert.equal(P.roadReversal(next,first),'longer');
  for(const values of [[90,101,77,99],[90,101,78,99],[90,101,88,'disconnected'],
      [90,110,88,99],[90,115,88,113],['endpoint','endpoint',80,90]])
    assert.equal(P.roadReversal(first,{values}),null);
  assert.equal(P.roadReversal(null,next),null);
  assert.equal(P.roadReversal(first,null),null);
});

test('detour cautions use the unrounded wind gain, backtracking and directed pair',()=>{
  const a={id:'b',km:31,gain:20,backtrack:false};
  const lookup={'a|b':[100,101],'b|a':[100,100]};
  assert.equal(P.detourRisk(lookup,'a',a),'split');
  assert.equal(P.detourRisk(lookup,'b',{...a,id:'a'}),null);
  assert.equal(P.detourRisk(lookup,'a',{...a,gain:19.999}),'over');
  assert.equal(P.detourRisk(lookup,'a',{...a,gain:24,backtrack:true}),'over');
  assert.equal(P.detourRisk(lookup,'a',{...a,gain:25,backtrack:true}),'split');
  assert.equal(P.detourRisk({'a|b':[101,null]},'a',a),'over');
  assert.equal(P.detourRisk({'a|b':[100,null]},'a',a),null);
});

test('flag a shortcut alone across coasts without treating it as an over-limit drive',()=>{
  const a={id:'b',km:31,gain:20,backtrack:false,coast:'Gulf'};
  const check=(pair,from='Pacific',alt=a)=>P.detourRisk({'a|b':pair},'a',alt,from);
  assert.equal(check([100,null]),'crossing');
  assert.equal(check([100,null],'Gulf',{...a,coast:'Pacific'}),'crossing');
  assert.equal(check([100,null],'Gulf'),null);
  assert.equal(check([100,null],'Inland'),null);
  assert.equal(check([101,null]),'over');
  assert.equal(check([99,101]),'split');
  assert.equal(check([99,100]),null);
  for(const pair of [undefined,[null,null],[null,1],[-1,null],[99],[99,undefined],[99,90]]){
    assert.equal(check(pair),null);
  }
});

test('missing or incompatible road evidence cannot produce a caution or a drive estimate',()=>{
  const [sites,model,options]=scenario(),now=model.fetched;
  const original=P.issue(sites,model,options,now);
  assert.equal(original.kind,'move');
  const a=original.alternatives[0],high=P.roadLimit(a)+1;
  for(const pair of [undefined,[null,high],[-1,high],[high,0],[NaN,high],[high,undefined],[high],[high,null,1]]){
    assert.equal(P.detourRisk({'a|b':pair},'a',a),null);
  }
  assert.equal(P.detourRisk(undefined,'a',a),null);
  assert.equal(P.detourRisk({'a|b':[high,null]},'a',a),'over');
  assert.deepEqual(P.issue(sites,model,options,now),original);
  assert.equal(original.options.road,undefined);
});

function scenario({a=13,b=7,dest={},run={},opts={},sameCell=false}={}) {
  const origin={id:'a',name:'A',lat:30,lon:-115,state:'BC',coast:'Pacific',precision:'site',
    fee_status:'free_reported',kind:'dispersed',review:'check_local',shore:'beach'};
  const sites=[origin,{...origin,id:'b',name:'B',lat:30.3,...dest}];
  const options={origin:'a',days:3,radius:100,direction:'either',scope:'free',sameCoast:false,...opts};
  function cell(site,mph) {
    // 12 UTC is 04:00 in BC in winter. The first full local day starts at lead 20.
    const speeds=Array.from({length:216},(_,lead)=>{
      const d=Math.floor((lead+4)/24), h=(lead+4)%24;
      return typeof mph==='function'?mph(d,h):mph;
    });
    return {lat:site.lat,lon:site.lon,km:0,speed:speeds.map(x=>x==null?null:x*1.609344),
      gust:speeds.map(x=>Math.max(15,x)*1.609344),direction:speeds.map(()=>270)};
  }
  const fc={init:'2026-12-31T12:00:00Z',fetched:'2026-12-31T22:24:00Z',hours:216,
    data:{a:cell(origin,a),b:cell(sameCell?origin:sites[1],b)},...run};
  return [sites,W.build(fc,sites,Date.parse(fc.fetched)),options];
}
test('the stay explanation keeps the exact dates after departure and all reasons',()=>{
  const [sites,m,opts]=scenario({a:13,b:d=>d<3?6:12,opts:{days:7,wait:2}});
  const alt=m.bySite.b.days;
  for(const [i,v] of [10,9.999,-10,-10.001,20].entries()){
    alt[i+3].comfort.daytime=m.bySite.a.days[i+3].comfort.daytime+v;
  }
  const plan=P.evaluate(sites,m,opts);
  const saved=JSON.stringify(plan);
  const facts=P.stayFacts(plan);
  assert.deepEqual(facts.days.map(d=>d.date),plan.dates.slice(2));
  assert.deepEqual(facts.days.map(d=>d.result),['win','other','other','loss','win']);
  assert.deepEqual([facts.wins,facts.needed,facts.threshold],[2,3,10]);
  assert.deepEqual(facts.misses,['daytime','general','hours','consistency','worse-day']);
  assert.equal(facts.hours,0);
  assert.equal(facts.requiredGain,15+plan.alternatives[0].cost);
  facts.misses.pop();
  assert.equal(JSON.stringify(plan),saved);
  for(const p of [null,{kind:'watch'},{kind:'unavailable'},P.evaluate(...scenario()),
      {...plan,version:1},{...plan,options:{...opts,arrival:{}}},{...plan,options:{...opts,road:{}}}]){
    assert.equal(P.stayFacts(p),null);
  }
});

test('a large gain on two dates alone explains a five-day stay and not a three-day stay',()=>{
  const args={a:14,b:d=>d<=2?5:14};
  const plan=P.evaluate(...scenario({...args,opts:{days:5}}));
  const facts=P.stayFacts(plan);
  assert.deepEqual(facts.misses,['consistency']);
  assert.equal(facts.hours,16);
  assert.equal(P.evaluate(...scenario(args)).kind,'move');
  for(let days=2;days<=7;days++){
    const x=P.stayFacts(P.evaluate(...scenario({a:12,b:12,opts:{days}})));
    assert.equal(x.needed,[2,2,3,3,4,4][days-2]);
    assert.equal(x.days.length,days);
  }
});

test('outings keep both hours on the selected date and remove travel only on day one',()=>{
  const [sites,m]=scenario({a:(d,h)=>h===9||h===11?8:12,b:(d,h)=>h>=12&&h<=14?9:9.01});
  const ds=m.bySite.a.days.slice(2,5).map(d=>d.date);
  const view=(setup,start)=>P.outing(...sites,m,ds,setup,start);
  assert.deepEqual(view().stay,{hours:6,opportunities:0});
  assert.deepEqual(view().early,{hours:9,opportunities:3});
  assert.deepEqual(view().late,{hours:6,opportunities:2});
  assert.deepEqual(view(13,12).early,{hours:8,opportunities:2});
  assert.deepEqual(view(13,13).early,{hours:8,opportunities:3});
  assert.deepEqual(view(13,13).late,view(13,13).early);
  assert.equal(view(13,14).early.opportunities,0);
  assert.deepEqual(P.outing(...sites,m,ds.slice(-1),17,15).early,{hours:0,opportunities:0});
  for(const [a,b] of [[8,15],[12,16],[18,9],[12,9.5],[null,12],['9',10]])assert.equal(view(a,b),null);
});

test('outings agree with planner totals on every setup and every two-hour start',()=>{
  const [sites,m,opts]=scenario({a:(d,h)=>h%3?8:14,b:(d,h)=>d===2||h<11?8:11});
  const p=P.evaluate(sites,m,{...opts,days:7,wait:2});
  for(let h=9;h<=17;h++){
    const plan=P.outdoorTime(p,h),dates=p.dates.slice(2);
    const v=P.outing(...sites,m,dates,h);
    assert.equal(v.stay.opportunities,plan.stay);
    assert.equal(v.early.opportunities,plan.high);
    assert.equal(v.early.hours,P.hourBalance(p,h).high);
    for(let t=9;t<=15;t++){
      const fixed=P.outing(...sites,m,dates,h,t);
      const count=side=>plan.rows.filter(r=>[t,t+1].every(x=>r[side].slots.includes(x))).length;
      assert.equal(fixed.stay.opportunities,count('stay'));
      assert.equal(fixed.late.opportunities,count('move'));
      assert.equal(fixed.early.hours,v.early.hours);
    }
  }
});

test('outing checks refuse stale, incomplete, shared, held and incompatible inputs',()=>{
  const [s,m]=scenario(),ds=m.bySite.a.days.slice(1,6).map(d=>d.date);
  for(const d of [[],ds.toReversed(),[ds[0],ds[0]],ds.slice(0,1).concat(ds.slice(2)),[m.bySite.a.days[0].date]])
    assert.equal(P.outing(...s,m,d),null);
  for(const more of [{stale:true},{warning:true},{bySite:{}}])assert.equal(P.outing(...s,{...m,...more},ds),null);
  assert.equal(P.outing(s[0],s[0],m,ds),null);
  assert.equal(P.outing(s[0],{...s[1],review:'hold'},m,ds),null);
  const [,shared]=scenario({sameCell:true});
  assert.equal(P.outing(...s,shared,ds),null);
  m.bySite.b.days[2].hours[12].score=null;
  assert.equal(P.outing(...s,m,ds),null);
  assert.ok(P.outing(...s,m,ds.slice(2)));
});

test('outings pair local dates when Baja clocks straddle midnight',()=>{
  const [s,m]=scenario({dest:{state:'BCS'},run:{fetched:'2027-01-01T07:30:00Z'}});
  const here=m.bySite.a.days,there=m.bySite.b.days;
  assert.notEqual(here[1].date,there[1].date);
  assert.equal(P.outing(...s,m,[here[1].date]),null);
  assert.ok(P.outing(...s,m,[there[1].date]));
  assert.equal(P.outing(...s,m,[there[7].date]),null);
});

test('a paid beach is optional after vetoing the last free drive and never inherits travel inputs',()=>{
  for(const scope of ['free','beach']){
    const [sites,model,options]=scenario({opts:{scope,wait:true,days:5}});
    const paid={...sites[1],id:'c',name:'C',fee_status:'paid',lat:30.4};
    sites.push(paid);
    model.bySite.c={...model.bySite.b,cell:'other'};
    const initial=P.evaluate(sites,model,options);
    const trip={origin:'a',destination:'b',date:initial.dates[1]};
    const road={...trip,blocked:true,km:92};
    const veto=P.evaluate(sites,model,{...options,road,drive:trip,arrival:{...trip,hour:14}});
    assert.equal(veto.kind,'stay');
    const copy=structuredClone(veto);
    const find=(p=veto)=>P.paidBackup(sites,model,p);
    assert.equal(find(initial),null);
    assert.equal(find({...veto,version:1}),null);
    assert.equal(find({...veto,options:{...veto.options,road:{...road,blocked:false}}}),null);
    assert.equal(P.paidBackup(sites,model,veto,new Set(['c'])),null);
    const backup=find();
    assert.equal(backup.lead.id,'c');
    assert.equal(backup.scope,scope==='free'?'all':'beach_all');
    assert.deepEqual(veto,copy);
    const next=P.evaluate(sites,model,{...options,scope:backup.scope,drive:{...trip,destination:'c'}});
    assert.equal(next.kind,'move');
    assert.deepEqual(next.dates,initial.dates);
    assert.equal(next.options.road,undefined);
    assert.equal(next.options.arrival,undefined);
    const add={...sites[1],id:'d',name:'D',lat:30.55};
    sites.push(add);
    model.bySite.d=model.bySite.b;
    const two=P.evaluate(sites,model,{...options,road});
    assert.equal(find(two),null);
    assert.equal(P.paidBackup(sites,model,two,new Set(['d'])).lead.id,'c');
  }
});
test('fee backup respects access, beach, forecast, travel and cost constraints',()=>{
  const [sites,model,options]=scenario({opts:{scope:'beach',sameCoast:true}});
  const p=P.evaluate(sites,model,options);
  const road={origin:'a',destination:'b',date:p.dates[0],km:null,blocked:true};
  const veto=P.evaluate(sites,model,{...options,road});
  const paid={...sites[1],id:'c',fee_status:'paid'};
  model.bySite.c=model.bySite.b;
  const test=(edit={},m=model)=>P.paidBackup([...sites,{...paid,...edit}],m,veto);
  assert.equal(test().lead.id,'c');
  for(const edit of [{lat:32},{shore:'other'},{review:'hold'},{kind:'overnight'},
      {fee_status:'unknown'},{fee_status:'variable'},{coast:'Gulf'}])assert.equal(test(edit),null);
  for(const edit of [{warning:true},{stale:true},{bySite:{...model.bySite,c:model.bySite.a}},
      {bySite:{...model.bySite,c:scenario({b:13})[1].bySite.b}}])assert.equal(test({},{...model,...edit}),null);
});
const earlierModel=opts=>scenario({...opts,run:{init:'2026-12-31T00:00:00Z',fetched:'2026-12-31T07:00:00Z'}})[1];
test('previous run checks the exact dates across midnight, with current distance and no reranking',()=>{
  const args=scenario(),model=args[1],p=P.evaluate(...args);
  const other=earlierModel({a:11});
  assert.notEqual(model.bySite.a.days[0].date,other.bySite.a.days[0].date);
  assert.deepEqual(P.repeatDrive(p,model,other),{pass:true,miss:null,net:24,gain:20});
  const road={origin:'a',destination:'b',date:p.dates[0],blocked:false,km:101};
  const q=P.evaluate(args[0],model,{...args[2],road});
  const before=JSON.stringify(q);
  assert.equal(q.kind,'move');
  assert.deepEqual(P.repeatDrive(q,model,other),{pass:false,miss:'daytime',net:24,gain:20});
  assert.equal(JSON.stringify(q),before);
  assert.equal(P.repeatDrive(q,model,earlierModel({a:7})).miss,'already-comfortable');
  assert(P.repeatDrive(P.issue(...args,model.fetched),model,other).unavailable);
});
test('previous forecast uses departure day, setup time and comfortable hours for the same destination',()=>{
  const args=scenario({opts:{wait:true,days:4}}),model=args[1],p=P.evaluate(...args);
  const other=earlierModel({a:(_,h)=>{
    const local=(h+12)%24;
    return local>=9&&local<14?5:local>=14&&local<17?23:13;
  }});
  assert.equal(P.repeatDrive(p,model,other).net,9);
  const arrival={origin:'a',destination:'b',date:p.dates[1],hour:17};
  const q=P.evaluate(args[0],model,{...args[2],arrival});
  assert.equal(q.kind,'move');
  const check=P.repeatDrive(q,model,other);
  assert.equal(check.net,1);
  assert.equal(check.miss,'travel');
  assert.equal(check.pass,false);
});
test('never compare incompatible runs, points, settings, hours or incomplete days',()=>{
  const args=scenario(),model=args[1],p=P.evaluate(...args);
  for(const change of [
    m=>m.init-=12*3600000,m=>m.fetched=model.fetched,m=>m.warning=true,m=>m.stale=true,
    m=>m.prefs.wind++,m=>delete m.bySite.a,m=>m.bySite.b.cell='shifted',
    m=>m.bySite.b.days[2].hours.pop(),m=>m.bySite.a.days[2].hours.forEach(h=>h.utc+=3600000),
    m=>m.bySite.b.days[2].hours[0].score=null
  ]){
    const other=earlierModel();
    change(other);
    assert(P.repeatDrive(p,model,other).unavailable);
    assert.equal(P.driveAgreement(p,model,other),null);
  }
  const next=scenario({run:{init:'2027-01-01T00:00:00Z',fetched:'2027-01-01T08:00:00Z'}})[1];
  assert.equal(P.repeatDrive(p,model,next,1).unavailable,'late');
  assert(P.repeatDrive(p,{...model,warning:true},earlierModel()).unavailable);
  assert(P.repeatDrive(p,model,null).unavailable);
  assert(P.repeatDrive(P.evaluate(...scenario({a:5})),model,earlierModel()).unavailable);
});

test('agreement keeps both limits, handles real travel entries and never edits a preview',()=>{
  const [sites,model,o]=scenario({opts:{direction:'south'}});
  const previous=earlierModel({a:12});
  const initial=P.evaluate(sites,model,o);
  const road={origin:'a',destination:'b',date:initial.dates[0],blocked:false};
  for(const [km,miss] of [[100,false],[101,true],[200,true]]){
    const plan=P.evaluate(sites,model,{...o,road:{...road,km}});
    const before=JSON.stringify(plan);
    const result=P.driveAgreement(plan,model,previous);
    assert.equal(result.current.km,200);
    assert.deepEqual(result.shared,{km:100,setup:17});
    assert.equal(result.distanceMiss,miss);
    assert.equal(result.setupMiss,false);
    assert.deepEqual([result.current.low,result.current.high],[16,24]);
    assert.equal(JSON.stringify(plan),before);
  }
  const stay=P.evaluate(sites,model,{...o,road:{...road,km:201}});
  assert.equal(P.driveAgreement(stay,model,previous),null);
  assert.equal(P.driveAgreement(P.issue(sites,model,o,model.fetched),model,previous),null);
  const failed=P.driveAgreement(initial,model,earlierModel({a:7}));
  assert.equal(failed.previous.miss,'already-comfortable');
  assert.equal(failed.shared,null);
  assert.equal(failed.previous.km,null);
  assert.equal(failed.previous.setup,null);
});

test('a direct pass can lack an acceptable whole road distance',()=>{
  const dest={lat:30.304};
  const [sites,model,o]=scenario({dest});
  const previous=earlierModel({a:10.339,dest});
  const p=P.evaluate(sites,model,o),alt=p.alternatives[0];
  assert.equal(P.minimumRoad(alt),34);
  const result=P.driveAgreement(p,model,previous);
  assert.deepEqual(result.shared,{km:null,setup:17});
  assert.equal(result.distanceMiss,false);
  const road={origin:'a',destination:'b',date:p.dates[0],km:34,blocked:false};
  assert(P.driveAgreement(P.evaluate(sites,model,{...o,road}),model,previous).distanceMiss);
});

test('an earlier time limit applies to the destination day after a delay',()=>{
  const [sites,model,o]=scenario({opts:{wait:true,days:4}});
  const other=earlierModel({a:(_,h)=>{
    const local=(h+12)%24;
    return local>=9&&local<14?5:local>=14&&local<17?23:13;
  }});
  const p=P.evaluate(sites,model,o);
  const result=P.driveAgreement(p,model,other);
  assert.equal(result.shared.setup,15);
  assert.equal(result.current.setup,17);
  assert.deepEqual([result.previous.low,result.previous.high],[1,9]);
  for(let hour=9;hour<=17;hour++){
    const arrival={origin:'a',destination:'b',date:p.dates[1],hour};
    const q=P.evaluate(sites,model,{...o,arrival});
    const joint=P.driveAgreement(q,model,other);
    assert.equal(joint.setupMiss,hour>15);
    assert.equal(joint.previous.low,18-hour);
    assert.equal(joint.previous.high,joint.previous.low);
    assert.equal(joint.current.low,P.travel(q.alternatives[0],3,hour).net);
    assert.equal(!joint.setupMiss,P.repeatDrive(q,model,other).pass);
  }
});

test('an explicit fee choice limits destinations, never the current camp',()=>{
  const cases={
    free_reported:['free','free_reported','beach'],free_verified:['free','free_verified','beach'],
    paid:['paid'],variable:['unclear'],unknown:['unclear']
  };
  for(const [fee_status,allowed] of Object.entries(cases)){
    for(const scope of Object.keys(W.feeFilters)){
      const result=P.evaluate(...scenario({dest:{fee_status},opts:{scope}}));
      assert.equal(result.kind,[...allowed,'all','beach_all'].includes(scope)?'move':'watch',fee_status+' '+scope);
    }
  }
  for(const scope of ['constructor','__proto__','',null,['paid']]){
    assert.equal(P.evaluate(...scenario({opts:{scope}})).kind,'unavailable');
  }
  for(const dest of [{shore:'other'},{review:'hold'},{kind:'host'}]){
    assert.equal(P.evaluate(...scenario({dest,opts:{scope:'beach_all'}})).kind,'watch');
  }
});

test('widening a fee search distinguishes free from uncertain and requires a separate action',()=>{
  for(const scope of ['paid','unclear','free_verified','beach_all']){
    const [sites,model,o]=scenario({dest:{shore:'other'},opts:{scope}});
    const plan=P.evaluate(sites,model,o);
    const [offer]=P.widen(sites,model,plan);
    assert.equal(plan.kind,'watch');
    assert.equal(plan.options.scope,scope);
    assert.equal(offer.scope,scope==='free_verified'?'free':'all');
    if(offer.scope==='all')assert.deepEqual([offer.unpaid,offer.paid,offer.count],[1,0,1]);
  }
});

test('a saved all-fees beach drive holds until the beach tag changes',()=>{
  const [sites,model,o]=scenario({dest:{fee_status:'paid'},opts:{scope:'beach_all'}});
  const plan=P.issue(sites,model,o,model.fetched);
  const entry={plan,checked:plan.init};
  assert.equal(plan.kind,'move');
  assert(P.validEntry(entry));
  assert.equal(P.assess(entry,sites,model,model.fetched).state,'held');
  sites[1]={...sites[1],shore:'other'};
  const check=P.assess(entry,sites,model,model.fetched);
  assert.equal(check.state,'access');
  assert.deepEqual(check.changes,[{id:'b',fields:['shore']}]);
  assert.equal(plan.target,'b');
});

function expect(kind,input) {
  const result=P.evaluate(...scenario(input));
  assert.equal(result.kind,kind);
  if(kind!=='unavailable')assert.equal(result.target,kind==='move'?'b':'a');
}

test('every multiday range compares only its selected dates and monitors the full plan',()=>{
  let count=0;
  for(let days=2;days<=7;days++)for(let skip=0;skip<=days-2;skip++){
    const wait=skip===1?true:skip||false;
    const [sites,model,opts]=scenario({
      a:d=>d<=skip?5:15,b:d=>d<=skip?19:5,opts:{days,wait}
    });
    const p=P.issue(sites,model,opts,model.fetched);
    assert(P.valid(JSON.parse(JSON.stringify(p))));
    assert.equal(p.kind,'move');
    assert.equal(P.departure(p),skip);
    assert.equal(P.remaining(p),days-skip);
    assert.equal(p.home.hours,0);
    assert.equal(p.alternatives[0].hours,8*(days-skip));
    assert.deepEqual(p.baseline.map(d=>d.site),p.dates.map((_,i)=>i<skip?'a':'b'));
    assert.deepEqual(P.daylight(p).map(d=>d.away),p.dates.map((_,i)=>i>=skip));
    assert.deepEqual(P.hourBalance(p).rows.map(r=>r.date),p.dates.slice(skip));
    const route={origin:'a',destination:'b',date:p.dates[skip]};
    const adjusted=P.issue(sites,model,{...opts,drive:route,road:{...route,km:50,blocked:false},
      arrival:{...route,hour:12}},model.fetched);
    assert(P.valid(adjusted));
    assert.equal(P.hourBalance(adjusted).high,8*(days-skip)-3);
    if(skip>1){
      const t=P.timing(adjusted);
      assert.deepEqual(t.selected,{low:8*days-3,high:8*days-3,status:'passes'});
      assert.equal(t.stay,8*skip);
      assert.equal(t.leave.status,'wind');
      assert.equal(P.evaluate(sites,model,{...opts,drive:{...route,date:p.dates[1]}}).kind,'unavailable');
      const broken=structuredClone(adjusted);
      broken.baseline[skip-1].site='b';
      assert(!P.valid(broken));
    }
    count++;
  }
  assert.equal(count,21);
});

test('reject malformed delays and leave at least two dates for the trip',()=>{
  for(const wait of [null,'2',-1,0,1,2.5,4,NaN,Infinity,{},[]])
    expect('unavailable',{opts:{days:5,wait}});
  const [sites,model,opts]=scenario({opts:{days:5,wait:2}});
  delete model.bySite.a.days[2].comfort;
  assert.equal(P.evaluate(sites,model,opts).kind,'unavailable');
});

test('a later tie resets the first evening with a lasting lead',()=>{
  const series=hours=>(d,h)=>h>=9&&h<9+hours[d-1]?6:14;
  const p=P.evaluate(...scenario({a:series([1,4,1]),b:series([3,2,5])}));
  const original=structuredClone(p);
  const result=P.hourBalance(p);
  assert.deepEqual(result.rows.map(r=>[r.stay,r.low,r.high]),[[1,0,3],[5,2,5],[6,7,10]]);
  assert.equal(result.earlyLead,p.dates[2]);
  assert.equal(result.lateLead,p.dates[2]);
  const fixed=P.hourBalance(p,10);
  assert.deepEqual(fixed.rows.map(r=>r.low-r.stay),[1,-1,3]);
  assert.equal(fixed.earlyLead,p.dates[2]);
  assert.equal(fixed.low,fixed.high);
  assert.deepEqual(p,original);
});

test('setup credit includes the selected hour, never the waiting date',()=>{
  const [sites,model,opts]=scenario({a:14,b:7,opts:{wait:true}});
  const p=P.issue(sites,model,opts,model.fetched);
  const bounds=P.hourBalance(p);
  assert.deepEqual(bounds.rows.map(r=>r.date),p.dates.slice(1));
  assert.equal(bounds.earlyLead,p.dates[1]);
  assert.equal(bounds.lateLead,p.dates[2]);
  for(let hour=9;hour<=17;hour++){
    const arrival={origin:'a',destination:'b',date:p.dates[1],hour};
    const trial=P.evaluate(sites,model,{...opts,arrival});
    const actual=P.hourBalance(trial);
    assert.equal(actual.rows[0].low,17-hour);
    assert.equal(actual.high,25-hour);
    assert.equal(actual.low-actual.stay,P.travel(trial.alternatives[0],2,hour).net);
    assert.equal(actual.low,P.timing(trial).wait.low);
  }
});

test('no lasting lead after a final tie and no invented setup history',()=>{
  const p=P.evaluate(...scenario({a:(d,h)=>d===2?5:14,b:(d,h)=>d===1?5:14}));
  assert.equal(P.hourBalance(p,9).earlyLead,null);
  assert.equal(P.hourBalance(p,17).lateLead,null);
  for(const h of [8,17.5,18,null,NaN])assert.equal(P.hourBalance(p,h),null);
  assert.equal(P.hourBalance({...p,alternatives:[]}),null);
  assert.equal(P.hourBalance({...p,options:{road:{blocked:true}}}),null);
  p.alternatives[0].daily[1].date=p.dates[0];
  assert.equal(P.hourBalance(p),null);
  p.alternatives[0].daily[1].date=p.dates[1];
  delete p.alternatives[0].firstComfort;
  assert.equal(P.hourBalance(p),null);
});

test('the best outdoor stretch is recalculated after setup and stays on its local date',()=>{
  const [sites,model,opts]=scenario({a:16,b:(d,h)=>d===1||d===2&&[9,10,11,13,14,15].includes(h)||
    d===3&&[9,11,13,15].includes(h)||d===4&&h===16?7:11,opts:{wait:true,days:4}});
  const p=P.issue(sites,model,opts,model.fetched);
  assert.equal(p.kind,'move');
  const saved=structuredClone(p);
  const all=P.outdoorTime(p);
  assert.deepEqual(all.rows.map(r=>r.date),p.dates.slice(1));
  assert.deepEqual(all.rows.map(r=>r.move.longest),[{start:9,end:12},{start:9,end:10},{start:16,end:17}]);
  assert.deepEqual([all.unknown,all.stay,all.low,all.high],[true,0,0,1]);
  assert.deepEqual(P.outdoorTime(p,10).rows[0].move.longest,{start:13,end:16});
  assert.equal(P.outdoorTime(p,14).low,1);
  assert.equal(P.outdoorTime(p,15).high,0);
  assert.equal(P.outdoorTime(p,17).rows[0].move.longest,null);
  for(let h=9;h<=17;h++){
    const {rows}=P.outdoorTime(p,h),balance=P.hourBalance(p,h);
    assert.equal(rows.flatMap(r=>r.move.slots).length,balance.low);
    assert.equal(rows.flatMap(r=>r.stay.slots).length,balance.stay);
  }
  assert.deepEqual(p,saved);
});

test('an unchanged net gain can conceal a complete change of hours',()=>{
  const [sites,m,opts]=scenario({a:18,b:(_,h)=>h>=9&&h<13?6:10,opts:{days:4,wait:true}});
  const p=P.issue(sites,m,opts,m.fetched);
  const day=slots=>p.dates.slice(1).map(date=>({date,slots,hours:slots.length}));
  const check={init:p.init+43200000,review:false,state:'full',daySlots:[day([]),day([13,14,15,16])],
    first:[9,9],required:3};
  const before=JSON.stringify([p,check]);
  const result=P.gainHours(p,check,9);
  assert.deepEqual([result.original,result.kept,result.added,result.lost],[12,0,12,0]);
  assert.deepEqual(result.rows[0],{date:p.dates[1],cells:[0,0,0,0,1,1,1,1],prior:[1,1,1,1,0,0,0,0]});
  assert.deepEqual(result.longest,{date:p.dates[1],start:13,end:17});
  for(const hour of [9,10,11,12,13,14,15,16,17]){
    const g=P.gainHours(p,check,hour);
    assert.equal(g.original,8+Math.max(0,13-hour));
    assert.equal(g.added,8+Math.min(4,17-hour));
    assert.equal(g.longest.date,p.dates[hour>13?2:1]);
  }
  assert.equal(before,JSON.stringify([p,check]));
});

test('gains exclude elapsed hours at each end and keep losses at home during setup',()=>{
  const [sites,m,opts]=scenario({a:(_,h)=>h<12?6:19,b:5});
  const p=P.issue(sites,m,opts,m.fetched);
  const days=s=>s.daily.map(({date,hours,slots})=>({date,hours,slots}));
  const check={init:p.init+43200000,review:false,state:'remaining',first:[10,11],
    required:3,daySlots:[days(p.home),days(p.alternatives[0])]};
  assert.equal(P.gainHours(p,check,10),null);
  const result=P.gainHours(p,check,14);
  assert.deepEqual(result.rows[0].cells,[0,-1,-1,0,0,1,1,1]);
  assert.deepEqual(result.rows[0].prior,result.rows[0].cells);
  assert.deepEqual([result.original,result.kept,result.added,result.lost],[13,13,13,2]);
  assert.deepEqual(result.longest,{date:p.dates[1],start:12,end:17});
  const empty={...check,daySlots:[days(p.home),days(p.home)]};
  assert.equal(P.gainHours(p,empty,14).longest,null);
  for(const change of [{state:'same'},{review:true},{init:p.init},{daySlots:null},{first:[10,18]},
                       {required:4},{init:Infinity},{init:p.init,trial:{same:true},daySlots:empty.daySlots}])
    assert.equal(P.gainHours(p,{...check,...change},14),null);
  for(const mutate of [
    q=>delete q.home.daily[2].slots,
    q=>q.home.firstComfort=[10,11,12],
    q=>q.alternatives[0].daily[0].slots.pop(),
    q=>q.home.hours++,
  ]){
    const q=structuredClone(p);
    mutate(q);
    assert.equal(P.gainHours(q,check,14),null);
  }
});

test('moving can swap a morning for an afternoon with no net gain',()=>{
  const [sites,model,opts]=scenario({a:(d,h)=>h<12?5:16,b:(d,h)=>h>=14?5:16,opts:{days:4,wait:true}});
  const p=P.issue(sites,model,opts,model.fetched);
  const before=structuredClone(p);
  const swaps=P.hourTradeoffs(p);
  assert.deepEqual(swaps.rows.map(r=>r.date),p.dates.slice(1));
  assert.deepEqual(swaps.rows[0].cells,[-1,-1,-1,0,0,1,1,1]);
  assert.deepEqual(swaps.rows[0].late,[-1,-1,-1,0,0,0,0,0]);
  assert.deepEqual(swaps.early,{added:9,lost:9});
  assert.deepEqual(swaps.late,{added:6,lost:9});
  assert.deepEqual(p,before);
});

test('setup losses include comfortable time at home even when both camps start calm',()=>{
  const [sites,model,opts]=scenario({a:(d,h)=>h<11?5:16,b:5,opts:{days:5}});
  const p=P.issue(sites,model,opts,model.fetched);
  const bounds=P.hourTradeoffs(p);
  assert.deepEqual(bounds.rows[0].cells,[0,0,1,1,1,1,1,1]);
  assert.deepEqual(bounds.rows[0].late,[-1,-1,0,0,0,0,0,0]);
  assert.deepEqual(bounds.early,{added:30,lost:0});
  assert.deepEqual(bounds.late,{added:24,lost:2});
  for(let hour=9;hour<=17;hour++){
    const trip=P.issue(sites,model,{...opts,arrival:{origin:p.home.id,destination:p.target,date:p.dates[0],hour}},model.fetched);
    const {rows,early,late}=P.hourTradeoffs(trip);
    assert(rows.every(r=>r.late===null));
    assert.deepEqual(early,late);
    assert.deepEqual(early,{added:24+17-Math.max(11,hour),lost:Math.min(2,hour-9)});
    assert.equal(early.added-early.lost,P.hourBalance(trip).low-P.hourBalance(trip).stay);
  }
  assert.equal(P.hourTradeoffs({...p,options:{road:{blocked:true}}}),null);
});

test('optional outdoor rows must agree with dates, counts and the original planned hours',()=>{
  const [sites,model,opts]=scenario({a:16,b:(d,h)=>h===12?10:5});
  const p=P.issue(sites,model,opts,model.fetched);
  for(const mutate of [
    plan=>delete plan.home.daily[2].slots,
    plan=>plan.alternatives[0].daily[2].slots[2]=12,
    plan=>plan.alternatives[0].daily[2].slots.pop(),
    plan=>plan.alternatives[0].daily[2].slots[2]=10,
  ]){
    const plan=structuredClone(p);
    mutate(plan);
    assert.equal(P.outdoorTime(plan),null);
    assert.equal(P.hourTradeoffs(plan),null);
    assert(P.valid(plan)&&P.hourBalance(plan));
  }
  assert.equal(P.outdoorTime(p,18),null);
  assert.equal(P.outdoorTime(p,9,{state:'unavailable'}),null);
  assert.equal(P.outdoorTime({...p,options:{road:{blocked:true}}}),null);
  assert.equal(P.outdoorTime({...p,alternatives:[]}),null);
});

test('all 256 outdoor patterns preserve the earliest longest stretch after every setup hour',()=>{
  for(let mask=0;mask<256;mask++){
    for(let start=9;start<=17;start++){
      const slots=Array.from({length:8},(_,i)=>9+i).filter(h=>h>=start&&mask&(1<<(h-9)));
      const expected=slots.flatMap(a=>slots.filter(b=>b>=a&&
        slots.indexOf(b)-slots.indexOf(a)===b-a).map(b=>({start:a,end:b+1})))
        .sort((a,b)=>(b.end-b.start)-(a.end-a.start))[0]??null;
      assert.deepEqual(W.longestStretch(slots),expected);
      const starts=slots.filter(h=>slots.includes(h+1)),groups=W.twoHourStarts(slots);
      assert.deepEqual(groups.flatMap(({first,last})=>Array.from({length:last-first+1},(_,j)=>first+j)),starts);
      assert(groups.every(({first,last},i)=>first>=start&&last<16&&first<=last&&
        (!i||groups[i-1].last+1<first)));
    }
  }
});

test('alternative gains use setup at that camp and retain the cost of backtracking',()=>{
  const [sites,model,options]=scenario({a:15,b:(d,h)=>h===9?7:10});
  const p=P.evaluate(sites,model,{...options,direction:'south'});
  assert.equal(p.kind,'move');
  const alt=p.alternatives[0],copy=structuredClone(p);
  assert.ok(alt.backtrack);
  const {limit,low,high,outcome,latest}=P.driveEstimate(alt,3);
  assert.deepEqual([low,high,outcome,latest],[2,3,'conditional',9]);
  assert.equal(P.driveEstimate(alt,3,limit,9).outcome,'enough');
  assert.equal(P.driveEstimate(alt,3,limit+1,9).outcome,'distance');
  assert.deepEqual(P.driveEstimate(alt,3,undefined,10),{limit,low:2,high:2,outcome:'hours',latest:9});
  for(const km of [1,NaN,'100',null,Infinity,50.5])assert.equal(P.driveEstimate(alt,3,km),null);
  for(const h of [null,'9',9.5,18])assert.equal(P.driveEstimate(alt,3,limit,h),null);
  assert.equal(P.driveEstimate({...alt,misses:['road']},3),null);
  assert.deepEqual(p,copy);
});

test('compare each wind choice with the exact trip after a day at home',()=>{
  const [sites,model,o]=scenario({a:14,b:8});
  const other={...sites[1],lat:30.5,id:'c'};
  sites.push(other);
  model.bySite.c=model.bySite.b;
  const opts={...o,wait:true};
  const p=P.evaluate(sites,model,opts),n=P.remaining(p);
  assert.equal(p.alternatives.length,2);
  assert.equal(n,2);
  for(const a of p.alternatives){
    const drive={origin:'a',destination:a.id,date:p.dates[1]};
    const {limit,low,high}=P.driveEstimate(a,n);
    assert.deepEqual([low,high],[8,16]);
    for(const km of [P.minimumRoad(a),limit,limit+1])for(let hour=9;hour<=17;hour++){
      const estimate=P.driveEstimate(a,n,km,hour);
      const actual=P.evaluate(sites,model,{...opts,drive,road:{...drive,km,blocked:false},arrival:{...drive,hour}});
      assert.equal(actual.alternatives[0].id,a.id);
      assert.equal(estimate.outcome==='enough',actual.kind==='move');
      assert.deepEqual([estimate.low,estimate.high],[25-hour,25-hour]);
    }
  }
});

test('nearby uses the fixed center regardless of result filters and never mutates the catalog',()=>{
  const [[a,b]]=scenario(), hidden={...b,review:'hold'};
  const sites=[b,a,hidden,{...a,lat:null}], copy=structuredClone(sites);
  assert.deepEqual(P.nearby(sites,a,25),[a]);
  assert.deepEqual(P.nearby([b,hidden],a,50),[b,hidden]);
  assert.deepEqual(P.nearby(sites,hidden,100),[]);
  assert.deepEqual(P.nearby(sites,null,50),[]);
  assert.deepEqual(P.nearby(sites,a,'50'),[]);
  assert.deepEqual(P.boundary(a,0),[]);
  assert.deepEqual(P.boundary({...a,lon:NaN},25),[]);
  assert.deepEqual(sites,copy);
});

test('nearby points count usable forecasts before the top three limit and skip shared points',()=>{
  const [[a,b],model]=scenario();
  const other={...b,lat:a.lat+1.125,coast:'Gulf'};
  const shared={...a,lat:30.4,id:'c'};
  const held={...b,id:'hold',review:'hold'};
  const group=[a,other,shared,held];
  model.bySite.c=model.bySite.a;
  model.bySite.hold=model.bySite.b;
  const inspect=(rows,r)=>P.searchPoints(rows,a,r,model,1,'daytime',3);
  const larger={radius:150,points:2,km:P.distance(a,other),coast:'Gulf'};
  assert.deepEqual(inspect(group,25),{camps:1,points:1,next:larger});
  assert.deepEqual(inspect(group,100),{camps:2,points:1,next:larger});
  assert.deepEqual(inspect(group,150),{camps:3,points:2});
  assert.deepEqual(inspect([other],100),{camps:0,points:0,next:{...larger,points:1}});
  assert.deepEqual(inspect([shared],100),{camps:1,points:1});
  for(const id of ['d','e']){
    model.bySite[id]={...model.bySite.a,cell:id};
    group.push({...a,id});
  }
  assert.deepEqual(inspect(group,150),{camps:5,points:4});
  assert.equal(W.shortlist(group,model,1,'daytime',3).picks.length,3);
});

test('expansion never offers an incomplete, paused or different-date comparison',()=>{
  const [[a,b],m]=scenario();
  const scope=(model,day=1,length=3)=>P.searchPoints([a,b],a,25,model,day,'general',length);
  assert.equal(scope(m,0),null);
  assert.equal(scope(m,7),null);
  assert.equal(scope({...m,warning:true}),null);
  assert.equal(scope({...m,stale:true}),null);
  assert.equal(scope(m).next.radius,50);
  const changed=structuredClone(m);
  changed.bySite.b.days[1].date='Different date';
  assert.deepEqual(scope(changed),{camps:1,points:1});
  m.bySite.b.days[3].hours[23].score=null;
  assert.deepEqual(scope(m),{camps:1,points:1});
  assert.equal(scope(m,1,2).next.radius,50);
  m.bySite.a.days[1].comfort.general=null;
  assert.equal(scope(m,1,1),null);
  assert.equal(P.searchPoints([a,b],a,25,m,1,'daytime',1).next.radius,50);
});

test('radius outline and search distance use the same scale in every direction',()=>{
  const [[a]]=scenario();
  for(const radius of P.radii){
    const ring=P.boundary(a,radius);
    assert.equal(ring.length,72);
    for(const p of ring)assert.ok(Math.abs(P.distance(a,p)-radius)<1e-8);
    const edge=a.lat+radius*180/(Math.PI*6371);
    const inside={...a,lat:edge-1e-8},outside={...a,lat:edge+1e-8};
    assert.deepEqual(P.nearby([inside,outside],a,radius),[inside]);
  }
});

test('compare tomorrow through day three across New Year without changing inputs',()=>{
  const args=scenario({b:d=>d>=1&&d<=3?7:25});
  const before=structuredClone(args);
  const result=P.evaluate(...args);
  assert.deepEqual([result.kind,result.target],['move','b']);
  assert.deepEqual(args,before);
});

test('small gains, an already comfortable camp or no extra comfortable hours favor staying',()=>{
  expect('stay',{a:11,b:9}); // 70 to 80
  expect('stay',{a:d=>[9,8,10,9][d]??9,b:5}); // mean 80, some windy hours
  expect('stay',{a:14,b:10}); // 55 to 75, still zero hours at 80+
  expect('stay',{a:22,b:(_,h)=>h===9?7:15}); // gains hours but still below 60
  expect('stay',{a:11,b:(_,h)=>h>=9&&h<17?7:17}); // poor General gain
});

test('one good day cannot carry the trip, and a single large loss vetoes the move',()=>{
  expect('stay',{a:15,b:d=>d===1?5:14}); // gains 50, 5, 5
  expect('move',{b:d=>d===3?15:5}); // gains 40, 40, -10
  expect('stay',{b:d=>d===3?16:5});
});

test('require at least one additional comfortable hour per day on average',()=>{
  const contrast=n=>({a:14,b:(d,h)=>h===9&&d<=n?9:10});
  expect('stay',contrast(2));
  expect('move',contrast(3));
});

test('range, distance cost and direction penalty are distinct',()=>{
  expect('watch',{opts:{radius:25}});
  expect('stay',{a:12.32,b:9}); // 16.6 < 15 + 0.05 * 33.36 km
  expect('move',{a:12.36,b:9});
  expect('move',{b:9,opts:{direction:'north'}});
  expect('stay',{b:9,opts:{direction:'south'}});
  expect('stay',{b:9,dest:{lat:29.7},opts:{direction:'north'}});
  expect('move',{opts:{direction:'south'}}); // 30 points clears the penalty
});

test('screen access, fees, beach status, coast and shared cells before comparing',()=>{
  for(const dest of [{review:'hold'},{review:'confirm_host'},{kind:'host'},{kind:'overnight'},
    {fee_status:'paid'},{fee_status:'variable'}]) expect('watch',{dest});
  expect('move',{dest:{kind:'campground',fee_status:'free_verified'},opts:{scope:'beach'}});
  expect('move',{dest:{fee_status:'paid'},opts:{scope:'all'}});
  expect('watch',{dest:{shore:'other'},opts:{scope:'beach'}});
  expect('watch',{dest:{coast:'Gulf'},opts:{sameCoast:true}});
  expect('watch',{sameCell:true});
});

test('offer one filter change at a time without editing the watch or saved choices',()=>{
  const [sites,model,opts]=scenario({dest:{fee_status:'paid'},opts:{scope:'beach',direction:'north',wait:true}});
  function add(id,lat,fee_status,shore='beach'){
    sites.push({...sites[1],id,lat,fee_status,shore});
    model.bySite[id]={...model.bySite.b,cell:id};
  }
  add('c',31.04,'free_reported');
  add('d',31.2,'free_verified');
  add('e',31.5,'free_reported');
  add('f',30.2,'variable');
  const watch=P.evaluate(sites,model,opts);
  const before=structuredClone(watch);
  assert.equal(watch.kind,'watch');
  const counts=offers=>offers.map(({lead,...details})=>details);
  assert.deepEqual(counts(P.widen(sites,model,watch)),[{radius:150,count:2},{scope:'all',count:2,paid:1}]);
  assert.deepEqual(watch,before);
  add('g',30.4,'free_reported','other');
  const next=P.evaluate(sites,model,opts);
  assert.deepEqual(counts(P.widen(sites,model,next)),[{radius:150,count:2},{scope:'free',count:1}]);
  for(const {count,radius,scope,lead} of P.widen(sites,model,next)){
    const changed=P.evaluate(sites,model,{...opts,...(radius?{radius}:{scope})});
    assert.equal(changed.alternatives.length,count);
    assert.deepEqual(lead,changed.alternatives[0]);
    assert.deepEqual(changed.dates,watch.dates);
    assert.equal(changed.options.wait,true);
    assert.equal(changed.options.direction,'north');
    assert.deepEqual(P.widen(sites,model,changed),[]);
  }
});

test('never widen beyond the coast, access, distance, cell or forecast screens',()=>{
  for(const input of [
    {dest:{fee_status:'paid',review:'hold'}},{sameCell:true,dest:{fee_status:'paid'}},
    {opts:{sameCoast:true},dest:{coast:'Gulf'}},{dest:{lat:33}},
    {b:(d,h)=>d===2&&h===13?null:7,dest:{fee_status:'unknown'}},
    {run:{failed:true}},{a:7},{b:7}
  ]){
    const args=scenario(input);
    assert.deepEqual(P.widen(args[0],args[1],P.evaluate(...args)),[]);
  }
  const args=scenario({opts:{scope:'all',radius:25},dest:{fee_status:'paid'}});
  const watch=P.evaluate(...args);
  const expanded=P.evaluate(args[0],args[1],{...args[2],radius:50});
  assert.deepEqual(P.widen(args[0],args[1],watch),[{radius:50,count:1,lead:expanded.alternatives[0]}]);
  args[1].stale=true;
  assert.deepEqual(P.widen(args[0],args[1],watch),[]);
});

test('offer shows the ranked alternative within that change, even if it loses',()=>{
  const [sites,model,opts]=scenario({a:13,b:16,dest:{lat:31,coast:'Gulf'}});
  const other=scenario({a:13,b:5,dest:{lat:32}})[1].bySite.b;
  sites.push({...sites[1],id:'further',lat:32},{...sites[1],id:'paid',fee_status:'paid',lat:30.2});
  model.bySite.further=other;
  model.bySite.paid={...other,cell:'paid'};
  const watch=P.evaluate(sites,model,opts);
  const [wider,fees]=P.widen(sites,model,watch);
  assert.equal(wider.radius,150);
  assert.equal(wider.lead.id,'b');
  assert.equal(wider.lead.coast,'Gulf');
  assert(wider.lead.misses.length);
  assert.equal(P.evaluate(sites,model,{...opts,radius:300}).target,'further');
  assert.equal(fees.lead.id,'paid');
  assert.deepEqual(fees.lead.misses,[]);
  assert.deepEqual(P.widen(sites,model,P.evaluate(sites,model,{...opts,sameCoast:true})),[]);
});

test('withhold decisions without a complete fresh forecast at the origin',()=>{
  expect('unavailable',{run:{failed:true}});
  expect('unavailable',{run:{fetched:'2027-01-01T12:00:00Z'}});
  expect('unavailable',{run:{hours:90}}); // truncated third full day
  expect('unavailable',{a:(d,h)=>d===2&&h===23?null:13});
  const args=scenario();
  delete args[1].bySite.a;
  assert.equal(P.evaluate(...args).kind,'unavailable');
});

test('exclude incomplete alternatives and never substitute a different local date',()=>{
  expect('watch',{b:(d,h)=>d===2&&h===10?null:7});
  // At this instant it is already Jan 1 in BCS, while BC is still on Dec 31.
  expect('watch',{dest:{state:'BCS'},run:{fetched:'2027-01-01T07:30:00Z'}});
});

const evidence={access_notes:'Use marked spaces',overnight_evidence:'Overnight van stay',
  fee_detail:'No charge reported',source_date:'2026-10-01',checked_on:'2026-12-01',
  source_url:'https://example.org/report',check_url:'https://example.org/check'};
const arrival={origin:'a',destination:'b',date:'Jan 1, 2027',hour:10};

test('arrival loses only earlier comfortable hours and preserves the full gross gain',()=>{
  const b=(d,h)=>(d===1?[9,11,14,16]:d===2?[12]:[]).includes(h)?7:10;
  const plan=P.evaluate(...scenario({a:14,b,dest:evidence}));
  const alt=plan.alternatives[0];
  assert.equal(plan.kind,'move');
  assert.deepEqual(alt.firstComfort,[9,11,14,16]);
  assert.deepEqual(alt.evidence,evidence);
  assert.deepEqual(plan.home.firstComfort,[]);
  for(const k of Object.keys(evidence))assert.equal(typeof plan.home.evidence[k],'string');
  for(const [hour,lost] of [[9,0],[11,1],[14,2],[15,3],[17,4]])
    assert.deepEqual(P.travel(alt,3,hour),{lost,net:5-lost,latest:14});
  assert.equal(alt.hoursGained,5);
  assert.equal(P.travel({...alt,firstComfort:undefined},3,12),null);
  assert.equal(P.travel(alt,3,18),null);
  assert.equal(P.setupCutoff(plan),14);
  assert.equal(P.setupCutoff(P.evaluate(...scenario())),null);
  assert.equal(P.setupCutoff(P.evaluate(...scenario({a:14,b,opts:{arrival}}))),null);
  assert.equal(P.setupCutoff(P.evaluate(...scenario({a:14,b,opts:{arrival:{...arrival,hour:15}}}))),null);
  assert.equal(P.setupCutoff(P.evaluate(...scenario({sameCell:true}))),null);
});

test('cutoff agrees with checking all nine setup hours for every first-day pattern',()=>{
  for(let mask=0;mask<256;mask++){
    const slots=Array.from({length:8},(_,i)=>9+i).filter(h=>mask&(1<<(h-9)));
    for(const days of [2,3,7])for(let surplus=0;surplus<=8;surplus++){
      const alt={firstComfort:slots,hoursGained:days+surplus};
      const plan={kind:'move',dates:Array(days),options:{},alternatives:[alt]};
      const later=alt.hoursGained-slots.length;
      const fits=h=>later+slots.filter(t=>t>=h).length>=days;
      const hours=Array.from({length:9},(_,i)=>9+i).filter(fits);
      assert.equal(P.setupCutoff(plan),fits(17)?null:hours.at(-1));
    }
  }
});

test('bind an arrival to this origin, qualifying destination and first local date',()=>{
  for(const edit of [{origin:'x'},{destination:'a'},{date:'Jan 2, 2027'},
    {hour:8},{hour:18},{hour:12.5},{hour:'10'}])
    expect('unavailable',{opts:{arrival:{...arrival,...edit}}});
  expect('unavailable',{opts:{arrival:null}});
  expect('unavailable',{a:11,b:9,opts:{arrival}}); // insufficient wind gain
  expect('unavailable',{sameCell:true,opts:{arrival}});
  for(const hour of [9,17])expect('move',{opts:{arrival:{...arrival,hour}}});
});

test('travel can veto the leading move without switching to a runner-up',()=>{
  const [sites,model,opts]=scenario({a:14,b:(_,h)=>h===9?7:9.1,dest:evidence});
  const [otherSites,other]=scenario({a:14,b:(_,h)=>h>=15?9:10.2,dest:{lat:30.5}});
  sites.push({...otherSites[1],id:'c',name:'C'});
  model.bySite.c=other.bySite.b;
  const initial=P.evaluate(sites,model,opts);
  assert.equal(initial.target,'b');
  assert.deepEqual(initial.alternatives.map(a=>a.misses),[[],[]]);
  assert.equal(P.evaluate(sites,model,{...opts,arrival:{...arrival,destination:'c'}}).kind,'unavailable');
  const plan=P.issue(sites,model,{...opts,arrival},model.fetched);
  assert.deepEqual([plan.kind,plan.target],['stay','a']);
  const best=plan.alternatives[0];
  assert.deepEqual([best.id,best.hoursGained,best.misses],['b',3,['travel']]);
  assert.ok(P.valid(plan));
  const early=P.issue(sites,model,{...opts,arrival:{...arrival,hour:9}},model.fetched);
  assert.deepEqual([early.kind,early.target],['move','b']);
  assert.ok(P.valid(early));
  for(const change of [
    p=>p.options.arrival.date=p.dates[1],
    p=>p.options.arrival.destination='c',
    p=>p.alternatives[0].firstComfort=[9,9],
    p=>p.alternatives[0].firstComfort=[17],
  ]){
    const broken=structuredClone(plan);
    change(broken);
    assert.equal(P.valid(broken),false);
  }
  const entry={plan,checked:plan.init};
  sites[1].access_notes='Parking no longer permitted';
  const changed=P.assess(entry,sites,model,model.fetched);
  assert.equal(changed.state,'access');
  assert.equal(changed.changedId,'b');
});

test('issued evidence stays frozen and material destination changes prompt review',()=>{
  const [sites,model,opts]=scenario({dest:evidence});
  const plan=P.issue(sites,model,opts,model.fetched);
  const entry={plan,checked:plan.init};
  const assess=edit=>P.assess(entry,[sites[0],{...sites[1],...edit}],model,model.fetched).state;
  for(const k of ['access_notes','overnight_evidence','fee_detail'])
    assert.equal(assess({[k]:'Changed'}),'access',k);
  assert.equal(assess({precision:'area'}),'access');
  assert.equal(assess({checked_on:'2026-12-30'}),'held');
  assert.deepEqual(P.destination(plan).evidence,evidence);
  const legacy=JSON.parse(JSON.stringify(plan));
  legacy.version=1;
  for(const s of [legacy.home,...legacy.alternatives]){
    delete s.evidence;
    delete s.firstComfort;
    for(const day of s.daily)delete day.slots;
  }
  for(const day of legacy.baseline)delete day.site;
  assert.ok(P.valid(legacy));
  assert.equal(P.setupCutoff(legacy),null);
  assert.equal(P.assess({plan:legacy,checked:legacy.init},sites,model,model.fetched).state,'held');
});

test('a destination access alert survives a road estimate and changes prompt review without moving the camp',()=>{
  const alert='Two entrances listed. Ask which gate is open.';
  const [sites,model,opts]=scenario({dest:evidence});
  const original=P.issue(sites,model,opts,model.fetched);
  const check=plan=>P.assess({plan,checked:plan.init},sites,model,model.fetched);
  assert.equal(original.kind,'move');
  assert.equal(check(original).state,'held');
  sites[1].access_alert=alert;
  assert.deepEqual(check(original).changes,[{id:sites[1].id,fields:['access_alert']}]);
  const input=original.alternatives[0];
  const road={origin:original.home.id,destination:input.id,date:original.dates[0],km:P.minimumRoad(input),blocked:false};
  const plan=P.issue(sites,model,{...opts,road},model.fetched);
  assert.equal(plan.kind,'move');
  assert.equal(plan.target,original.target);
  assert.equal(plan.options.road.km,road.km);
  assert.equal(check(plan).state,'held');
  sites[1].access_alert='';
  assert.equal(check(plan).state,'access');
  assert.equal(check(original).state,'held');
  assert.equal(P.destination(plan).evidence.access_alert,alert);
  for(const bad of [9,null,{},'x'.repeat(91)]){
    const corrupted=structuredClone(plan);
    P.destination(corrupted).evidence.access_alert=bad;
    assert.equal(P.valid(corrupted),false);
  }
});

test('a missing gust disqualifies the alternative or pauses the origin',()=>{
  const [sites,model,opts]=scenario();
  const data=Object.fromEntries(sites.map(s=>[s.id,{lat:s.lat,lon:s.lon,
    speed:Array(216).fill((s.id==='a'?13:7)*1.609344),gust:Array(216).fill(15*1.609344),
    direction:Array(216).fill(270)}]));
  const fc={init:new Date(model.init).toISOString(),fetched:new Date(model.fetched).toISOString(),
    hours:216,data};
  const decide=()=>P.evaluate(sites,W.build(fc,sites,model.fetched),opts).kind;
  assert.equal(decide(),'move');
  data.b.gust[model.bySite.b.days[1].hours[9].lead]=null;
  assert.equal(decide(),'watch');
  data.a.gust[model.bySite.a.days[2].hours[23].lead]=null;
  assert.equal(decide(),'unavailable');
});

test('waiting changes the departure and minimum stay without adding a date',()=>{
  const wind={a:d=>d===1?6:14,b:d=>d===1?16:7};
  const direct=P.evaluate(...scenario(wind));
  assert.equal(direct.kind,'stay');
  assert.deepEqual(P.timing(direct),{stay:8,leave:{low:16,high:16,status:'wind'},
    wait:{low:16,high:24,status:'passes'}});
  const args=scenario({...wind,opts:{wait:true}});
  const later=P.issue(...args,args[1].fetched);
  assert.ok(P.valid(later));
  assert.equal(later.kind,'move');
  assert.deepEqual(later.dates,direct.dates);
  assert.deepEqual(P.timing(later),P.timing(direct));
  assert.equal(later.home.hours,0);
  assert.equal(later.alternatives[0].wins,2);
  assert.deepEqual(later.baseline.map(d=>d.site),['a','b','b']);
  const changed=structuredClone(later);
  changed.baseline[0].site='b';
  assert.equal(P.valid(changed),false);
  expect('unavailable',{opts:{days:2,wait:true}});
  expect('unavailable',{opts:{wait:'yes'}});
  expect('unavailable',{opts:{wait:true,arrival}});
  expect('stay',{a:14,b:d=>d===2?7:14,opts:{wait:true}});
});

test('waiting counts home once and removes only missed slots on the new arrival date',()=>{
  const opts={wait:true,arrival:{...arrival,date:'Jan 2, 2027',hour:12}};
  const args=scenario({a:d=>d===1?6:14,b:(d,h)=>d===1?5:d===2&&h<13?7:10,opts});
  const decision=P.issue(...args,args[1].fetched);
  assert.ok(P.valid(decision));
  assert.equal(decision.kind,'stay');
  assert.deepEqual(decision.baseline.map(d=>d.site),['a','a','a']);
  assert.deepEqual(decision.alternatives[0].misses,['travel']);
  assert.deepEqual(P.timing(decision),{stay:8,leave:{low:9,high:9,status:'travel'},
    wait:{low:9,high:9,status:'travel'}});
  const early=P.evaluate(args[0],args[1],{...opts,origin:'a',arrival:{...opts.arrival,hour:11}});
  assert.equal(early.kind,'move');
  assert.equal(P.timing(early).wait.low,10);
  assert.equal(P.timing(early).wait.status,'passes');
  expect('watch',{b:(d,h)=>d===2&&h===11?null:7,opts:{wait:true}});
});

test('wind what-ifs shift gusts as well as speed and never select a runner-up',()=>{
  const [sites,model,options]=scenario({a:14,b:7});
  sites.push({...sites[1],id:'c',lat:30.6});
  model.bySite.c={...model.bySite.b,cell:'other'};
  model.bySite.a.km=2.3;
  const before=structuredClone(model);
  const p=P.issue(sites,model,options,model.fetched);
  assert.equal(p.target,'b');
  assert.deepEqual(p.alternatives.map(s=>s.misses),[[],[]]);
  // 9 mph would score 80, but a simultaneous 17 mph gust lowers that to 78.
  assert.deepEqual(p.windTest,{mph:2,km:[2.3,0],
    forecast:{low:16,high:24,result:'passes'},calmer:{low:16,high:24,result:'passes'},
    windier:{low:0,high:0,result:'hours'},split:{low:16,high:24,result:'passes'}});
  assert.ok(P.readableTest(p,p.windTest));
  assert.deepEqual(model,before);
  assert.deepEqual(p.baseline[0].hours.map(h=>h.score),Array(24).fill(90));
});

test('both one-sided examples can pass when 1 mph at each camp removes the entire hour gain',()=>{
  const plan=P.evaluate(...scenario({a:(d,h)=>h<13?10:18,b:(d,h)=>h<13?5:8}));
  const t=plan.windTest;
  // Four more comfortable hours each morning here, four fewer each afternoon there.
  assert.equal(t.calmer.result,'passes');
  assert.equal(t.windier.result,'passes');
  assert.deepEqual(t.split,{low:-4,high:0,result:'hours'});
  assert.equal(plan.kind,'move');
  assert.equal(plan.target,'b');
});

test('a calmer home can rule out a move even with identical hour gains',()=>{
  const plan=direction=>P.evaluate(...scenario({a:14,b:8,opts:{direction}}));
  const south=plan('south');
  assert.equal(south.kind,'move');
  assert.deepEqual(south.windTest.calmer,{low:16,high:24,result:'daytime'});
  assert.equal(plan('either').windTest.calmer.result,'passes');
  const calmer=P.evaluate(...scenario({a:11,b:5})).windTest.calmer;
  assert.deepEqual(calmer,{low:-8,high:0,result:'already-comfortable'});
});

test('setup time and the delayed first day apply to each case independently',()=>{
  const wind={a:d=>d===1?5:14,b:(d,h)=>d===1?16:h===9?6:7};
  const options={wait:true};
  const date='Jan 2, 2027';
  const get=hour=>P.evaluate(...scenario({...wind,opts:hour?{...options,arrival:{...arrival,date,hour}}:options}));
  assert.deepEqual(get().windTest.windier,{low:1,high:2,result:'conditional'});
  assert.deepEqual(get(9).windTest.windier,{low:2,high:2,result:'passes'});
  assert.deepEqual(get(12).windTest.windier,{low:1,high:1,result:'travel'});
  assert.deepEqual(get(12).windTest.forecast,{low:13,high:13,result:'passes'});
  assert.deepEqual(get(12).windTest.split,{low:13,high:13,result:'passes'});
  const change={...wind,b:(d,h)=>d===1?16:h===9?6:8,opts:{wait:true}};
  const delayed=P.evaluate(...scenario(change));
  assert.deepEqual(delayed.windTest.split,{low:1,high:2,result:'conditional'});
  change.opts.arrival={...arrival,date,hour:12};
  assert.deepEqual(P.evaluate(...scenario(change)).windTest.split,{low:1,high:1,result:'travel'});
  assert.equal(P.evaluate(...scenario(wind)).windTest,undefined);
});

test('wind examples keep a deadline through gaps, a delayed departure and a late setup',()=>{
  const wind={a:15,b:(d,h)=>d===2&&[10,14,16].includes(h)?6:7};
  const get=hour=>{
    const [sites,model,options]=scenario({...wind,opts:{wait:true,days:4}});
    if(hour)options.arrival={...arrival,date:model.bySite.a.days[2].date,hour};
    const plan=P.issue(sites,model,options,model.fetched);
    assert.equal(plan.kind,'move');
    return JSON.parse(JSON.stringify(plan));
  };
  for(const hour of [undefined,9,10,11,16,17]){
    const p=get(hour),copy=structuredClone(p);
    assert.deepEqual(P.windDeadlines(p,p.windTest,p.windSetup),{forecast:17,windier:10,calmer:17,split:17});
    assert.equal(p.windTest.windier.result,!hour?'conditional':hour<=10?'passes':'travel');
    assert.deepEqual(p,copy);
    assert(P.valid(p));
  }
});

test('wind examples distinguish the fixed floor, direct cost, backtracking and whole entries',()=>{
  const check=opts=>P.windRoads(P.evaluate(...scenario(opts)));
  assert.deepEqual(check({a:13,b:8}),{calmer:{reason:'direct'},windier:{reason:'floor'},split:{reason:'floor'}});
  const south=check({a:14,b:8,opts:{direction:'south'}});
  assert.deepEqual(south.calmer,{reason:'direct'});
  assert.deepEqual(south.windier,{reason:'backtrack'});
  const road={...arrival,km:34,blocked:false};
  assert.deepEqual(check({a:13.3375,b:8,dest:{lat:30.303},opts:{road}}).calmer,{reason:'whole'});
  assert.deepEqual(check({a:13.3375,b:8,dest:{lat:30.3},opts:{road}}).calmer,{reason:'road',km:33,by:17});
  assert.deepEqual(check({a:14,b:7,opts:{direction:'south',road:{...road,km:101}}}).calmer,
    {reason:'road',km:100,by:17});
});

test('a shorter road must still meet the hour and setup tests, with unrounded inclusive limits',()=>{
  const get=(km,hour)=>P.evaluate(...scenario({a:15.5,b:(d,h)=>d===1&&h<13?6:7,
    opts:{road:{...arrival,km,blocked:false},arrival:hour?{...arrival,hour}:undefined}}));
  assert.equal(get(336,10).windTest.windier.result,'passes');
  assert.equal(get(336,11).windTest.windier.result,'travel');
  for(const hour of [undefined,9,10])
    assert.deepEqual(P.windRoads(get(337,hour)).windier,{reason:'road',km:336,by:10});
  assert.deepEqual(P.windRoads(get(337,11)).windier,{reason:'setup'});
  const p=P.evaluate(...scenario({opts:{road:{...arrival,km:101,blocked:false}}}));
  assert.deepEqual(P.windRoads(p).windier,{reason:'also',other:'hours'});
  assert.deepEqual(P.windRoads(p).calmer,{reason:'road',km:100,by:17});
});

test('missing or inconsistent road details degrade to the original label without losing a saved plan',()=>{
  const [s,m,o]=scenario({opts:{road:{...arrival,km:101,blocked:false}}});
  const source=P.issue(s,m,o,m.fetched);
  for(const edit of [p=>delete p.windDistance,p=>delete p.windDistance.split,p=>delete p.windSetup,
      p=>p.windDistance.calmer.other='unknown',p=>p.windDistance.windier.other=null,
      p=>p.windDistance.calmer.slots=[9,9],p=>p.windDistance.windier.gain='12',
      p=>p.windDistance.split.gain=40,p=>p.windDistance.calmer.gain=20.05,p=>p.windDistance.calmer.hours--]){
    const p=JSON.parse(JSON.stringify(source));
    edit(p);
    const old=structuredClone(p);
    assert.equal(P.windRoads(p),null);
    assert(P.valid(p));
    assert.deepEqual(p,old);
  }
});

test('optional setup details cannot supply a deadline for an old, damaged or ineligible wind example',()=>{
  const [sites,model,options]=scenario({a:15,b:(d,h)=>[10,14].includes(h)?6:7});
  const plan=P.issue(sites,model,options,model.fetched);
  assert.equal(P.windDeadlines(plan,plan.windTest,plan.windSetup).windier,17);
  for(const mutate of [
    p=>delete p.windSetup,p=>delete p.windTest.split,p=>p.windSetup.windier.slots=[10,10],
    p=>p.windSetup.windier.slots=[10,17],p=>p.windSetup.forecast.gain--,
    p=>p.windSetup.calmer.slots=[],p=>p.windSetup.windier.gain=6.5,
    p=>p.windSetup.split.gain=25,p=>delete p.windSetup.windier
  ]){
    const p=structuredClone(plan);
    mutate(p);
    assert.equal(P.windDeadlines(p,p.windTest,p.windSetup),null);
    assert(P.valid(p));
  }
  const miss=P.evaluate(...scenario({a:14,b:8,opts:{direction:'south'}}));
  assert.equal(miss.windTest.calmer.result,'daytime');
  const limits=P.windDeadlines(miss,miss.windTest,miss.windSetup);
  assert.equal(limits.calmer,undefined);
  assert.equal(P.windDeadlines(miss,miss.windTest,miss.windSetup,18),null);
});

test('optional examples never displace the saved plan and are absent from watches or failed comparisons',()=>{
  const [sites,model,options]=scenario();
  const p=P.issue(sites,model,options,model.fetched);
  for(const corrupt of [t=>t.mph=3,t=>t.km=null,t=>t.calmer=null,t=>t.windier.high=999,
    t=>t.forecast.result='hours',t=>t.calmer.result='unknown',t=>t.split=null,
    t=>t.split.high=24.5,t=>t.split.result='unknown']){
    const copy=structuredClone(p);
    corrupt(copy.windTest);
    assert.equal(P.readableTest(copy,copy.windTest),false);
    assert.ok(P.valid(copy));
    assert.equal(P.assess({plan:copy,checked:p.init},sites,model,model.fetched).state,'held');
  }
  delete p.windTest.split;
  assert.ok(P.valid(p)&&P.readableTest(p,p.windTest));
  delete p.windTest;
  assert.ok(P.valid(p));
  assert.equal(P.readableTest(p,p.windTest),false);
  for(const input of [{a:6},{opts:{radius:10}},{sameCell:true},{run:{failed:true}},{b:null}]){
    assert.equal(P.evaluate(...scenario(input)).windTest,undefined);
  }
});

const road={origin:'a',destination:'b',date:'Jan 1, 2027',km:100,blocked:false};

test('test the proposed road against the Daytime cutoff without changing radius or runner-up',()=>{
  // 65 here, 85 there. Gain 20 pays for exactly 100 km without backtracking.
  const [sites,model,opts]=scenario({a:12,b:8,opts:{radius:50}});
  sites.push({...sites[1],id:'c',lat:30.4});
  model.bySite.c={...model.bySite.b,cell:'other'};
  const input=structuredClone({model,road});
  const pick=changes=>P.issue(sites,model,{...opts,road:{...road,...changes}},model.fetched);
  const at=pick({});
  assert.equal(at.kind,'move');
  assert.equal(P.roadLimit(at.alternatives[0]),100);
  assert.deepEqual(at.alternatives.map(a=>a.misses),[[],[]]);
  assert.equal(at.alternatives[0].cost,5);
  const stay=pick({km:101});
  assert.deepEqual([stay.kind,stay.target,stay.alternatives[0].id],['stay','a','b']);
  assert.deepEqual(stay.alternatives.map(a=>a.misses),[['road'],[]]);
  assert.equal(P.timing(stay).leave.status,'road');
  assert.equal(stay.windTest,undefined);
  const blocked=pick({km:null,blocked:true});
  assert.equal(blocked.kind,'stay');
  assert.equal(P.timing(blocked).wait.status,'blocked');
  assert.equal(blocked.alternatives[0].cost,.05*blocked.alternatives[0].km);
  for(const p of [at,stay,blocked]){
    assert.ok(P.valid(JSON.parse(JSON.stringify(p))));
    assert(p.baseline.every(d=>d.site===p.target));
  }
  assert.deepEqual({model,road},input);
});

test('road length can only add distance and must belong to the selected qualifying trip',()=>{
  for(const change of [{origin:'z'},{destination:'c'},{date:'Jan 2, 2027'},{km:0},{km:-1},
      {km:32},{km:65.5},{km:'80'},{km:NaN},{km:Infinity},{km:null},{blocked:1},{km:1e21}])
    expect('unavailable',{opts:{road:{...road,...change}}});
  expect('unavailable',{opts:{road:null}});
  expect('unavailable',{opts:{road},sameCell:true});
  expect('unavailable',{opts:{road},a:5});
  expect('unavailable',{opts:{road,wait:true}});
  const near=P.evaluate(...scenario({opts:{road:{...road,km:33}}})).alternatives[0];
  assert(near.km>33);
  assert.equal(near.cost,near.km*.05);
  const back=P.evaluate(...scenario({opts:{road,direction:'south'}}));
  assert.equal(back.alternatives[0].cost,10);
  assert.equal(P.roadLimit(back.alternatives[0]),200);
  assert.equal(P.roadLimit({...near,gain:15}),null);
  assert.equal(P.roadLimit(near,15+.05*84),84);
});

test('detours, local access and setup time can each veto a delayed move',()=>{
  const b=(d,h)=>h===9?7:9.1;
  const date='Jan 2, 2027';
  const get=(km,blocked,hour)=>{
    const opts={wait:true,arrival:{...arrival,date,hour},road:{...road,date,km,blocked}};
    const [sites,model,o]=scenario({a:14,b,opts});
    const p=P.issue(sites,model,o,model.fetched);
    assert.ok(P.valid(p));
    return p;
  };
  const near=get(50,false,9),late=get(50,false,10),far=get(300,false,9);
  assert.equal(near.kind,'move');
  assert.deepEqual(near.baseline.map(d=>d.site),['a','b','b']);
  assert.deepEqual(late.alternatives[0].misses,['travel']);
  assert.deepEqual(far.alternatives[0].misses,['road']);
  const all=get(300,true,10);
  assert.deepEqual(all.alternatives[0].misses,['blocked','road','travel']);
  assert.equal(all.kind,'stay');
  for(const change of [p=>p.options.road.date=p.dates[0],p=>p.options.road.destination='c',
    p=>p.options.road.km=50,p=>delete p.options.road,p=>p.alternatives[0].misses.pop(),
    p=>p.options.road.blocked=false,p=>p.alternatives[0].cost=0]){
    const bad=structuredClone(all);
    change(bad);
    assert.equal(P.valid(bad),false);
  }
});

test('wind scenarios recompute with the supplied trip distance',()=>{
  const get=opts=>P.evaluate(...scenario({a:14,b:8,opts}));
  assert.equal(get({}).windTest.calmer.result,'passes');
  assert.equal(get({road:{...road,km:110}}).windTest.calmer.result,'daytime');
});

test('show continuous hours at 80+ and prefer the earlier equal stretch',()=>{
  const [sites,m,o]=scenario({a:(_,h)=>[9,10,12,13].includes(h)?9:h===11?9.02:16,b:18});
  const preview=P.evaluate(sites,m,o);
  assert.equal(preview.kind,'stay');
  const days=P.daylight(preview,m);
  for(const d of days){
    assert.equal(d.away,false);
    assert.equal(d.comfortable,4);
    assert.deepEqual(d.longest,{start:9,end:11});
    assert.equal(W.hourLabel(d.scores[2]),'&lt;80');
  }
  const saved=P.issue(sites,m,o,m.fetched);
  assert.deepEqual(P.daylight(saved),days);
  const [a,b,c]=scenario({a:22,b:22,opts:{radius:25}});
  const watch=P.evaluate(a,b,c);
  assert.equal(watch.kind,'watch');
  assert.ok(P.daylight(watch,b).every(d=>d.comfortable===0&&!d.longest&&!d.away));
});

test('a delayed trip switches locations once and excludes only hours before setup',()=>{
  const [s,m,o]=scenario({a:16,b:5,opts:{wait:true}});
  const preview=P.evaluate(s,m,o);
  assert.equal(preview.kind,'move');
  const before=structuredClone(preview);
  const days=P.daylight(preview,m);
  assert.deepEqual(preview,before);
  assert.deepEqual(days.map(d=>[d.away,d.unknown,d.comfortable]),
    [[false,false,0],[true,true,8],[true,false,8]]);
  for(const hour of [9,12,17]){
    const options={...o,arrival:{...arrival,date:preview.dates[1],hour}};
    const plan=P.issue(s,m,options,m.fetched);
    const saved=JSON.parse(JSON.stringify(plan));
    assert.equal(saved.kind,'move');
    const rows=P.daylight(saved);
    assert.deepEqual(rows,P.daylight(P.evaluate(s,m,options),m));
    assert.ok(rows.every(r=>!r.unknown));
    assert.deepEqual(rows[1].scores,Array(hour-9).fill(null).concat(Array(17-hour).fill(100)));
    assert.deepEqual(rows[1].longest,hour===17?null:{start:hour,end:17});
    assert.deepEqual(rows.map(d=>d.comfortable),[0,17-hour,8]);
  }
});

test('a vetoed drive restores all hours here regardless of arrival time',()=>{
  const [s,m,o]=scenario({a:(_,h)=>h<11?7:17,b:5});
  const road={origin:'a',destination:'b',date:arrival.date,km:null,blocked:true};
  const stay=P.issue(s,m,{...o,road,arrival:{...arrival,hour:17}},m.fetched);
  assert.equal(stay.kind,'stay');
  const rows=P.daylight(stay);
  for(const r of rows){
    assert.equal(r.away,false);
    assert.deepEqual(r.longest,{start:9,end:11});
    assert.ok(r.scores.every(Number.isFinite));
  }
});

test('a saved chart never borrows scores or locations from a newer forecast',()=>{
  const [s,m,o]=scenario({a:14,b:5});
  const plan=P.issue(s,m,o,m.fetched);
  const data=P.daylight(plan);
  assert.equal(data[0].unknown,true);
  const fresh=scenario({a:5,b:15})[1];
  assert.deepEqual(P.daylight(plan,fresh),data);
  const legacy=structuredClone(plan);
  for(const day of legacy.baseline)delete day.site;
  assert.deepEqual(P.daylight(legacy),data);
  for(const change of [p=>delete p.baseline,p=>p.baseline[0].hours[9].hour=10,
      p=>p.baseline[0].hours[12].score=NaN,p=>p.baseline[0].hours[9].score=55,
      p=>p.baseline[0].site='a',p=>p.baseline[0].date='other']){
    const bad=structuredClone(plan);
    change(bad);
    assert.equal(P.daylight(bad,fresh),null);
  }
  const preview=P.evaluate(s,m,o);
  m.warning=true;
  assert.equal(P.daylight(preview,m),null);
  assert.equal(P.daylight(P.evaluate(s,m,o),m),null);
});

function pinPair(opts={}){
  const [[a,b],model]=scenario(opts);
  const pin={id:'camp-'+'a'.repeat(32),lat:a.lat,lon:a.lon,state:a.state};
  const local={...model,bySite:{[pin.id]:model.bySite.a}};
  const catalog={...model,bySite:{b:model.bySite.b}};
  const check=(setup,now=model.fetched)=>P.fromPin(pin,b,local,catalog,setup,now);
  return {pin,b,local,catalog,check};
}

test('a pin can compare five dates without qualifying as a destination or planner origin',()=>{
  const {pin,b,local,catalog,check}=pinPair({a:(d,h)=>h===9||h===11?9:10,b:(d,h)=>d>5||h>11?10:9});
  assert.equal(P.eligible(pin),false);
  assert.equal(P.outing(pin,b,catalog,['Jan 1, 2027']),null);
  const before=JSON.stringify([pin,b,local,catalog]);
  const r=check();
  assert.deepEqual(r.days.map(d=>d.day),['1','2','3','4','5']);
  assert.deepEqual(r.stay,{hours:10,opportunities:0});
  assert.deepEqual(r.early,{hours:15,opportunities:5});
  assert.deepEqual(r.late,{hours:12,opportunities:4});
  assert.deepEqual(check(10).early,{hours:14,opportunities:5});
  assert.deepEqual(check(11).early,{hours:13,opportunities:4});
  assert.deepEqual(check(12).late,r.late);
  assert.equal(before,JSON.stringify([pin,b,local,catalog]));
  for(const h of [null,8,18,9.5,'10'])assert.ok(check(h).reason);
  b.review='hold';
  assert.ok(check().reason);
});

test('pin comparison never mixes runs, clocks, preferences, missing hours or shared points',()=>{
  assert.match(pinPair({sameCell:true}).check().reason,/Same forecast point/);
  for(const side of ['local','catalog']){
    for(const status of ['missing','clock','invalid','failed','old','conflict','superseded','expired']){
      const pair=pinPair();
      pair[side].status=status;
      assert.ok(pair.check().reason);
    }
    for(const flag of [{warning:true},{stale:true},{prefs:{...W.defaults,gust:10}},{bySite:{}}]){
      const pair=pinPair();
      Object.assign(pair[side],flag);
      assert.ok(pair.check().reason);
    }
    const pair=pinPair();
    pair[side].init-=12*3600000;
    assert.match(pair.check().reason,side==='local'?/Update this pin/:/Update the atlas/);
    pair[side].init+=12*3600000;
    pair[side].status='due';
    assert.equal(pair.check().stay.hours,0);
    assert.ok(pair.check(12,pair.local.pause).reason);
    assert.ok(pair.check(12,pair.local.fetched-300001).reason);
    const d=Object.values(pair[side].bySite)[0].days[5];
    d.hours[12].score=null;
    assert.ok(pair.check().reason);
  }
});

test('pin tomorrow is matched by local calendar date including at separate midnights and clock changes',()=>{
  const pair=pinPair({a:7,b:7,dest:{state:'BCS'},run:{fetched:'2027-01-01T07:30:00Z'}});
  // BC is still on Dec 31. Jan 1 is already in progress at the destination.
  assert.match(pair.check().reason,/five complete/);
  const {pin,b,local,catalog}=pair;
  const reverse=P.fromPin(pin,b,{...local,bySite:{[pin.id]:catalog.bySite.b}},
    {...catalog,bySite:{b:local.bySite[pin.id]}},17,local.fetched);
  assert.equal(reverse.days[0].date,'Jan 2, 2027');
  assert.equal(reverse.early.hours,32);
  for(const [date,n] of [['2026-03-07',23],['2026-10-31',25]]){
    const r=pinPair({a:7,b:7,run:{init:date+'T12:00:00Z',fetched:date+'T21:30:00Z'}}).check(13);
    assert.equal(r.days[0].hours.length,n);
    assert.equal(r.stay.hours,40);
    assert.equal(r.late.hours,36);
  }
});

test('last setup for any additional hour uses the last affordable slot and treats ties as no gain',()=>{
  const [s,m]=scenario({a:(d,h)=>h===9||h===12?7:12,b:(d,h)=>h===9||h===13||h===16?7:12});
  for(let length=1;length<=7;length++){
    const dates=m.bySite.a.days.slice(1,1+length).map(d=>d.date);
    const expected=[9,13,16,17,17,17,17][length-1];
    for(let h=9;h<=17;h++){
      const r=P.outing(...s,m,dates,h,14);
      assert.equal(r.lastGain,expected);
      assert.equal(r.early.hours>r.stay.hours,h<=expected);
      assert.equal(P.outing(s[1],s[0],m,dates,h).lastGain,null);
    }
  }
});

test('road values work independently of any gain and always respect the direction and coast',()=>{
  const a={id:'a',coast:'Gulf'},b={id:'b',coast:'Pacific'},c={id:'c',coast:'Inland'};
  const x=[91,160,80,150],y=['endpoint','endpoint',20,'disconnected'];
  const layers={crossings:{'a|b':x},otherRoads:{'a|c':y}};
  assert.deepEqual(P.roadValues(layers,a,b),x);
  assert.deepEqual(P.roadValues(layers,a,c),y);
  assert.equal(P.roadTest(layers,a,b),null);
  assert.equal(P.roadValues(layers,b,a),null);
  assert.equal(P.roadValues(layers,a,{...b,coast:'Inland'}),null);
  assert.equal(P.roadValues({},a,c),null);
  for(const bad of [[1,2,3,4],[1,2,0,3],['endpoint',6,5,6],['bad',5,5,5],[0,0,0,1]]){
    assert.equal(P.roadValues({crossings:{'a|b':bad}},a,b),null);
  }
});
