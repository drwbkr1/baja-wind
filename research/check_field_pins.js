// Run only in isolated browser profiles with synthetic photos and simulated weather.
'use strict';
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const {pathToFileURL}=require('node:url');
const {resolve}=require('node:path');
const {readFileSync}=require('node:fs');
const file=pathToFileURL(resolve(__dirname,'../data/sites/index.html')).href;
const mockWeather=p=>p.evaluate(()=>{
  window.realNow=Date.now;
  window.pinClock=Date.parse('2026-12-30T21:30Z');
  Date.now=()=>window.pinClock;
  window.requests=[];
  window.fetch=async(url,opts)=>{
    const params=new URL(url).searchParams;
    requests.push({url,credentials:opts.credentials,referrer:opts.referrerPolicy});
    const t=Date.parse(params.get('run')+'Z');
    const hours=v=>Array.from({length:216},(_,i)=>v(i));
    const cell={latitude:+params.get('latitude'),longitude:+params.get('longitude'),utc_offset_seconds:0,
      hourly_units:{wind_speed_10m:'km/h',wind_direction_10m:'°',wind_gusts_10m:'km/h'},
      hourly:{time:hours(i=>new Date(t+i*3600000).toISOString().slice(0,16)),wind_speed_10m:hours(()=>10),
        wind_direction_10m:hours(()=>140),wind_gusts_10m:hours(i=>i===22?48:15)}};
    if(requests.length===1)throw Error('Offline');
    return new Response(JSON.stringify(cell));
  };
});

