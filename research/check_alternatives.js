// Offline, disposable copies of two original forecast issues. Never touch a user's decisions.
'use strict';
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {resolve}=require('node:path');
const {execFileSync}=require('node:child_process');
const file=readFileSync(resolve(__dirname,'../data/sites/index.html'),'utf8');
const url='https://atlas.invalid/index.html';
const [roster,...runs]=JSON.parse(execFileSync('python',['-c',
  'import json,repeat_study; s=repeat_study.inputs()[0]; print(json.dumps([s["sites"],*s["runs"][-2:]]))'
],{cwd:__dirname,encoding:'utf8',maxBuffer:6*1024*1024}));
const start=file.indexOf('{"sites":'),end=file.indexOf('\n',start);
assert(start>0&&end>start);
const data=JSON.parse(file.slice(start,end).trim().replace(/;$/,''));
assert(data.sites.length===roster.length&&roster.every((s,i)=>['id','state','lat','lon','coast','review','kind','fee_status']
  .every(k=>s[k]===data.sites[i][k])));
const snapshots=runs.map(forecast=>file.slice(0,start)+JSON.stringify({...data,forecast}).replaceAll('<','\\u003c')+
  ';\ndelete layers.previousIssue;Date.now=()=>'+Date.parse(forecast.fetched)+';'+file.slice(end));

