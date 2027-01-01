// Invented manual measurements in fresh offline profiles. No real observations.
'use strict';
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const {resolve}=require('node:path');
const {pathToFileURL}=require('node:url');
const {execFileSync}=require('node:child_process');
const Log=require('./wind_log.js');
const file=pathToFileURL(resolve(__dirname,'../data/sites/index.html')).href;

async function exportLog(p,button='#logExport'){
  const task=p.waitForEvent('download');
  await p.click(button);
  const d=await task,chunks=[];
  for await(const piece of await d.createReadStream())chunks.push(piece);
  await d.delete();
  const data=JSON.parse(Buffer.concat(chunks));
  assert.equal(data.version,1);
  assert(data.rows.every(Log.valid));
  const program=[
    'import checkins,json,sys',
    'd=json.load(sys.stdin.buffer)',
    'rows=checkins.unique_reports([d,d])',
    'assert len(rows)==len(d["rows"])',
    'for r in rows:',
    '    if "meter" in r: print(checkins.meter_timing(r),checkins.meter_mph(r["meter"]))'
  ].join('\n');
  const py=execFileSync('python',['-S','-c',program],{cwd:__dirname,encoding:'utf8',input:JSON.stringify(data)});
  const answers=py.trim().split('\n');
  const measured=data.rows.filter(r=>r.meter);
  assert.equal(answers.length,measured.length);
  measured.forEach((r,i)=>{
    const [timing,mph]=answers[i].split(' ');
    assert.equal(timing,Log.meterTiming(r));
    assert.ok(Math.abs(+mph-Log.meterMph(r.meter))<1e-10);
  });
  return data.rows;
}

