'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const F=require('./field_pins.js');
const pin={id:'camp-'+'a'.repeat(32),lat:26,lon:-112,state:'BCS',name:'Test camp',fee:'Free',
  setting:'Beach',cost:'',access:'',notes:'',verification:null};
const water={lat:26,lon:-112,id:F.key([-112,26])};
// The interface also decodes image bytes. This fixture tests the storage schema only.
const photo='data:image/jpeg;base64,/9j/2Q==';
const proof={photo,date:'2025-01-10',notes:'Seen'};
test('existing and private pins cover the entire closed radius independent of visibility',()=>{
  const area={point:[-112,26],radius_km:1};
  const distance=(a,b)=>{assert.deepEqual(a,{lat:26,lon:-112});return b.km};
  assert.ok(!F.covered(area,[],distance));
  assert.ok(!F.covered(area,[{km:1.01}],distance));
  assert.ok(F.covered(area,[{km:1.01},{km:1}],distance));
  assert.ok(F.covered(area,[{km:.2}],distance));
});
test('water identity follows its exact point and never an index',()=>{
  assert.throws(()=>F.validate(water));
  assert.doesNotThrow(()=>F.validate({...water,verification:proof}));
  assert.throws(()=>F.validate({...water,lon:-113,verification:proof}));
  assert.throws(()=>F.validate({...water,verification:null}));
  assert.notEqual(F.key([-112,26]),F.key([-112,26.001]));
});
test('no verification without photo, valid date and notes for either kind',()=>{
  assert.doesNotThrow(()=>F.validate(pin));
  for(const row of [pin,water]){
    assert.doesNotThrow(()=>F.validate({...row,verification:proof}));
    for(const edit of [{photo:null},{photo:'x'},{photo:'data:image/svg+xml,anything'},
      {date:'2025-02-29'},{date:'9999-01-01'},{notes:42},{url:'https://example.org'}]){
      assert.throws(()=>F.validate({...row,verification:{...proof,...edit}}));
    }
  }
});
test('private camp schema rejects unsupported data and rounds only the request',()=>{
  for(const edit of [{id:'camp-x'},{lat:NaN},{lon:110},{lat:'26'},{state:'other'},
    {fee:'other'},{name:' '},{verified:true},{notes:'a'.repeat(1501)}]){
    assert.throws(()=>F.validate({...pin,...edit}));
  }
  const spot={...pin,lat:26.113,lon:-112.259};
  assert.deepEqual(F.rounded(spot),[26.11,-112.26,[pin.id]]);
  assert.ok(!F.samePoint(spot,pin));
  assert.ok(F.samePoint(spot,{...spot,name:'Edited'}));
});
