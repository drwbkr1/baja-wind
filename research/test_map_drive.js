'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const P=require('./planner.js'),D=require('./map_drive.js');

function example(wait=0){
  const dates=['first','second'],full=[...Array.from({length:wait},(_,i)=>'wait'+i),...dates];
  const daily=scores=>full.map((date,i)=>({date,daytime:i<wait?50:scores[i-wait]}));
  const alt={id:'other',cell:'A',km:40,misses:[],hoursGained:4,firstComfort:[9,11,13,14],
    gain:30,generalGain:16,wins:2,cost:2,daily:daily([75,85])};
  const p={kind:'move',dates:full,options:{wait,scope:'free',radius:100},
    home:{id:'here',hours:1,daily:daily([40,60])},target:'top',excluded:[{id:'fee',reason:'scope'}],
    alternatives:[{id:'top',cell:'B',misses:[]},alt]};
  const outing=hour=>({km:40,stay:{hours:1},late:{hours:1+alt.firstComfort.filter(h=>h>=(hour??17)).length},
    early:{hours:1+alt.firstComfort.filter(h=>h>=(hour??9)).length}});
  return {dates,p,alt,outing};
}

test('choosing a different camp carries only its own drive and setup',()=>{
  for(const wait of [0,1,2,5]){
    const {dates,p,alt,outing}=example(wait);
    const saved=JSON.stringify(p);
    for(const hour of [undefined,9,12,13,14,15,17]){
      const r=D.inspect(p,alt.id,dates,outing(hour),hour);
      assert.equal(r.code,'alternative');
      assert.equal(r.needed,2);
      assert.equal(r.hour,hour);
      assert.deepEqual(r.drive,{origin:'here',destination:'other',date:dates[0]});
      assert.equal(r.trial.latest,13);
      assert.equal(r.trial.outcome,hour===undefined?'conditional':hour<=13?'enough':'hours');
      assert.deepEqual(r.trial,P.driveEstimate(alt,2,undefined,hour));
    }
    assert.equal(JSON.stringify(p),saved);
  }
});

test('failed checks for a lower rank use the selected days and cost',()=>{
  const {dates,p,alt,outing}=example(2);
  alt.misses=['consistency','worse-day'];
  alt.wins=1;
  alt.daily[3].daytime=45;
  const r=D.inspect(p,alt.id,dates,outing());
  assert.equal(r.code,'consistency');
  assert.equal(r.facts.id,alt.id);
  assert.equal(r.facts.needed,2);
  assert.equal(r.facts.requiredGain,17);
  assert.equal(r.facts.days[1].date,'second');
  assert.equal(r.facts.days[1].gain,-15);
  assert.equal(r.drive,undefined);
  assert.equal(p.target,'top');
  assert.equal(p.kind,'move');
});

test('exclude fee mismatches and refuse stale, saved, unmatched and one-day inputs',()=>{
  const {dates,p,alt,outing}=example();
  const compare=(plan=p,span=dates,o=outing())=>D.inspect(plan,alt.id,span,o);
  assert.deepEqual(D.inspect(p,'fee',dates,outing()),{code:'scope',label:'Outside free preview'});
  for(const bad of [{},null,{...p,version:1},{...p,kind:'unavailable'}])assert.equal(compare(bad),null);
  for(const span of [['second'],['second','first'],null])assert.equal(compare(p,span),null);
  for(const o of [null,{...outing(),km:50},{...outing(),stay:{hours:2}},outing(15)])assert.equal(compare(p,dates,o),null);
  for(const key of ['arrival','road','drive'])assert.equal(compare({...p,options:{...p.options,[key]:{}}}),null);
  assert.equal(D.inspect(p,alt.id,dates,outing(10),8),null);
  assert.equal(D.inspect(p,'here',dates,outing()),null);
});
