// Offline regression checks. Only the replay mode reads the private issue panel.
'use strict';
const assert=require('node:assert/strict');
const W=require('./wind.js'),P=require('./planner.js');

function replay({sites,runs}){
  const rows=[];
  for(const [index,f] of runs.entries()){
    if(!f)continue;
    const model=W.build(f,sites,Date.parse(f.fetched));
    assert.ok(!model.warning);
    for(const s of sites.filter(P.eligible))for(const radius of [100,200]){
      const p=P.evaluate(sites,model,{origin:s.id,radius,days:5});
      assert.ok(p.dates);
      const ranked=p.alternatives.map(a=>({id:a.id,misses:a.misses,
        hours:a.hoursGained,wins:a.wins,noon:a.hoursGained-a.firstComfort.filter(t=>t<12).length}));
      rows.push({index,origin:s.id,radius,kind:p.kind,dates:p.dates,facts:P.stayFacts(p),ranked});
    }
  }
  process.stdout.write(JSON.stringify(rows));
}

if(process.argv.includes('--replay')){
  replay(JSON.parse(require('node:fs').readFileSync(0,'utf8')));
} else{
  (async()=>{
    const browser=await require('playwright-core').chromium.launch({headless:true});
    try{for(const width of [320,390,768,1366])await check(browser,width)}
    finally{await browser.close()}
  })().catch(e=>{console.error(e);process.exitCode=1});
}

async function check(browser,width){
  const touch=width<760;
  const page=await browser.newPage({offline:true,timezoneId:'Europe/London',hasTouch:touch,
    viewport:{width,height:width===320?640:840}});
  page.setDefaultTimeout(6000);
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  page.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('Network request')});
  const tap=s=>touch?page.tap(s):page.click(s);
  const pick=value=>page.selectOption('#pickLength',value);
  const open=()=>page.isVisible('#stayWhy');
  const shown=()=>page.isVisible('#whyStay');
  const reason=()=>page.innerText('#stayWhy');
  const state=()=>page.evaluate(()=>JSON.stringify([zoom,cx,cy,home.id,Places.starred(),
    visible.map(s=>s.id),picks.map(s=>s.id),localStorage.getItem('baja.wind.plans.v1')]));
  const fits=()=>page.evaluate(()=>['html','#trip','#stayWhy','.stay-days','.stay-days b']
    .every(s=>[...document.querySelectorAll(s)].every(el=>el.scrollWidth<=el.clientWidth+1)));
  await page.goto(require('node:url').pathToFileURL(require('node:path').resolve(__dirname,'../data/sites/index.html')).href);
  await page.evaluate(()=>Pins.ready());
  const [a,b]=await page.evaluate(()=>{
    const pool=sites.filter(s=>s.state==='BC'&&Planner.eligible(s));
    const a=pool.find(x=>pool.some(s=>s!==x&&Planner.distance(x,s)<100));
    const b=pool.find(x=>x!==a&&Planner.distance(x,a)<100);
    for(const s of sites)s.fee_status=s===b?'free_reported':'paid';
    b.name='Test <em>alternative</em>';
    const t=Date.parse('2026-12-31T12:00:00Z'),h=3600000;
    const values=f=>Array.from({length:216},(_,i)=>f(Math.floor((i+4)/24)));
    window.example=(age=9,mode='normal')=>{
      Date.now=()=>t+age*h;
      forecast={hours:216,init:new Date(t).toISOString(),fetched:new Date(t+8*h).toISOString(),data:{}};
      for(const s of sites)forecast.data[s.id]={lat:s.lat,lon:s.lon,km:0,direction:values(()=>140),
        speed:values(d=>1.609344*(s!==b?14:mode==='edge'?(d===1?12.001:d===2?16.001:14):d<=2?5:14)),
        gust:values(()=>20)};
      refreshScores();
    };
    example();
    return [a.id,b.id];
  });
  assert.equal(await shown(),false);
  await page.selectOption('#home',a);
  await pick('5');
  await tap('#starsOnly');
  const before=await state();
  assert.equal(await shown(),true);
  assert.equal(await open(),false);
  assert.match(await page.innerText('#tripTitle'),/uneven gains/);
  await page.locator('#whyStay').focus();
  await page.keyboard.press('Enter');
  assert.equal(await open(),true);
  assert.equal(await page.getAttribute('#whyStay','aria-expanded'),'true');
  assert.match(await reason(),/16 more comfortable hours before travel/);
  assert.match(await reason(),/2 of 5 days.*minimum is 3/);
  assert.match(await reason(),/<em>alternative<\/em>/);
  assert.equal(await page.locator('#stayWhy em').count(),0);
  assert.deepEqual(await page.locator('.stay-days b').allTextContents(),['+45','+45','0','0','0']);
  assert.equal(await state(),before);
  assert.ok(await fits());
  await page.evaluate(()=>example(10));
  assert.equal(await open(),true);
  await tap('#whyStay');
  assert.equal(await open(),false);
  await tap('#whyStay');
  await tap('#tripButton');
  assert.match(await page.innerText('#tripChoice'),/2 of 5 days.*minimum is 3/);
  await tap('#closeTrip');
  await pick('3');
  assert.equal(await shown(),false);
  assert.equal(await open(),false);
  await pick('date3-5');
  await tap('#whyStay');
  assert.match(await reason(),/0 of 5 days/);
  assert.equal(await page.locator('.stay-days [data-result="win"]').count(),0);
  assert.equal(await page.locator('.stay-days span').first().textContent(),'Jan 3');
  await pick('date2');
  assert.equal(await shown(),false);
  assert.equal(await page.innerHTML('#stayWhy'),'');
  await pick('7');
  await page.evaluate(()=>example(10,'edge'));
  await tap('#whyStay');
  assert.equal(await page.locator('.stay-days>div').count(),7);
  assert.deepEqual((await page.locator('.stay-days b').allTextContents()).slice(0,2),['<+10','<−10']);
  assert.match(await reason(),/drops more than 10 points on Jan 2/);
  assert.ok(await fits());
  await page.selectOption('#home',b);
  assert.equal(await shown(),false);
  assert.equal(await open(),false);
  await page.selectOption('#home',a);
  await tap('#whyStay');
  await page.evaluate(()=>example(60));
  assert.equal(await shown(),false);
  assert.equal(await open(),false);
  await page.evaluate(()=>example());
  await pick('5');
  await tap('#whyStay');
  await tap('#tripButton');await tap('#savePlan');
  await page.waitForFunction(()=>!!localStorage.getItem('baja.wind.plans.v1'));
  if(await page.isVisible('#tripDialog'))await page.keyboard.press('Escape');
  assert.equal(await shown(),false);
  assert.equal(await open(),false);
  assert.equal(await page.evaluate(()=>JSON.parse(localStorage.getItem('baja.wind.plans.v1'))[0].plan.kind),'stay');
  assert.deepEqual(errors,[]);
  await page.close();
  console.log(width,'stay explanations, departures, threshold rounding, map, freshness and saved priority passed');
}
