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
    const turns={hours:0,strong:0,holds:0};
    const example={};
    for(const s of eligible){
      const pair=pairs[s.id];
      const other=layers.upwindPair?.[s.id];
      const classify=(a,b)=>a>=90&&b<=30?'pin':b>=90&&a<=30?'model point':'';
      const independently=i=>{
        const count=ray=>Array.from(ray,Number).reduce((a,b)=>a+b);
        const global=classify(count(pair.pin.rays[i]),count(pair.cell.rays[i]));
        return global===classify(other.pinCounts[i],other.cellCounts[i])?global:null;
      };
      for(const [offset,d] of outlook.bySite[s.id].days.entries()){
        for(const h of d.hours){
          const sample=Wind.upwind(outlook,s,pair,h);
          const turn=Wind.directionCheck(outlook,s,pair,h,other);
          if(!h.speed||h.direction==null){
            if(sample||turn)throw Error('Unexpected direction');
            continue;
          }
          const k=Math.floor(((h.direction+11.25)%360)/22.5);
          if(sample.from!==Wind.direction(h.direction)||sample.rays[0]!==pair.pin.rays[k]||
             sample.rays[1]!==pair.cell.rays[k])throw Error('Changed sector or point');
          const land=pair.pin.land&&other?.localLand;
          const strong=land&&independently(k);
          if(!!strong!==!!turn)throw Error('Wrong eligibility for adjacent directions');
          const daytime=land&&Planner.eligible(s)&&offset>=1&&offset<=5&&h.hour>=9&&h.hour<17;
          if(daytime)turns.hours++;
          if(!turn)continue;
          const expected=[(k+15)%16,k,(k+1)%16].map(independently);
          if(turn.holds!==expected.every(v=>v===strong)||
             !turn.directions.every((v,i)=>v.more===expected[i]))throw Error('Wrong adjacent direction');
          if(daytime){
            turns.strong++;
            if(turn.holds)turns.holds++;
            example[turn.holds]??={id:s.id,utc:h.utc,offset};
          }
        }
      }
    }
    const s=eligible.find(s=>pairs[s.id].pin.land&&outlook.bySite[s.id].days[1].hours[12]?.speed);
    choose(s);
    seeMore('wind',1,s);
    return {pins:eligible.length,...turns,example};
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
      const turn=Wind.directionCheck(outlook,detailSite,layers.upwind[detailSite.id],h,
        layers.upwindPair?.[detailSite.id]);
      const angles=[...box.querySelectorAll('.shore-angles b')];
      if(angles.length!==(turn?3:0)||angles.some((b,i)=>b.textContent.split(' ')[0]!==turn.directions[i].from)||
        box.querySelector('summary').textContent.includes('Varies by direction')!==(turn?.holds===false))return false;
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
  for(const ex of Object.values(count.example)){
    await tap('#closeSite');
    await page.evaluate(({id,utc,offset})=>seeMore('wind',offset,sites.find(s=>s.id===id),utc),ex);
    if(!await page.locator('.upwind[open]').count())await tap('.upwind summary');
    await verify();
    await page.locator('#wind .scrub').press('ArrowLeft');
    await verify();
  }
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
  console.log(width,count.pins,'pins, selected hours, score stability and unavailable comparisons passed',
    count.hours,'daytime land hours,',count.strong,'strong,',count.holds,'hold on both sides');
}

(async()=>{
  const browser=await chromium.launch({headless:true});
  try{for(const width of [320,390,768,1366])await check(browser,width)}
  finally{await browser.close()}
})().catch(e=>{console.error(e.message.slice(0,180),e.stack.split('\n').filter(l=>l.includes('at check (')));process.exitCode=1});