async function check(browser,width){
  const touch=width<=390,errors=[];
  const p=await browser.newPage({offline:true,hasTouch:touch,viewport:{width,height:740}});
  p.on('pageerror',e=>errors.push(e.message));
  p.on('request',r=>{if(r.url()!==url)errors.push('Unexpected request')});
  p.setDefaultTimeout(5000);
  const tap=s=>touch?p.tap(s):p.click(s);
  const saved=()=>p.evaluate(()=>localStorage.getItem('baja.wind.plans.v1'));
  const fit=async()=>assert.deepEqual(await p.locator('html,#tripDialog,#driveList,.drive-row,.road-cell,.wind-test,.wind-test :is(td,th),.hour-switch,.outdoor-table,.outdoor-table :is(td,th),.tradeoffs,.tradeoffs :is(td,th)')
    .evaluateAll(els=>els.filter(e=>e.scrollWidth>e.clientWidth+1).map(e=>e.id||e.className)),[]);
  let version=0;
  await p.route(url,r=>r.fulfill({contentType:'text/html;charset=utf-8',body:snapshots[version]}));
  await p.goto(url);
  const choose=async()=>{
    const trial=await p.evaluate(()=>{
      for(const s of sites.filter(Planner.eligible)){
        const plan=Planner.evaluate(sites,outlook,{origin:s.id,days:5,scope:'beach'});
        if(plan.kind!=='move')continue;
        const choices=plan.alternatives.filter(a=>!a.misses.length);
        if(choices.length>=2)return {origin:s.id,choices:choices.map(a=>({id:a.id,limit:Planner.roadLimit(a),
          values:layers.crossings[s.id+'|'+a.id].map((km,i)=>km>0?
            Math.ceil(layers.roadGaps[s.id+'|'+a.id][i][1]/1000):km)}))};
      }
    });
    assert(trial);
    await p.selectOption('#home',trial.origin);
    await tap('#tripButton');
    if(!await p.isVisible('#planScope'))await tap('#tripOptions summary');
    await p.selectOption('#planScope','beach');
    await p.locator('#driveList summary').focus();
    await p.keyboard.press('Enter');
    assert(await p.isVisible('#driveList .drive-row'));
    for(const [i,a] of trial.choices.entries()){
      const labels=await p.locator('.drive-row').nth(i).locator('.road-cell b').allTextContents();
      const expected=[a.values[1],a.values[0]].map(n=>n==='endpoint'?'No pin match':
        n==='disconnected'?'No link':n+' km · '+(n>a.limit?'Over':'Fits'));
      assert.deepEqual(labels,expected);
    }
    await fit();
    return trial;
  };
  const {choices}=await choose();
  assert.equal(choices.length,2);
  assert.match(await p.innerText('.road-headline'),/Every drive exceeds/);
  assert.equal(await p.inputValue('#roadKm'),'');
  await p.fill('#roadKm',String(choices[0].limit+1));
  assert.match(await p.innerText('#tripChoice h3'),/Stay/);
  assert.equal(await p.locator('.drive-row.selected .road-cell,.road-headline').count(),0);
  assert.equal(await p.locator('button.drive-row .road-cell').count(),2);
  await tap('#seeDrives');
  await tap('button.drive-row');
  assert.equal(await p.inputValue('#roadKm'),'');
  assert.equal(await p.locator('.drive-row.selected .road-cell').count(),2);
  await p.selectOption('#settledBy','12');
  await tap('#skipDrive');
  assert.equal(await p.locator('.road-cell,.road-headline').count(),0);
  assert.match(await p.innerText('.drive-row.selected'),/Ruled out/);
  await tap('button.drive-row');
  assert.equal(await p.inputValue('#roadKm'),String(choices[0].limit+1));
  await p.fill('#roadKm','2');
  assert.equal(await p.locator('.drive-row.selected .road-cell,#savePlan').count(),0);
  await p.fill('#roadKm','');
  assert.equal(await p.locator('.road-cell').count(),2);
  assert.equal(await p.locator('.road-headline').count(),0);
  await tap('#closeTrip');
  version=1;
  await p.reload();
  const later=await choose();
  assert.equal(later.choices.length,3);
  assert.equal(await p.locator('.road-headline').count(),0);
  assert.equal(await p.locator('.road-cell.endpoint').count(),2);
  await tap('button.drive-row:last-of-type');
  assert.equal(await p.locator('.drive-row.selected .road-cell.endpoint').count(),2);
  await tap('.hour-balance summary');
  assert.equal(await p.locator('.hour-strip i').count(),80);
  assert.equal(await p.isVisible('.hour-totals'),false);
  const display=await p.innerText('.outdoor-table');
  await fit();
  await p.focus('.hour-switch input:checked');
  await p.keyboard.press('ArrowRight');
  const startTable=await p.innerText('.outdoor-table');
  assert.match(startTable,/When to start two hours outside/);
  assert.equal(await p.isVisible('.hour-totals'),false);
  assert.equal(await p.locator('.outdoor-table td .show-starts:visible').count(),10);
  assert.equal(await p.locator('.hour-strip:visible').count(),0);
  await fit();
  await p.selectOption('#settledBy','9');
  assert.doesNotMatch(await p.innerText('.outdoor-table'),/Earliest setup/);
  await p.selectOption('#settledBy','');
  assert.equal(await p.innerText('.outdoor-table'),startTable);
  await p.focus('.hour-switch input:checked');
  await p.keyboard.press('ArrowRight');
  assert(await p.isVisible('.hour-totals'));
  const grid=await p.innerText('.tradeoffs');
  assert.match(grid,/Which hours change/);
  assert.equal(await p.locator('.tradeoffs tbody tr').count(),6);
  assert.equal(await p.locator('.tradeoffs td[aria-label]').count(),48);
  const signs=()=>p.locator('.tradeoffs tbody tr').evaluateAll(rows=>rows.map(row=>
    [...row.querySelectorAll('td')].map(td=>td.textContent)));
  const both=await signs();
  await fit();
  await p.selectOption('#settledBy','17');
  assert.deepEqual(await signs(),both.slice(1));
  await fit();
  await p.selectOption('#settledBy','9');
  assert(await p.isVisible('.hour-totals'));
  assert.deepEqual(await signs(),[both[0],...both.slice(2)]);
  await tap('.hour-switch label:first-of-type');
  assert(await p.isVisible('.outdoor-table'));
  await p.selectOption('#settledBy','');
  assert.equal(await p.innerText('.outdoor-table'),display);
  await tap('.wind-test summary');
  const example='.wind-scenarios tbody tr:last-child';
  const preview=await p.innerText(example);
  assert.match(preview,/1 mph calmer here,\s*1 mph windier there/);
  await fit();
  await tap('#savePlan');
  const original=await saved();
  assert(original&&!/road-pair|otherRoads|crossings|road-headline/.test(original));
  const plan=JSON.parse(original)[0].plan;
  const cells=(i,by)=>Array.from({length:8},(_,t)=>{
    const home=plan.home.daily[i].slots.includes(t+9);
    const away=t+9>=by&&plan.alternatives[0].daily[i].slots.includes(t+9);
    return home===away?'·':home?'−':'+';
  });
  assert.deepEqual(both,[cells(0,9),cells(0,17),...[1,2,3,4].map(i=>cells(i,9))]);
  assert.equal(plan.target,later.choices.at(-1).id);
  assert.equal(plan.options.road,undefined);
  assert(Number.isInteger(plan.windTest.split.low));
  await p.reload();
  await p.evaluate(()=>{delete layers.crossings;delete layers.otherRoads});
  await tap('#tripButton');
  await tap('#originalTrip .hour-balance summary');
  assert.equal(await p.innerText('#originalTrip .outdoor-table'),display);
  await tap('#originalTrip .hour-switch label:last-of-type');
  assert.equal(await p.innerText('#originalTrip .tradeoffs'),grid);
  await fit();
  await tap('#originalTrip .hour-switch label:nth-of-type(2)');
  assert.equal(await p.innerText('#originalTrip .outdoor-table'),startTable);
  await tap('#originalTrip .hour-switch label:first-of-type');
  await tap('#originalTrip .wind-test summary');
  assert.equal(await p.innerText('#originalTrip '+example),preview);
  await p.selectOption('#trialHour','9');
  await tap('#beforeDrive');
  await tap('#driveResult .updated-outdoors summary');
  assert.equal(await p.locator('#driveResult .hour-strip i').count(),80);
  assert.equal(await p.locator('#driveResult .hour-strip .away').count(),0);
  await tap('#driveResult .hour-switch label:last-of-type');
  assert(await p.isVisible('#driveResult .gain-hours'));
  assert.equal(await p.locator('#driveResult .gain-hours td').count(),40);
  assert.equal(await p.locator('#driveResult .gain-hours td.revised').count(),0);
  await tap('#driveResult .gain-hours button[data-day="0"][data-hour="11"]');
  assert.equal(await p.locator('#gainDetail .gain-values span').count(),12);
  assert.doesNotMatch(await p.innerText('#gainDetail'),/Unchanged|Saved forecast/);
  assert.match(await p.innerText('#gainDetail'),/Setup by 9 AM/);
  assert.doesNotMatch(await p.innerText('#driveResult .gain-hours'),/still favor|since the saved/);
  await fit();
  await tap('#driveResult .hour-switch label:nth-of-type(2)');
  assert.match(await p.innerText('#driveResult .outdoor-table'),/When to start two hours outside/);
  assert.equal(await p.locator('#driveResult .prior-starts').count(),0);
  assert.doesNotMatch(await p.innerText('#driveResult .outdoor-table'),/Earliest setup/);
  assert.equal(await p.isVisible('#originalTrip .outdoor-table'),false);
  await tap('#originalTrip > summary');
  assert.equal(await p.innerText('#originalTrip .outdoor-table'),display);
  await tap('#driveResult .wind-test summary');
  assert.equal(await p.locator('#driveResult .wind-scenarios tbody tr').count(),4);
  assert.doesNotMatch(await p.innerText('#driveResult '+example+' td:first-of-type'),/ to /);
  assert.equal(await saved(),original);
  await fit();
  await tap('#replan');
  await p.selectOption('#origin',later.origin);
  await tap('#driveList summary');
  assert.equal(await p.locator('.road-pair,.road-headline').count(),0);
  assert.match(await p.innerText('#driveList'),/Road unknown/);
  await fit();
  assert.equal(await saved(),original);
  // The old snapshot has no joint example. Never invent one on reload.
  const legacy=JSON.parse(original);
  delete legacy[0].plan.windTest.split;
  for(const site of [legacy[0].plan.home,...legacy[0].plan.alternatives]){
    for(const day of site.daily.slice(2))delete day.slots;
  }
  await p.evaluate(history=>localStorage.setItem('baja.wind.plans.v1',JSON.stringify(history)),legacy);
  await p.reload();
  await tap('#tripButton');
  await tap('#originalTrip .hour-balance summary');
  assert.equal(await p.locator('#originalTrip .outdoor-table').count(),0);
  assert.equal(await p.locator('#originalTrip .tradeoffs').count(),0);
  assert(await p.isVisible('#originalTrip .hour-totals'));
  await tap('#originalTrip .wind-test summary');
  assert.equal(await p.locator('#originalTrip .wind-scenarios tbody tr').count(),3);
  assert.doesNotMatch(await p.innerText('#originalTrip .wind-test'),/1 mph/);
  assert.deepEqual(JSON.parse(await saved()),legacy);
  assert.deepEqual(errors,[]);
  await p.close();
  console.log(width,'road tests, wind examples, stretches, start times, travel drafts, saved and legacy plans and offline fallback passed');
}
(async()=>{
  const browser=await chromium.launch({headless:true});
  try{for(const width of [320,390,768,1366])await check(browser,width)}
  finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
