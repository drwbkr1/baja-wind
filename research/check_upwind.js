// Offline smoke test on a complete private atlas, isolated from saved browser decisions.
'use strict';
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const {resolve}=require('node:path');
const {pathToFileURL}=require('node:url');
const file=pathToFileURL(resolve(__dirname,'../data/sites/index.html')).href;

async function check(browser,width){
  const touch=width<700;
  const page=await browser.newPage({offline:true,hasTouch:touch,viewport:{width,height:820}});
  const tap=s=>touch?page.tap(s):page.click(s);
  const errors=[];
  page.on('pageerror',()=>errors.push('Script error'));
  page.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('Network request')});
  page.setDefaultTimeout(6500);
  await page.goto(file);
  const count=await page.evaluate(()=>{
    Date.now=()=>Date.parse(forecast.fetched);
    refreshScores();
    const eligible=sites.filter(s=>outlook.bySite[s.id]);
    const pairs=layers.upwind;
    if(!pairs||eligible.length!==Object.keys(pairs).length)throw Error('Need complete layer');
    for(const s of eligible){
      const pair=pairs[s.id];
      for(const d of outlook.bySite[s.id].days){
        for(const h of d.hours){
          const sample=Wind.upwind(outlook,s,pair,h);
          if(!h.speed||h.direction==null){
            if(sample)throw Error('Unexpected direction');
            continue;
          }
          const k=Math.floor(((h.direction+11.25)%360)/22.5);
          if(sample.from!==Wind.direction(h.direction)||sample.rays[0]!==pair.pin.rays[k]||
             sample.rays[1]!==pair.cell.rays[k])throw Error('Changed sector or point');
        }
      }
    }
    const s=eligible.find(s=>pairs[s.id].pin.land&&outlook.bySite[s.id].days[1].hours[12]?.speed);
    choose(s);
    seeMore('wind',1,s);
    return eligible.length;
  });
  const snapshot=()=>page.evaluate(()=>JSON.stringify([outlook.bySite[detailSite.id].days.map(d=>d.comfort),
      picks.map(s=>s.id),localStorage]));
  const before=await snapshot();
  const comparison=await page.evaluate(()=>{
    const s=sites.find(t=>layers.shorePair?.[t.id]?.localLand&&!layers.shorePair[t.id].globalLand);
    return s?.id;
  });
  const verify=async()=>{
    assert.equal(await page.evaluate(()=>{
      const box=document.querySelector('#wind .upwind');
      const h=inspectedHour(),sample=Wind.upwind(outlook,detailSite,layers.upwind[detailSite.id],h);
      if(!box?.open||box.scrollWidth>box.clientWidth+1||Number(box.dataset.at)!==h.utc)return false;
      if(!sample)return !box.querySelector('.shore-strip');
      const rays=[...box.querySelectorAll('.shore-strip')].map(strip=>
        [...strip.children].map(i=>i.className.at(-1)).join(''));
      return rays.length===2&&rays.every((ray,i)=>ray===sample.rays[i])&&
        box.querySelector('summary').textContent.includes(' · '+sample.from);
    }),true);
  };
  assert.equal(await page.locator('.upwind[open]').count(),0);
  await tap('.upwind summary');
  await verify();
  await page.locator('#wind .scrub').press('ArrowRight');
  await verify();
  await tap('#wind [data-view="wind"]');
  await verify();
  await tap('#wind [data-day="2"]');
  await verify();
  await tap('#wind .hour-scroll tr:first-child th:nth-child(4)');
  await verify();
  assert.equal(await page.evaluate(()=>inspectedHour().hour),2);
  assert.equal(await snapshot(),before);
  if(comparison){
    await tap('#closeSite');
    await page.evaluate(id=>seeMore('about',1,sites.find(s=>s.id===id)),comparison);
    const host='#siteDialog .pin-map ';
    const line=page.locator(host+'.second-shore');
    assert(await line.isVisible());
    assert.match(await page.innerText(host+'.shore-check'),/disagree/);
    await tap(host+'.shore-check summary');
    assert(!(await line.isVisible()));
    await tap(host+'[data-width="1"]');
    assert(!(await line.isVisible()));
    await tap(host+'.shore-check summary');
    assert(await line.isVisible());
    await tap(host+'[data-width="4"]');
    assert(await line.isVisible());
    assert(await page.locator(host+'.pin-art').evaluate(el=>el.scrollWidth<=el.clientWidth+1));
    await tap('#tabs [data-tab="wind"]');
    assert.match(await page.innerText('#wind .upwind summary'),/Shorelines disagree/);
    await page.evaluate(()=>{
      let changed=0;
      const panel=document.createElement('div');
      for(const s of sites){
        const other=layers.upwindPair?.[s.id],pair=layers.upwind[s.id],d=outlook.bySite[s.id]?.days[1];
        if(!other||!d)continue;
        const h=d.hours.find(t=>Wind.upwind(outlook,s,pair,t,other)?.changed);
        if(!h)continue;
        Wind.show(panel,outlook,s,1,()=>{},'comfort',()=>{},h.utc,pair,other);
        if(!panel.querySelector('.shore-difference')?.textContent.includes('OpenStreetMap'))
          throw Error('Missing contrast sensitivity');
        changed++;
      }
      // This test also works on forecasts with no changed sectors.
      const s=detailSite,entry=layers.shorePair[s.id];
      entry.pin[0]+=.001;
      if(LocalMap.view(s).includes('shore-check'))throw Error('Stale local shoreline');
      entry.pin[0]=s.lat;
      return changed;
    });
  }
  await page.evaluate(()=>{
    const panel=document.createElement('div'),s=detailSite,k=s.id,pair=layers.upwind[k];
    const data=forecast.data[k],bad={...data,speed:data.speed.map(()=>null)};
    const attempt=(fc,p,time=Date.now())=>{
      Wind.show(panel,Wind.build(fc,sites,time),s,1,()=>{},'comfort',()=>{},null,p);
      if(panel.querySelector('.upwind'))throw Error('Unexpected shoreline display');
    };
    attempt(forecast,null);
    attempt(null,pair);
    attempt({...forecast,conflict:true},pair);
    attempt({...forecast,failed:true},pair);
    attempt(forecast,pair,Date.parse(forecast.init)+86400000);
    attempt(forecast,pair,Date.parse(forecast.init));
    attempt({...forecast,data:{[k]:bad}},pair);
    attempt({...forecast,data:{[k]:{...data,lat:data.lat+.001}}},pair);
    const water=sites.find(t=>layers.upwind[t.id]?.pin.land===false);
    if(water){
      Wind.show(panel,outlook,water,1,()=>{},'comfort',()=>{},null,layers.upwind[water.id]);
      if(!panel.textContent.includes('Check pin location'))throw Error('Missing pin caution');
    }
  });
  assert.deepEqual(errors,[]);
  await page.close();
  console.log(width,count,'pins, selected hours, score stability and unavailable comparisons passed');
}

(async()=>{
  const browser=await chromium.launch({headless:true});
  try{for(const width of [320,390,768,1366])await check(browser,width)}
  finally{await browser.close()}
})().catch(e=>{console.error(e.message.slice(0,180),e.stack.split('\n').filter(l=>l.includes('at check (')));process.exitCode=1});