async function check(browser,width){
  const touch=width<740;
  const p=await browser.newPage({offline:true,hasTouch:touch,timezoneId:'Asia/Tokyo',
    permissions:[],viewport:{width,height:width===320?640:850}});
  p.setDefaultTimeout(9500);
  const errors=[];
  p.on('pageerror',e=>errors.push(e.message));
  p.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('Network request')});
  const tap=q=>touch?p.tap(q):p.click(q);
  const open=async()=>{await tap('#guide > summary');await tap('#openLog')};
  const tick=minute=>p.evaluate(m=>{
    window.meterClock=window.h0+m*60000;
    document.dispatchEvent(new Event('visibilitychange'));
  },minute);
  const fit=()=>p.evaluate(()=>['logDialog','meterPanel','logForm','logResult','logEntries'].every(k=>
    $(k).scrollWidth<=$(k).clientWidth+1));
  const rows=()=>p.evaluate(()=>WindLog.book(()=>localStorage).read().rows);
  const save=async()=>{await tap('#saveLog');await p.waitForSelector('#logResult')};
  const start=async()=>{
    await tap('#logForm [value=tolerable]');
    await p.selectOption('#logShelter','open');
    await tap('#addMeter');
  };
  await p.goto(file);
  await p.evaluate(()=>Pins.ready());
  const {id,h0}=await p.evaluate(()=>{
    window.h0=(Math.floor(Date.parse(fileForecast.fetched)/3600000)+1)*3600000;
    if(h0+3600000>=Date.parse(fileForecast.init)+86400000)throw Error('Need two usable check-in hours');
    window.meterClock=h0+20*60000;
    Date.now=()=>meterClock;
    checkClock();
    return {id:sites.find(s=>Planner.eligible(s)&&s.state==='BCS').id,h0};
  });
  await p.selectOption('#home',id);
  const before=()=>p.evaluate(()=>JSON.stringify([home?.id,prefs,localStorage.getItem('baja.wind.plans.v1'),
    localStorage.getItem(profileKey),fileForecast.init]));
  const baseline=await before();
  await open();
  assert(!await p.isVisible('#meterPanel'));
  await tap('#meterGuide summary');
  await p.waitForSelector('#meterSchedule');
  assert(!await p.isVisible('#meterChoose'));
  const original=await p.evaluate(()=>{
    const s=sites.find(s=>s.id===$('logCamp').value);
    const ref=Date.parse(asof+'Z')<=Date.now()&&stations[s.nearest_recent];
    return ref?{name:ref.name,minute:ref.agency==='SMN'?40:45}:null;
  });
  assert.equal(await p.inputValue('#meterMark'),'');
  assert((await p.innerText('#meterReference')).includes(original?.name??'No station reference'));
  assert((await p.innerText('#meterTarget')).includes(':'+(original?.minute??45)));
  await p.selectOption('#meterMark','40');
  await tick(40);
  assert.match(await p.innerText('#meterTarget'),/Target minute now .*:40/);
  assert.match(await p.innerText('#meterStart'),/:30/);
  await tick(41);
  assert.match(await p.innerText('#meterTarget'),/Aim for .*:40/);
  await tick(20);
  await p.selectOption('#meterMark','45');
  assert.match(await p.innerText('#meterTarget'),/Aim for .*:45/);
  assert.match(await p.innerText('#meterStart'),/:35/);
  assert.equal(await p.inputValue('#meterLength'),'600');
  await p.selectOption('#meterLength','1800');
  assert.match(await p.innerText('#meterStart'),/:15 .*full 30 minutes/);
  assert(await p.isVisible('#meterNext'));
  assert.match(await p.innerText('#meterNextStart'),/Start .*:15/);
  assert.match(await p.innerText('#meterNextTarget'),/Read .*:45/);
  assert(await fit());
  await p.selectOption('#logCamp','');
  assert(await p.isVisible('#meterChoose'));
  assert(!await p.isVisible('#meterSchedule'));
  const bc=await p.evaluate(()=>sites.find(s=>Planner.eligible(s)&&s.state==='BC').id);
  await p.selectOption('#logCamp',bc);
  assert.equal(await p.inputValue('#meterMark'),'');
  await p.selectOption('#meterMark','45');
  const at=async ms=>p.evaluate(t=>{
    window.meterClock=t;
    dispatchEvent(new Event('pageshow'));
  },ms);
  // Device time is Tokyo. Both times must use the camp clock, even on the
  // dates when one hour repeats or vanishes in northern Baja.
  for(const minute of [40,45]){
    await p.selectOption('#meterMark',String(minute));
    for(const length of [1,2,5,10,15,30]){
      await p.selectOption('#meterLength',String(length*60));
      const from=Date.UTC(2026,11,31,23,minute-length);
      await at(from-1);
      assert.match(await p.innerText('#meterStart'),/^Start at /);
      for(const ms of [from,from+59999]){
        await at(ms);
        assert.equal(await p.innerText('#meterStart'),'Start now and read after '+length+
          (length===1?' minute.':' minutes.'));
        assert(!await p.isVisible('#meterNext'));
      }
      await at(from+60000);
      assert.equal(await p.innerText('#meterCondition'),'If already running');
      assert(await p.isVisible('#meterNext'));
      assert.equal(await p.innerText('#meterNextStart'),'Start · 4:'+(minute-length)+' PM GMT-8');
      assert.equal(await p.innerText('#meterNextTarget'),'Read · 4:'+minute+' PM GMT-8');
      assert.match(await p.innerText('#meterNextDay'),/Dec 31, 2026 local .*2027-01-01 00:/);
      assert(await fit());
      await at(Date.UTC(2026,11,31,23,minute,59,999));
      assert(await p.isVisible('#meterNext'));
      await at(Date.UTC(2026,11,31,23,minute+1));
      assert(!await p.isVisible('#meterNext'));
      assert.equal(await p.innerText('#meterCondition'),'');
      assert.equal(await p.innerText('#meterTarget'),'Aim for · 4:'+minute+' PM GMT-8');
    }
  }
  await p.selectOption('#meterLength','600');
  await at(Date.UTC(2027,0,1,7,38));
  assert.match(await p.innerText('#meterNextDay'),/Jan 1, 2027 local .*2027-01-01 08:45 UTC/);
  assert.match(await p.innerText('#meterNextStart'),/12:35 AM GMT-8/);
  await p.selectOption('#meterLength','300');
  assert(!await p.isVisible('#meterNext'));
  await p.selectOption('#meterMark','40');
  assert(await p.isVisible('#meterNext'));
  await p.selectOption('#meterLength','600');
  await p.selectOption('#meterMark','45');
  await at(Date.UTC(2026,2,8,9,38));
  assert.match(await p.innerText('#meterTarget'),/1:45 AM GMT-8/);
  assert.match(await p.innerText('#meterNextStart'),/3:35 AM GMT-7/);
  await at(Date.UTC(2026,10,1,8,45,59));
  assert.match(await p.innerText('#meterTarget'),/Target minute now .*1:45 AM GMT-7/);
  assert.match(await p.innerText('#meterNextTarget'),/1:45 AM GMT-8/);
  assert.match(await p.innerText('#meterNextDay'),/2026-11-01 09:45 UTC/);
  await at(Date.UTC(2026,10,1,8,46));
  assert.match(await p.innerText('#meterTarget'),/Aim for .*1:45 AM GMT-8/);
  await at(Date.UTC(2026,11,31,23,59));
  assert.match(await p.innerText('#meterDay'),/Dec 31, 2026 local .*2027-01-01 00:45 UTC/);
  await p.selectOption('#logCamp',id);
  assert.equal(await p.inputValue('#meterMark'),'');
  await p.selectOption('#meterMark','45');
  assert.match(await p.innerText('#meterTarget'),/5:45 PM GMT-7/);
  await at(Date.UTC(2027,0,1,6,38));
  assert.match(await p.innerText('#meterNextStart'),/12:35 AM GMT-7/);
  assert.match(await p.innerText('#meterNextDay'),/Jan 1, 2027 local .*2027-01-01 07:45 UTC/);
  await tick(20);
  assert.equal((await rows()).length,0);
  await start();
  assert(!await p.isVisible('#meterGuide'));
  assert(!await p.isVisible('#meterHint'));
  assert.equal(await p.inputValue('#meterPeriod'),'');
  await p.selectOption('#meterPeriod','1800');
  assert.match(await p.innerText('#meterHint'),/previous hour/);
  await p.selectOption('#meterPeriod','0');
  assert(!await p.isVisible('#meterHint'));
  await p.selectOption('#meterPeriod','');
  assert(await p.isDisabled('#logCamp'));
  assert(await fit());
  await p.fill('#meterSpeed','4.1');
  await tap('#saveLog');
  assert.equal((await rows()).length,0); // No unit selected.
  await p.selectOption('#meterUnit','m/s');
  await p.fill('#meterPeak','8.8');
  await tap('#saveLog');
  assert.match(await p.innerText('#logError'),/period/);
  await p.selectOption('#meterPeriod','600');
  assert.match(await p.innerText('#meterHint'),/Average from .*:10 .*Save before/);
  await p.fill('#meterPeak','3');
  await tap('#saveLog');
  assert.match(await p.innerText('#logError'),/lower/);
  await p.fill('#meterPeak','8.8');
  await p.fill('#meterHeight','2');
  await p.fill('#meterFrom','330');
  await p.fill('#meterName','Meter <img>');
  assert.equal(await p.inputValue('#meterExposure'),'');
  await p.selectOption('#meterExposure','sheltered');
  await tick(19);await tap('#saveLog');
  assert.match(await p.innerText('#meterHint'),/earlier than the reading/);
  assert.match(await p.innerText('#logError'),/clock changed/);
  assert.equal(await p.inputValue('#logReason'),'');
  await p.selectOption('#logReason','planned');
  await tick(23);await save();
  const [first]=await rows();
  assert.equal(first.reason,'planned');
  assert.equal(first.shelter,'open');
  assert.equal(first.meterExposure,'sheltered');
  assert.match(await p.innerText('#logResult'),/You · Tolerable · Open/);
  assert.match(await p.innerText('#logResult'),/At meter · Well sheltered/);
  assert.equal(Log.meterTiming(first),'within_hour');
  assert.equal(Date.parse(first.recorded),h0+23*60000);
  assert.deepEqual(first.meter,{version:1,speed:4.1,unit:'m/s',observed:new Date(h0+20*60000).toISOString(),
    seconds:600,heightM:2,fromDeg:330,peak:8.8,instrument:'Meter <img>'});
  assert.match(await p.innerText('#logResult'),/4.1 m\/s \(9.2 mph\)/);
  assert.equal(await p.locator('#logResult img').count(),0);
  assert.equal(first.match,'active');
  assert(await p.evaluate(r=>{
    const g=fileForecast.data[r.camp.id],i=(h0-Date.parse(fileForecast.init))/3600000;
    const expected=Wind.scoreHour({speed:g.speed[i]/1.609344,gust:g.gust[i]/1.609344},prefs);
    return r.wind.score===expected&&r.wind.speedKmh===g.speed[i]&&r.wind.fromDeg===g.direction[i];
  },first));
  await tap('#newLog');
  assert(!await p.isDisabled('#logCamp'));
  assert(!await p.isVisible('#meterPanel'));
  await tick(59);await start();
  assert.equal(await p.inputValue('#meterExposure'),'');
  assert.equal(await p.inputValue('#meterName'),'');
  assert.equal(await p.inputValue('#meterUnit'),'');
  await p.fill('#meterSpeed','0');await p.selectOption('#meterUnit','kn');
  await p.selectOption('#meterPeriod','60');
  await tick(61);
  assert.match(await p.innerText('#meterHint'),/hour ended/);
  await save();
  assert.match(await p.innerText('#logResult'),/Outside the check-in hour/);
  assert.match(await p.innerText('#logResult'),/At meter · Shelter unknown/);
  assert(!Object.hasOwn((await rows())[0],'meterExposure'));
  assert.equal(Log.meterTiming((await rows())[0]),'cross_hour');
  await tap('#newLog');await start();await p.fill('#meterSpeed','12');
  await p.selectOption('#meterExposure','open');
  await tap('#dropMeter');await tick(63);await save();
  assert(!Object.hasOwn((await rows())[0],'meter'));
  assert(!Object.hasOwn((await rows())[0],'meterExposure'));
  assert.equal(await before(),baseline);
  // A reload discards the page's Date.now override. Keep the private pin
  // trial independent of the real minute at which the suite happens to run.
  await p.addInitScript(first=>{
    window.h0=first;
    window.meterClock=first+65*60000;
    Date.now=()=>window.meterClock;
  },h0);
  await p.reload();await p.evaluate(()=>Pins.ready());await open();await tap('#logHistory summary');
  assert.equal(await p.evaluate(()=>Date.now()),h0+65*60000);
  assert(await fit());
  const old=await exportLog(p);
  assert.equal(old.length,3);
  assert.deepEqual(old.find(r=>r.id===first.id),first);
  await tap('#closeLog');await tap('#myPins');await tap('#pinType');
  for(const [k,v] of Object.entries({name:'Offline test',lat:'26.2',lon:'-112'}))
    await p.fill('#pinBody [name='+k+']',v);
  await tap('#pinSave');await tap('#pinLog');
  await tap('#meterGuide summary');
  await p.waitForSelector('#meterSchedule');
  assert.equal(await p.inputValue('#meterMark'),'');
  const nearest=await p.evaluate(()=>{
    if(Date.parse(asof+'Z')>Date.now())return null;
    const pin=Pins.list()[0];
    return Object.values(stations).sort((a,b)=>Planner.distance(pin,a)-Planner.distance(pin,b))[0]??null;
  });
  assert((await p.innerText('#meterReference')).includes(nearest?.name??'No station reference'));
  assert((await p.innerText('#meterTarget')).includes(nearest?.agency==='SMN'?':40':':45'));
  await p.selectOption('#meterMark','40');
  await tick(24*60+5);
  if(nearest)assert.match(await p.innerText('#meterReference'),/Archived station/);
  assert.match(await p.innerText('#meterTarget'),/:40/);
  await tick(121);
  await start();
  await p.selectOption('#meterPeriod','120');
  assert.match(await p.innerText('#meterHint'),/previous hour/);
  await tap('#dropMeter');
  await tick(122);
  await tap('#addMeter');
  await p.fill('#meterSpeed','16');await p.selectOption('#meterUnit','km/h');
  await p.selectOption('#logShelter','sheltered');
  await p.selectOption('#meterExposure','open');
  await p.selectOption('#meterPeriod','120');
  assert.match(await p.innerText('#meterHint'),/Save before/);
  await p.evaluate(()=>{
    const put=Storage.prototype.setItem;
    window.restoreWrites=()=>{Storage.prototype.setItem=put};
    Storage.prototype.setItem=function(k,v){
      if(k.startsWith(WindLog.prefix))throw Error('Storage full');
      put.call(this,k,v);
    };
  });
  await save();
  assert.match(await p.innerText('#logStorage'),/tab only/);
  assert.match(await p.innerText('#logResult'),/No matching forecast/);
  assert.equal(await p.evaluate(()=>Pins.list()[0].verification),null);
  await tap('#logHistory summary');
  const four=await exportLog(p);
  assert.equal(four.length,4);
  const report=four.find(r=>r.camp.precision==='pin');
  assert.equal(Date.parse(report.meter.observed),h0+122*60000);
  assert(!/meterMark|meterReference|station_km|nearest_recent/.test(JSON.stringify(four)));
  assert.equal(Log.meterTiming(report),'unmatched');
  assert.equal(report.meterExposure,'open');
  assert.equal(report.shelter,'sheltered');
  assert.deepEqual(await exportLog(p,'#exportPending'),[report]);
  await tap('#retryLogs');
  assert.match(await p.innerText('#retryReport'),/Retry failed/);
  await tap('#closeLog');
  await tick(212);
  await tap('#pinLog');
  assert.match(await p.textContent('#openLog'),/1 unsaved/);
  assert.deepEqual(await exportLog(p,'#exportPending'),[report]);
  await p.evaluate(()=>restoreWrites());
  await tap('#retryLogs');
  assert(!await p.isVisible('#logRecovery'));
  assert.match(await p.innerText('#retryReport'),/1 saved/);
  assert.equal(await p.textContent('#openLog'),'Wind check-in');
  assert.equal(await before(),baseline);
  await p.reload();await p.evaluate(()=>Pins.ready());await open();
  await tap('#logHistory summary');
  assert.deepEqual(await exportLog(p),four);
  assert.equal(await p.evaluate(()=>Pins.list()[0].verification),null);
  assert(await fit());
  assert.deepEqual(errors,[]);
  await p.close();
  console.log(width,'real forecast, meter, timestamps, rollback, reload, private pin, offline storage and Python passed');
}

