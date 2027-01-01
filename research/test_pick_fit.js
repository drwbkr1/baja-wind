'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const {status,allFar,road,ends}=require('./pick_fit.js');
const P=require('./planner.js');

const dates=['a','b'];
function preview(){
  return {kind:'move',dates,home:{id:'here'},options:{radius:100,scope:'free'},
    target:'there',excluded:[{id:'far',reason:'radius'},{id:'paid',reason:'scope'}],
    alternatives:[{id:'there',cell:'A',misses:[]},{id:'peer',cell:'A',misses:[]},
      {id:'other',cell:'B',misses:[]},{id:'low',misses:['hours','consistency']}]};
}

test('current preview only, no results for saved, unknown, missing or incomplete comparisons',()=>{
  const p=preview();
  for(const bad of [null,{}, {...p,kind:'unavailable'}, {...p,version:1}, {...p,alternatives:null}])
    assert.equal(status(bad,'there',dates),null);
  for(const span of [null,[],['a'],['b','a'],['a','c']])assert.equal(status(p,'there',span),null);
  assert.equal(status(p,'unknown',dates),null);
});
test('a delayed departure compares only the exact local dates away',()=>{
  for(const wait of [true,2,5]){
    const p=preview();
    p.options.wait=wait;
    p.dates=[...Array(Number(wait)).fill('earlier'),...dates];
    assert.equal(status(p,'there',dates).code,'target');
    assert.equal(status(p,'there',p.dates),null);
  }
});
test('a shared forecast, another passing drive and the exact destination stay distinct',()=>{
  const p=preview();
  p.alternatives.reverse();
  assert.match(status(p,'peer',dates).label,/Shares/);
  assert.match(status(p,'other',dates).label,/Also passes/);
  assert.equal(status(p,'there',dates).code,'target');
  assert.equal(status(p,'other',dates).code,'alternative');
  assert.match(status(p,'there',dates,{caution:true}).label,/Check roads/);
  assert.equal(status({...p,kind:'stay'},'there',dates),null);
});
test('a radius warning always uses the current camp even when the map has another center',()=>{
  const p=preview(),elsewhere={otherCenter:true};
  assert.equal(status(p,'here',dates).label,'');
  assert.equal(status(p,'here',dates,elsewhere).label,'Current camp');
  assert.equal(status(p,'far',dates,elsewhere).label,'Over 100 km from camp');
  assert.equal(status(p,'paid',dates).label,'Outside free preview');
  p.options.scope='beach';
  assert.equal(status(p,'paid',dates).label,'Outside preview filter');
});
test('watch exclusions and the first reported miss come directly from the planner',()=>{
  const p=preview();
  p.kind='watch';
  for(const reason of ['shared-grid','access','coast','dates','forecast']){
    p.excluded=[{id:'x',reason}];
    assert.equal(status(p,'x',dates).code,reason);
  }
  p.kind='stay';
  p.excluded=[];
  assert.equal(status(p,'low',dates).code,'hours');
  for(const reason of ['already-comfortable','general','daytime','destination','consistency','worse-day']){
    p.alternatives=[{id:'x',misses:[reason,'hours']}];
    assert.equal(status(p,'x',dates).code,reason);
  }
  p.alternatives=[{id:'x',misses:['unknown']}];
  assert.equal(status(p,'x',dates),null);
});
test('only multiple distant cards can share a warning, including distant paid camps',()=>{
  const p=preview();
  const far={fit:status(p,'far',dates),km:100.1},paid={fit:status(p,'paid',dates),km:101};
  assert(allFar(p,[paid,far]));
  assert(!allFar(p,[far]));
  assert(!allFar(p,[far,{...paid,km:100}]));
  assert(!allFar(p,[far,{...paid,km:NaN}]));
  assert(!allFar(p,[far,{fit:null,km:120}]));
  assert(!allFar(null,[paid,far]));
});

