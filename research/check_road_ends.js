// Replay only archived inputs. The UI check runs in disposable offline profiles.
'use strict';
const {readFileSync}=require('node:fs');
const assert=require('node:assert/strict');
const P=require('./planner.js'),W=require('./wind.js'),Fit=require('./pick_fit.js');

function replay(source){
  const rows=require('./check_card_roads.js').replay(source);
  const {sites,runs,layers}=source;
  const models=runs.map(f=>f&&W.build(f,sites,Date.parse(f.fetched)));
  const details=[];
  for(const {kind,index,days,origin,target,drives} of rows){
    if(kind!=='move'||drives[target].road!=='missing')continue;
    const model=models[index],options={...P.defaults,origin,days};
    const p=P.evaluate(sites,model,options),a=p.alternatives[0];
    assert.equal(p.target,target);
    const warning=Fit.road(p,target,layers,sites);
    assert.equal(warning?.kind,'missing');
    const info=warning.ends;
    const side=info?.side||'other',outcome=info?.outcome||'incomplete';
    const drive={origin,destination:target,date:p.dates[0]},arrival={...drive,hour:12};
    const test=road=>{
      const r=P.evaluate(sites,model,{...options,drive,arrival,road});
      assert(['stay','move'].includes(r.kind)&&r.alternatives[0].id===target);
      return r.kind==='move';
    };
    const noon=test(undefined);
    const wide=P.roadTotals(layers,p.home,a).km.slice(2);
    const trials=wide.map(k=>Number.isInteger(k)&&k>0?
      test({...drive,km:Math.max(P.minimumRoad(a),k),blocked:false}):null);
    details.push({index,days,origin,target,side,outcome,noon,trials});
  }
  return {rows,details};
}
if(process.argv.includes('--replay')){
  process.stdout.write(JSON.stringify(replay(JSON.parse(readFileSync(0,'utf8')))));
}else{
  require('./check_pick_fit.js').browserChecks(check).catch(e=>{console.error(e);process.exitCode=1});
}