async function check(browser,width){
  const p=await browser.newPage({offline:true,viewport:{width,height:width===320?640:850},hasTouch:width<741});
  p.setDefaultTimeout(5000);
  const errors=[];
  p.on('pageerror',e=>errors.push(e.message));
  p.on('dialog',d=>d.accept());
  p.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('Unexpected network request')});
  const tap=s=>width<741?p.tap(s):p.click(s);
  const reload=async()=>{
    await p.goto(file);
    await p.evaluate(()=>Pins.ready());
  };
  const choices=()=>p.evaluate(()=>[visible.map(s=>s.id),picks.map(s=>s.id),home?.id,layers.windPoints.length,sites.length]);
  const view=()=>p.evaluate(()=>[cx,cy,zoom]);
  const count=()=>p.locator('#placeFinder [data-leads=explore] option').count();
  const toggle=async kind=>{
    if(!await p.evaluate(()=>$('mapLayers').open))await tap('#mapLayers summary');
    await tap('#placeOptions [data-overlay='+kind+']');
  };
  const go=async kind=>{
    if(!await p.evaluate(()=>$('mapLayers').open))await tap('#mapLayers summary');
    const value=await p.locator('#placeFinder [data-leads='+kind+'] option').first().getAttribute('value');
    await p.selectOption('#placeFinder',value);
  };
  const proof='#pinBody [name=photo]';
  const verify=async()=>{
    assert(await p.isDisabled('#pinConfirm'));
    await p.setInputFiles(proof,{name:'bad.jpg',mimeType:'image/jpeg',buffer:Buffer.from('invalid')});
    await p.waitForSelector('#pinNotice:not([hidden])');
    assert(await p.isDisabled('#pinConfirm'));
    const data=await p.evaluate(()=>{
      const canvas=document.createElement('canvas'),ctx=canvas.getContext('2d');
      ctx.fillStyle='orange';ctx.fillRect(0,0,140,140);
      return canvas.toDataURL().split(',')[1];
    });
    await p.setInputFiles(proof,{name:'example.png',mimeType:'image/png',buffer:Buffer.from(data,'base64')});
    await p.waitForSelector('#pinPreview:not([hidden])');
    assert(await p.evaluate(()=>$('pinPreview').src.startsWith('data:image/jpeg;base64,')));
    await p.fill('#pinBody [name=notes]','Field report <script>');
    await tap('#pinConfirm');
  };
  await reload();
  const before=await choices();
  assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth&&
    $('tools').getBoundingClientRect().top<$('nearby').getBoundingClientRect().bottom));
  await toggle('explore');await toggle('water');await tap('#mapLayers summary');
  const n=await count(),start=await view();
  await tap('#starsOnly');
  assert.ok(await p.evaluate(()=>{
    const stars=layers.outings.stars;
    const shown=[...$('marker').querySelectorAll('[data-id]')];
    if(!shown.length||shown.length!==visible.filter(s=>FieldGuide.find('camp',s.id)).length||
       shown.some(el=>!FieldGuide.find('camp',el.dataset.id)))return false;
    for(const [kind,attr] of [['diving','dives'],['birding','birds']]){
      const list=kind==='diving'?layers.diving.items:layers.outings.birding;
      const first=kind==='diving'?0:layers.diving.items.length;
      const ids=[...$('geo').querySelectorAll('[data-'+attr+']')].flatMap(n=>n.dataset[attr].split(','));
      const expected=list.map((s,i)=>stars.some(e=>e.activity===kind&&e.key===s.area)?String(i+first):null).filter(Boolean);
      if(!ids.length||ids.sort().join()!==expected.sort().join())return false;
    }
    return !$('geo').querySelector('[data-water],[data-explore],[data-personal]')&&
      $('starsOnly').getAttribute('aria-pressed')==='true';
  }));
  assert.match(await p.innerText('#starsOnly'),/★ Starred/);
  assert.equal(await p.isVisible('#starEmpty'),false);
  assert.deepEqual(await choices(),before);
  // A zoomed-in empty map keeps its position and offers a way out.
  await p.evaluate(()=>{cx=70;cy=310;zoom=80;draw()});
  const local=await view();
  assert.ok(await p.isVisible('#starEmpty'));
  await tap('#starsOnly');
  assert.deepEqual(await view(),local);
  assert.equal(await p.isVisible('#starEmpty'),false);
  await tap('#starsOnly');
  assert.deepEqual(await view(),local);
  await tap('#fit');
  assert.equal(await p.isVisible('#starEmpty'),false);
  await tap('#starsOnly');
  assert.deepEqual(await view(),start);
  assert.deepEqual(await choices(),before);
  assert.ok(await p.locator('#geo [data-water]').count());
  assert.ok(await p.locator('#geo [data-explore]').count());
  assert.equal(await p.locator('#geo [data-dives]').count(),0);
  await go('explore');await tap('.canvas [data-check-lead]');
  assert(await p.isVisible('#leadBody img'));
  await tap('#leadPin');
  const aim=await view(),box=await p.locator('#geo').boundingBox();
  await p.mouse.click(box.x+box.width*.54,box.y+box.height*.48);
  assert.notDeepEqual(await view(),aim);
  await tap('#pinUse');
  await p.fill('#pinBody [name=name]','Example <img>');
  await p.selectOption('#pinBody [name=setting]','Beach');
  await p.fill('#pinBody [name=access]','Gated <b>');
  await tap('#pinSave');
  await p.waitForSelector('#pinCheck');
  assert.equal(await count(),n-1);
  assert.equal(await p.locator('#pinDialog img').count(),0);
  await tap('#pinCheck');await verify();
  await p.waitForSelector('#pinUpdate');
  assert.equal(await p.locator('#geo [data-personal][data-confirmed]').count(),1);
  await tap('#pinMap');await tap('#geo [data-personal]');
  await tap('#pinEdit');
  await p.fill('#pinBody [name=lat]','26.113');await p.fill('#pinBody [name=lon]','-112.259');
  await mockWeather(p);
  await tap('#pinForecast');await p.waitForFunction(()=>$('pinRun')?.textContent.includes('interrupted'));
  assert.equal(await count(),n);
  assert.equal(await p.locator('#geo [data-confirmed]').count(),0);
  assert.equal(await p.locator('#pinWind .week button').count(),0);
  await tap('#pinUpdate');await p.waitForSelector('#pinWind .week button');
  assert.equal(await p.locator('#pinWind .week button').count(),7);
  assert.ok(await p.evaluate(()=>requests.length===2&&requests.every(r=>{
    const u=new URL(r.url),q=u.searchParams;
    return q.get('latitude')==='26.11'&&q.get('longitude')==='-112.26'&&
      u.hostname==='single-runs-api.open-meteo.com'&&q.get('forecast_hours')==='216'&&
      !/Example|Gated|camp-|26\.113|112\.259|photo/i.test(r.url)&&r.credentials==='omit'&&r.referrer==='no-referrer';
  })));
  await tap('#pinWind [data-day="0"]');
  assert.match(await p.innerText('#pinWind [data-camp-hour=gust]'),/Gusts to 30 mph.*forecast/s);
  await tap('#pinWind [data-camp-hour=day]');
  assert.equal(await p.inputValue('#pinWind .scrub'),'1');
  await tap('#pinWind [data-camp-hour=gust]');
  assert.equal(await p.getAttribute('#pinWind [data-day="1"]','aria-pressed'),'true');
  assert.match(await p.innerText('#pinWind .readout'),/Gust 29\.8/);
  assert.equal(await p.evaluate(()=>requests.length),2);
  await tap('#pinWind [data-view=wind]');await tap('#pinWind [data-day="3"]');
  assert.equal(await p.getAttribute('#pinWind [data-day="3"]','aria-pressed'),'true');
  assert.ok(await p.isVisible('#pinWind table'));
  // Keep the same instant when tomorrow becomes today and the hourly columns change.
  const tick=iso=>p.evaluate(value=>{window.pinClock=Date.parse(value);checkClock()},iso);
  const focus=()=>p.evaluate(()=>{
    const box=$('pinWind');
    return [box.querySelector('[data-day][aria-pressed=true]').dataset.day,
      box.querySelector('.day-label strong').innerText,box.querySelector('.readout strong').innerText,
      box.querySelector('[data-view][aria-pressed=true]').dataset.view];
  });
  await p.evaluate(()=>{const s=$('pinWind').querySelector('.scrub');s.value=15;s.oninput()});
  const chosen=await focus();
  assert.deepEqual(chosen,['3','Sat, Jan 2','3 PM','wind']);
  await tap('#pinWind [data-view=comfort]');
  assert.deepEqual(await focus(),[...chosen.slice(0,3),'comfort']);
  await tap('#pinWind [data-view=wind]');
  await tick('2026-12-30T21:24Z');
  assert.match(await p.innerText('#pinRun'),/Check device time/);
  await tick('2026-12-30T21:35Z');
  assert.doesNotMatch(await p.innerText('#pinRun'),/Check device time/);
  await tick('2026-12-30T22:00Z');
  assert.deepEqual(await focus(),chosen);
  await tick('2026-12-31T08:00Z');
  const shifted=['2',...chosen.slice(1)];
  assert.deepEqual(await focus(),shifted);
  assert.equal(await p.innerText('#pinUpdate'),'Update wind');
  // The same hour moves into the hourly part of the new run.
  await tap('#pinWind [data-day="3"]');
  await p.evaluate(()=>{const s=$('pinWind').querySelector('.scrub');s.value=6;s.oninput()});
  const later=await focus();
  assert.match(await p.innerText('#pinWind .step-note'),/Interpolated between 3-hour/);
  await tap('#pinUpdate');
  await p.waitForSelector('#pinUpdate:disabled');
  await p.waitForFunction(()=>$('pinRun').textContent.includes('2026-12-31 00:00 UTC'));
  assert.deepEqual(await focus(),later);
  assert.equal(await p.locator('#pinWind .chosen [aria-label*="interpolated"]').count(),0);
  assert.match(await p.innerText('#pinWind .step-note'),/Hourly model step/);
  await tap('#pinWind [data-day="0"]');
  await tick('2026-12-31T09:00Z');
  assert.deepEqual(await focus(),['0','Thu, Dec 31','1 AM','wind']);
  await tick('2027-01-01T00:01Z');
  assert.match(await p.innerText('#pinRun'),/Old forecast.*Reference only/);
  assert.match(await p.innerText('#pinWind .today'),/Saved hours/);
  await tap('#pinWind [data-day="0"]');
  assert.equal(await p.locator('#pinWind [data-camp-hour]').count(),0);
  assert.equal(await p.evaluate(()=>requests.length),3);
  await p.evaluate(()=>{Date.now=window.realNow;checkClock()});
  assert.ok(await p.evaluate(()=>$('pinDialog').scrollWidth<=$('pinDialog').clientWidth+1));
  await tap('#pinClose');
  await go('water');const waterView=await view();
  await tap('.canvas [data-verify-water]');await verify();await p.waitForSelector('.canvas .pin-good');
  assert.deepEqual(await view(),waterView);
  assert.equal(await p.locator('#geo [data-water][data-confirmed]').count(),1);
  assert.equal(await p.locator('#placeFinder option:has-text("Verified ·")').count(),1);
  assert.equal(await p.locator('.canvas script').count(),0);
  assert.deepEqual(await choices(),before);
  await p.reload();await p.evaluate(()=>Pins.ready());
  await tap('#myPins');await tap('#pinBody [data-saved]');
  assert.equal(await p.locator('#pinWind .week button').count(),7);
  await tap('#pinMenu');
  const download=p.waitForEvent('download');await tap('#pinExport');
  const bytes=readFileSync(await (await download).path());
  const copy=JSON.parse(bytes);
  assert.equal(copy.points.length,2);
  assert.equal(copy.points.filter(x=>x.verification?.photo).length,1);
  await tap('#pinBody [data-stop]');
  assert.equal(await p.inputValue('#pinBody [name=notes]'),'Field report <script>');
  assert.ok(await p.isVisible('#pinBody .pin-proof'));
  await tap('#pinUndo');await p.waitForSelector('#pinDialog',{state:'hidden'});
  assert.equal(await p.locator('#geo [data-confirmed]').count(),0);
  await tap('#myPins');await tap('#pinBody [data-saved]');await tap('#pinDelete');
  await p.waitForSelector('#pinExport:disabled');
  assert.equal(await p.locator('#geo [data-personal]').count(),0);
  assert.ok(await p.evaluate(()=>!Object.keys(localStorage).some(k=>k.startsWith('baja.wind.private-weather'))));
  const upload=buffer=>p.setInputFiles('#pinFile',{name:'test.json',mimeType:'application/json',buffer});
  delete copy.points.find(x=>x.verification).verification.photo;
  await upload(Buffer.from(JSON.stringify(copy)));
  await p.waitForFunction(()=>$('pinNotice').textContent.includes('failed'));
  assert.equal(await p.locator('[data-saved]').count(),0);
  await upload(bytes);await p.waitForSelector('[data-saved]');
  assert.equal(await p.locator('#pinBody [data-stop]').count(),1);
  await tap('[data-stop]');await tap('#pinWaterMap');
  assert.equal(await p.locator('#geo [data-water][data-confirmed]').count(),1);
  await tap('#myPins');
  await tap('#pinPlace');await tap('#pinCancel');
  assert.deepEqual(await choices(),before);
  assert.deepEqual(errors,[]);
  await p.close();
  console.log(width,'starred picks, lead coverage, pins, weather, photos, water and backups passed');
}
async function persistence(browser){
  const context=await browser.newContext({offline:true});
  const p=await context.newPage(),another=await context.newPage();
  for(const page of [p,another]){
    page.setDefaultTimeout(4000);
    await page.goto(file);await page.evaluate(()=>Pins.ready());
  }
  async function manual(page){
    await page.click('#myPins');await page.click('#pinType');
    for(const [key,value] of Object.entries({name:'Manual',lat:'26',lon:'-112'})){
      await page.fill('#pinBody [name='+key+']',value);
    }
    await page.press('#pinBody [name=name]','Enter');await page.waitForSelector('#pinUpdate');
    assert.equal(await page.innerText('#pinUpdate'),'Get wind');
  }
  await manual(p);
  await another.waitForFunction(()=>Pins.list().length===1);
  await another.click('#myPins');await another.click('[data-saved]');
  for(const page of [p,another])await page.click('#pinEdit');
  await p.fill('#pinBody [name=name]','First change');await p.click('#pinSave');
  await another.waitForFunction(()=>Pins.list()[0].name==='First change');
  await another.click('#pinSave');
  await another.waitForFunction(()=>$('pinNotice').textContent.includes('Reopen it'));
  await p.reload();await p.evaluate(()=>Pins.ready());
  assert.equal(await p.evaluate(()=>Pins.list()[0].name),'First change');
  await another.click('#pinBack');
  await p.click('#myPins');await p.click('[data-saved]');
  for(const page of [p,another])await mockWeather(page);
  await p.click('#pinUpdate');
  await another.waitForFunction(()=>$('pinRun').textContent.includes('interrupted'));
  await p.click('#pinUpdate');
  await another.waitForSelector('#pinWind .week button');
  assert.equal(await another.evaluate(()=>requests.length),0);
  await p.click('#pinEdit');await p.fill('#pinBody [name=lat]','27');
  await p.click('#pinSave');
  await another.waitForSelector('#pinMenu',{state:'detached'});
  assert.match(await another.innerText('#pinNotice'),/pin changed/);
  assert.equal(await another.locator('#pinWind').count(),0);
  await another.click('[data-saved]');
  assert.equal(await another.innerText('#pinUpdate'),'Get wind');
  await p.click('#pinUpdate');
  await another.waitForSelector('#pinWind .week button');
  p.once('dialog',d=>d.accept());
  await p.click('#pinDelete');
  await another.waitForSelector('#pinExport:disabled');
  assert.equal(await another.locator('#pinWind').count(),0);
  assert.equal(await another.evaluate(()=>requests.length),0);
  await context.close();
  const temp=await browser.newPage({offline:true});
  temp.setDefaultTimeout(4000);
  await temp.addInitScript(()=>Object.defineProperty(window,'indexedDB',{get(){throw Error('Blocked')}}));
  await temp.goto(file);await manual(temp);
  assert.match(await temp.innerText('#pinNotice'),/only in this tab/);
  await temp.click('#pinMenu');
  assert.ok(await temp.isEnabled('#pinExport'));
  await temp.close();
  console.log('Typed coordinates, concurrent edits, shared wind updates, pin moves, deletion and storage fallback passed');
}
(async()=>{
  const browser=await chromium.launch({headless:true});
  try{
    for(const width of [320,390,768,1366])await check(browser,width);
    await persistence(browser);
  }
  finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