test('card road evidence is specific to pins, distance, eligibility and estimate source',()=>{
  const p=preview(),sites=[p.home,...p.alternatives];
  for(const [i,s] of sites.entries()){
    Object.assign(s,{coast:'Gulf',state:'BC',lat:i,lon:i,km:90,gain:20,backtrack:false});
    s.pin=P.pin(s);
  }
  const layers={otherRoads:{},roadGaps:{}};
  for(const [id,km] of [['there',100],['peer',101],['low',105]]){
    layers.otherRoads['here|'+id]=Array(4).fill(km);
    layers.roadGaps['here|'+id]=Array(4).fill([1000*km,1000*km]);
  }
  const check=id=>road(p,id,layers,sites);
  assert.equal(check('there'),null);
  const warning=check('peer');
  assert.deepEqual(warning,{kind:'over',limit:100,shortest:101});
  const card=status(p,'peer',dates,{warning});
  assert.equal(card.code,'alternative');
  assert.match(card.label,/Same forecast.*over limit/);
  assert.equal(check('low'),null);
  assert.equal(check('unknown'),null);
  assert.equal(road(p,'peer',layers,sites.map(s=>s===p.home?{...s,lat:10}:s)),null);
  assert.equal(road(p,'peer',layers,sites.map(s=>s.id==='peer'?{...s,lon:20}:s)),null);
  assert.equal(road({...p,version:1},'peer',layers,sites),null);
  p.options.road={km:98};
  assert.equal(check('peer'),null);
});

test('an incomplete road record cannot imply four failures or a passing route',()=>{
  const p=preview();
  for(const kind of ['missing','surface','radius','both']){
    const result=status(p,'there',dates,{warning:{kind}});
    assert.equal(result.road,kind);
    assert.doesNotMatch(result.label,/over limit|Wind favors/);
  }
  assert.equal(status(p,'there',dates,{warning:{kind:'over'}}).road,'over');
  assert.equal(status(p,'low',dates,{warning:{kind:'over'}}).road,undefined);
});

test('only a matching pin and road radius can name the end to check',()=>{
  const p=preview(),a=p.alternatives[0],sites=[p.home,a];
  for(const [i,s] of sites.entries()){
    Object.assign(s,{coast:'Gulf',state:'test',lat:i,lon:i,km:90,gain:20,backtrack:false,precision:'area'});
    s.pin=P.pin(s);
  }
  const key='here|there',layers={roadEnds:{},otherRoads:{},roadGaps:{}};
  function set(start,destination,wide){
    layers.roadEnds={here:{vertex:start,line:start},there:{vertex:destination,line:destination}};
    layers.otherRoads[key]=['endpoint','endpoint',...wide];
    layers.roadGaps[key]=[null,null,...wide.map(n=>typeof n==='number'?[n*1000,n*1000]:null)];
    return ends(p,a,layers,sites);
  }
  assert.equal(set('wide','near',[100,101]).side,'start');
  assert.equal(set('near','wide',[99,100]).side,'destination');
  assert.equal(set('wide','wide',[101,102]).side,'both');
  assert.equal(road(p,'there',layers,sites).ends.outcome,'over');
  assert.equal(set('near','wide',[99,100]).outcome,'within');
  assert.equal(set('wide','near',[100,101]).outcome,'mixed');
  assert.equal(set('wide','near',[100,'disconnected']).outcome,'incomplete');
  assert.equal(set('outside','near',['endpoint','endpoint']).outcome,'unmatched');
  assert.equal(set('near','near',[100,102]),null);
  assert.equal(set('near','outside',[100,102]),null);
  assert.equal(set('wide','near',['endpoint','endpoint']),null);
  set('near','wide',[99,100]);
  assert.equal(ends(p,a,layers,[p.home,{...a,precision:'site'}]),null);
  assert.equal(ends(p,a,layers,[{...p.home,lat:5},a]),null);
  assert.equal(ends({...p,options:{road:{km:99}}},a,layers,sites),null);
  assert.equal(ends(p,a,{...layers,roadEnds:undefined},sites),null);
  layers.otherRoads[key][0]='disconnected';
  layers.otherRoads[key][1]='disconnected';
  assert.equal(ends(p,a,layers,sites),null);
});
