'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const {status,allFar}=require('./pick_fit.js');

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