// Use actual forecast hours and invented readings. Test the millisecond either
// side of a full averaging interval without inspecting personal check-ins.
async function roster(browser){
  const p=await browser.newPage({offline:true});
  await p.goto(file);
  const {locations,fc}=await p.evaluate(()=>({locations:sites,fc:fileForecast}));
  const references=await p.evaluate(()=>{
    const counts={};
    const now=Date.parse(asof+'Z');
    for(const s of sites){
      const ref=WindLog.meterReference(s,stations,asof,now,Planner.distance);
      const pin=WindLog.meterReference({lat:s.lat,lon:s.lon,precision:'pin'},stations,asof,now,Planner.distance);
      const actual=stations[s.nearest_recent];
      if(!actual){
        if(ref||pin)throw Error('Unexpected station');
        continue;
      }
      if(ref?.name!==actual.name||ref?.agency!==actual.agency||ref?.km!==s.station_km||
         pin?.name!==actual.name||pin?.km!==s.station_km||pin?.minute!==ref?.minute||
         ref?.minute!==(actual.agency==='SMN'?40:45))throw Error('Inconsistent site or pin reference');
      counts[ref.agency]=(counts[ref.agency]??0)+1;
    }
    return counts;
  });
  console.log('Station references verified for listed and simulated private pins',references);
  await p.close();
  const hour=3600000,first=(Math.floor(Date.parse(fc.fetched)/hour)+1)*hour;
  assert(locations.length&&first+hour<=Date.parse(fc.init)+hour*24&&!fc.failed);
  const rows=[];
  for(const s of locations)for(const unit of ['mph','km/h','m/s','kn']){
    for(const seconds of [null,0,60,120,300,600,900,1800]){
      for(const delta of [-1,0,1]){
        const when=first+(seconds||0)*1000+delta;
        const m={version:1,unit,observed:new Date(when).toISOString(),seconds,speed:4.5,peak:seconds?8.3:null,
          fromDeg:360,heightM:1.8,instrument:'Example'};
        const row=Log.capture((rows.length+1).toString(16).padStart(32,'0'),s,'too_windy','open',
          first+2000000,{},fc,null,undefined,m);
        const expected=seconds===null?'unknown':seconds===0?'instant':delta<0?'cross_hour':'within_hour';
        assert.equal(row.match,'active');
        assert.equal(Log.meterTiming(row),expected);
        rows.push([row,expected,Log.meterMph(m)]);
      }
    }
  }
  const program=[
    'import sys,json,math,checkins',
    'from collections import Counter',
    'counts=Counter()',
    'for row,want,mph in json.load(sys.stdin.buffer):',
    '    checkins.validate(row)',
    '    assert checkins.meter_timing(row)==want',
    '    m=row["meter"]',
    '    expected={"m/s":3600,"kn":1852,"km/h":1000,"mph":1609.344}[m["unit"]]*4.5/1609.344',
    '    assert math.isclose(mph,expected) and math.isclose(checkins.meter_mph(m),expected)',
    '    counts[want]+=1',
    'print(json.dumps(counts))'
  ].join('\n');
  const data=execFileSync('python',['-S','-c',program],{cwd:__dirname,input:JSON.stringify(rows),encoding:'utf8'});
  const n=locations.length;
  assert.deepEqual(JSON.parse(data),{within_hour:48*n,cross_hour:24*n,unknown:12*n,instant:12*n});
  console.log(rows.length,'simulated readings checked against the embedded forecasts',data.trim());
}