async function check(browser,html,width){
  const mobile=width<=390,url='https://atlas.invalid/index.html',errors=[];
  const p=await browser.newPage({offline:true,viewport:{width,height:820},hasTouch:mobile,timezoneId:'Asia/Tokyo'});
  p.setDefaultTimeout(4000);
  p.on('pageerror',e=>errors.push(e.message));
  p.on('request',r=>{if(r.url()!==url)errors.push('Unexpected request')});
  await p.route(url,r=>r.fulfill({body:html,contentType:'text/html;charset=utf-8'}));
  await p.goto(url);
  const tap=s=>mobile?p.tap(s):p.click(s);
  const saved=()=>p.evaluate(()=>localStorage.getItem('baja.wind.plans.v1'));
  const fits=()=>p.evaluate(()=>Array.from(document.querySelectorAll(
    'html,#trip,#tripTitle,#tripStatus,.pick-name,#tripDialog,.end-maps,.pin-map,.surface-test'))
    .every(el=>el.scrollWidth<=el.clientWidth+1));
  const pair=await p.evaluate(()=>{
    for(const site of sites.filter(Planner.eligible)){
      const r=Planner.evaluate(sites,outlook,{origin:site.id,days:2});
      const ends=PickFit.road(r,r.target,layers,sites)?.ends;
      if(ends?.side==='both'&&ends.outcome==='within'&&Planner.travel(r.alternatives[0],2,12).net>=2)
        return [site.id,r.target,Planner.roadLimit(r.alternatives[0])];
    }
  });
  assert(pair);
  const [origin,target,limit]=pair;
  async function open(){
    await p.selectOption('#home',origin);
    await p.selectOption('#pickLength','2');
    await tap('#tripButton');
  }
  async function inspect(selector,index){
    const button=p.locator(selector+' [data-end-map]').nth(index);
    if(mobile)await button.tap();else await button.press('Enter');
    const map=p.locator('#tripContent .map-check');
    assert.equal(await map.locator('.pin-map').getAttribute('data-place'),pair[index]);
    assert.equal(await map.locator('[data-place][aria-pressed=true]').innerText(),index?'Destination':'Start');
    assert(await p.evaluate(()=>document.activeElement?.matches('.map-check button[data-place][aria-pressed=true]')));
    assert(await fits());
    const rect=await map.locator('.pin-art svg').last().boundingBox();
    assert(rect&&rect.y>45&&rect.y+rect.height<820);
    const back=await map.locator('.back-to-drive').boundingBox();
    assert(back&&back.y>45&&back.y+back.height<rect.y);
    const verify=async i=>{
      const ok=await map.evaluate((el,[id,role])=>{
        const s=sites.find(c=>c.id===id);
        const d=el.querySelector('.pin-access'),txt=d.innerText;
        const refs=[s.source_url,...s.check_url.split('|')].filter(Boolean).map(url=>new URL(url).href);
        const links=[...d.querySelectorAll('a')];
        return d.open&&d.querySelector('summary').innerText===role+' access · '+s.name&&
          el.querySelector('.pin-view').getAttribute('aria-label').includes(s.name)&&
          ['Current atlas',s.access_alert||'',s.access_notes,s.overnight_evidence,s.fee_detail,s.checked_on]
            .every(t=>txt.includes(t))&&refs.length===links.length&&
          links.every((a,j)=>a.href===refs[j]&&a.relList.contains('noreferrer'));
      },[pair[i],i?'Destination':'Start']);
      assert(ok,'Wrong access evidence or references for displayed end');
      assert(await fits());
    };
    await tap('.map-check .pin-access>summary');
    await verify(index);
    await tap('.map-check button[data-width="1"]');
    await verify(index);
    await tap('.map-check button[data-place="'+pair[1-index]+'"]');
    await verify(1-index);
    await tap('.map-check button[data-width="4"]');
    await verify(1-index);
    await tap('.map-check .pin-access>summary');
    await tap('#tripContent .back-to-drive');
    assert(await button.evaluate(el=>document.activeElement===el));
  }
  await open();
  assert.match(await p.innerText('#tripStatus'),/Check both entrances/);
  assert.match(await p.innerText('#tripChoice'),/No match within 1 km of either pin/);
  assert.equal(await p.locator('#tripChoice [data-end-map]').count(),2);
  await p.selectOption('#settledBy','12');
  await inspect('#tripChoice',0);
  await inspect('#tripChoice',1);
  assert.equal(await p.inputValue('#settledBy'),'12');
  assert.equal(await p.inputValue('#roadKm'),'');
  assert.equal(await saved(),null);
  await tap('#roadNote .surface-test summary');
  assert.match(await p.innerText('#roadNote'),/Start .*Destination .*OpenStreetMap/s);
  assert(await fits());
  await p.fill('#roadKm',String(limit+1));
  assert.equal(await p.locator('[data-end-map]').count(),0);
  assert.match(await p.innerText('#tripChoice'),/Stay at/);
  await p.fill('#roadKm','');
  await tap('#closeTrip');
  // Missing, stale and contradictory optional matches cannot identify a side.
  await p.evaluate(([origin,target])=>{
    layers.roadEnds[origin].vertex='near';
    layers.roadEnds[origin].line='near';
    compare();
  },pair);
  assert.match(await p.innerText('#tripStatus'),/Check destination entrance/);
  await tap('#tripButton');
  assert.equal(await p.locator('#tripChoice [data-end-map]').count(),1);
  assert.equal(await p.getAttribute('[data-end-map]','data-end-map'),target);
  await tap('#closeTrip');
  await p.evaluate(target=>{delete layers.roadEnds[target];compare()},target);
  await tap('#tripButton');
  assert.equal(await p.locator('[data-end-map]').count(),0);
  assert.match(await p.innerText('#tripChoice'),/Incomplete road data/);
  await p.reload();
  await p.evaluate(()=>{delete layers.approaches});
  await open();
  assert.match(await p.innerText('#tripStatus'),/Check both entrances/);
  assert.equal(await p.locator('[data-end-map]').count(),0);
  await p.reload();
  await open();
  await tap('#savePlan');
  await p.waitForFunction(()=>!!localStorage.getItem('baja.wind.plans.v1'));
  const record=await saved();
  assert(!/roadEnds|end-map|Wider estimates/.test(record));
  await p.reload();
  await tap('#tripButton');
  await tap('.drive-check .surface-test summary');
  await p.fill('#trialKm',String(limit));
  await inspect('.drive-check',1);
  assert.equal(await p.inputValue('#trialKm'),String(limit));
  assert.equal(await saved(),record);
  await tap('#closeTrip');
  // A later atlas can revise the start and destination independently. Neither
  // current map may quietly reproduce the original note as a new observation.
  await p.evaluate(([a,b])=>{
    for(const [id,role] of [[a,'start'],[b,'destination']]){
      const s=sites.find(site=>site.id===id);
      s.access_notes='Latest '+role+' <em>note</em>';
      s.checked_on='2027-01-01';
      s.check_url='javascript:void(0)|bad url';
    }
    compare();
  },pair);
  await tap('#tripButton');
  const original=p.locator('#originalTrip');
  await original.evaluate(d=>{d.open=true});
  await tap('#originalTrip .map-check>summary');
  for(const [i,role] of [[1,'destination'],[0,'start']]){
    await tap('#originalTrip .map-check button[data-place="'+pair[i]+'"]');
    const notes=original.locator('.pin-access');
    if(!i)assert(await notes.evaluate(d=>d.open));
    else await notes.locator('summary').click();
    assert((await notes.innerText()).includes('Latest '+role+' <em>note</em>'));
    assert.equal(await notes.locator('em').count(),0);
    assert.equal(await notes.locator('a').count(),1);
    const check=await original.evaluate(el=>{
      const box=el.querySelector('.camp-notes').cloneNode(true);
      box.querySelector('.map-check').remove();
      return box.textContent;
    });
    assert(!check.includes('Latest ')&&check.includes(JSON.parse(record)[0].plan.alternatives[0].evidence.access_notes));
  }
  assert.equal(await saved(),record);
  await tap('#closeTrip');
  assert(await p.evaluate(id=>{
    const s=sites.find(site=>site.id===id),saved={...s,pin:Planner.pin(s)};
    return !LocalMap.usable({...saved,name:s.name+' changed'})&&
      !LocalMap.usable({...saved,pin:'changed'})&&!LocalMap.usable({...saved,precision:'site'});
  },origin));
  await p.reload();
  await p.selectOption('#home',target);
  assert.doesNotMatch(await p.innerText('#tripStatus'),/entrance|wider estimates/);
  await p.evaluate(()=>{Date.now=()=>Date.parse(forecast.fetched)+48*3600000;refreshScores()});
  assert.equal(await saved(),record);
  assert.deepEqual(errors,[]);
  await p.close();
  console.log(width,'entrance maps, paired sources, changed evidence, focus, saved trial and arrival passed');
}
