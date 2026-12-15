// Offline synthetic cases for node --test research/test_planner.js.
const test = require('node:test');
const assert = require('node:assert/strict');
const W = require('./wind.js');
const P = require('./planner.js');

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
function expect(kind,input) {
  const result=P.evaluate(...scenario(input));
  assert.equal(result.kind,kind);
  if(kind!=='unavailable')assert.equal(result.target,kind==='move'?'b':'a');
}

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