// Exercise the guide even when a failed update has paused forecast comparisons.
async function guide(browser,width){
  const touch=width<740,errors=[];
  const p=await browser.newPage({offline:true,hasTouch:touch,timezoneId:'Asia/Tokyo',
    viewport:{width,height:width===320?640:850}});
  p.setDefaultTimeout(10000);
  p.on('pageerror',e=>errors.push(e.message));
  p.on('request',r=>{if(r.url()!==file)errors.push('Network request')});
  const tap=q=>touch?p.tap(q):p.click(q);
  await p.goto(file);
  await p.evaluate(()=>Pins.ready());
  const initialTime=await p.evaluate(()=>Date.now());
  const saved=()=>p.evaluate(()=>JSON.stringify([localStorage,home?.id,sites,picks,prefs,stations]));
  const baseline=await saved();
  await tap('#guide > summary');await tap('#openLog');await tap('#meterGuide summary');
  const {tested,alt,changed}=await p.evaluate(()=>{
    const selector=$('logCamp');
    const check=Date.parse(asof+'Z');
    Date.now=()=>check;
    let tested=0,alt=0,changed=0;
    for(const site of sites.filter(Planner.eligible)){
      selector.value=site.id;
      selector.dispatchEvent(new Event('change'));
      if(selector.value!==site.id)throw Error('Missing camp');
      const nearest=stations[site.nearest_recent];
      const offer=StationTime.alternative(site,stations,asof,check,Planner.distance);
      const name=$('meterReference').innerText,minute=nearest.agency==='SMN'?40:45;
      if(!name.includes(nearest.name)||!name.includes(StationTime.read(nearest,asof,check).label)||
         !$('meterTarget').innerText.includes(':'+minute)||$('meterMark').value)throw Error('Auto');
      const limit=stationLimit(site,nearest);
      if(limit&&!$('meterReason').innerText.includes(limit))throw Error('Location caution');
      if(!!offer===$('meterOther').hidden)throw Error('Alternative mismatch');
      if(offer){
        alt++;
        const second=stations[offer.id],uses=second.agency==='SMN'?40:45;
        if(!$('meterOtherName').innerText.includes(second.name)||$('meterSwitch').hidden!==(minute===uses))
          throw Error('Clock choice');
        changed+=minute!==uses;
      }
      if($('logDialog').scrollWidth>$('logDialog').clientWidth+1)throw Error('Guide overflow');
      tested++;
    }
    return {tested,alt,changed};
  });
  assert(tested>0);
  // A controlled pair lets this test run when no live station uses a different minute.
  const synthetic=await p.evaluate(()=>{
    const s=sites.find(Planner.eligible);
    const clock=Date.parse(asof+'Z');
    window.tapTestTime=clock;
    Date.now=()=>tapTestTime;
    const utc=t=>new Date(t).toISOString().replace('.000Z','Z');
    const real={...stations},copy={...s};
    for(const k of Object.keys(stations))delete stations[k];
    const first={name:'First',agency:'SEMAR',siting:['offshore'],lat:s.lat,lon:s.lon,
      report_utc:utc(clock-3600000),receipt_utc:utc(clock)};
    Object.assign(stations,{first,second:{...first,agency:'SMN',lat:s.lat+.01,name:'Other <img>',siting:['pass']}});
    Object.assign(s,{nearest_recent:'first',station_km:0,station_check_utc:asof,
      station_report_utc:first.report_utc,station_receipt_utc:first.receipt_utc});
    window.resetTest=()=>{
      for(const k of Object.keys(stations))delete stations[k];
      Object.assign(stations,real);Object.assign(s,copy);
    };
    return s.id;
  });
  await p.selectOption('#logCamp',synthetic);
  assert.equal(await p.locator('#meterOther img').count(),0);
  assert.match(await p.innerText('#meterSwitch'),/Use :40/);
  assert.match(await p.innerText('#meterTarget'),/:45/);
  await tap('#meterSwitch');
  assert.equal(await p.inputValue('#meterMark'),'40');
  assert.match(await p.innerText('#meterTarget'),/:40/);
  assert.match(await p.innerText('#meterStart'),/:30/);
  assert.equal(await p.innerText('#meterMark option:first-child'),'Auto · :45');
  assert.equal(await p.isVisible('#meterSwitch'),false);
  assert.match(await p.innerText('#meterOtherTime'),/Using :40/);
  await p.selectOption('#meterMark','');
  await p.evaluate(()=>{
    tapTestTime+=23*3600000;
    $('meterSwitch').click();
  });
  assert.equal(await p.inputValue('#meterMark'),'');
  assert(!await p.isVisible('#meterOther'));
  assert.match(await p.innerText('#meterReference'),/Archived/);
  await p.evaluate(()=>{
    tapTestTime=Math.min(Date.parse(asof+'Z'),Date.parse(fileForecast.fetched))-3600000;
    dispatchEvent(new Event('pageshow'));
  });
  assert.match(await p.innerText('#meterReference'),/No station reference/);
  assert(!await p.isVisible('#meterOther'));
  assert(await p.evaluate(()=>outlook.warning&&!picks.length),'Future forecasts must pause picks');
  // The page clock affects the top picks too. Compare like times after
  // restoring the real station layer and waking the page a second time.
  await p.evaluate(t=>{
    resetTest();
    tapTestTime=t;
    dispatchEvent(new Event('pageshow'));
  },initialTime);
  assert((await saved())===baseline,'Guide state changed after clock recovery');
  assert.deepEqual(errors,[]);
  console.log(width,tested,'guide entries,',alt,'extra,',changed,'different minutes. Switch, age, rollback and no writes passed');
  await p.close();
}

(async()=>{
  const browser=await chromium.launch({headless:true});
  try{
    if(process.argv.includes('--roster'))return await roster(browser);
    if(process.argv.includes('--guide')){
      for(const width of [320,390,768,1366])await guide(browser,width);
      return;
    }
    for(const width of [320,390,768,1366])await check(browser,width);
  }
  finally{await browser.close()}
})().catch(e=>{console.error(e.stack.slice(0,500));process.exitCode=1});
