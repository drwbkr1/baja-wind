// Exercise a private build with both reference layers. Never print individual pins.
'use strict';
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const {resolve}=require('node:path');
const {pathToFileURL}=require('node:url');
const {readFileSync}=require('node:fs');
const file=resolve(__dirname,'../data/sites/index.html');
const records=JSON.parse(readFileSync(resolve(__dirname,'../data/sites/map-leads.json'),'utf8')).data.records;
const kinds=['explore','water'];
const select=(kind,root='#placeOptions')=>root+' [data-overlay="'+kind+'"]';

async function check(browser,width){
  const touch=width<741;
  const p=await browser.newPage({offline:true,hasTouch:touch,viewport:{width,height:width===320?640:850}});
  const errors=[];
  p.on('pageerror',e=>errors.push(e.message));
  p.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('Unexpected network request')});
  p.setDefaultTimeout(4800);
  const tap=selector=>touch?p.tap(selector):p.click(selector);
  await p.goto(pathToFileURL(file).href);
  const choices=()=>p.evaluate(()=>[visible.map(s=>s.id),picks.map(s=>s.id),selected?.id,home?.id,
    layers.windPoints.length,sites.length,JSON.stringify(localStorage)]);
  const before=await choices();
  const view=()=>p.evaluate(()=>[zoom,cx,cy]);
  const full=await view();
  const marker=kind=>'#geo [data-'+kind+']';
  const counts=await p.evaluate(()=>['camp_group','water'].map(key=>layers.leads.filter(r=>r.kind===key&&
    (key==='water'||!sites.some(s=>Planner.distance({lat:r.point[1],lon:r.point[0]},s)<=r.radius_km))).length));
  assert.ok(counts.every(n=>n>0));
  assert.ok(await p.evaluate(expected=>expected.length===layers.leads.length&&expected.every((r,i)=>{
    const actual=layers.leads[i];
    return actual.status==='unverified'&&r.kind===actual.kind&&r.point.every((x,j)=>x===actual.point[j])&&
      r.camp_positions===actual.camp_positions&&r.radius_km===actual.radius_km;
  }),records));
  await tap('#mapLayers summary');
  for(const [i,kind] of kinds.entries()){
    assert.equal(await p.isChecked(select(kind)),false);
    assert.equal(await p.locator(marker(kind)).count(),0);
    await tap(select(kind));
    assert.equal(await p.locator('#placeFinder [data-leads="'+kind+'"] option').count(),counts[i]);
    const ids=await p.locator(marker(kind)).evaluateAll((nodes,k)=>nodes.flatMap(n=>n.dataset[k].split(',')),kind);
    assert.equal(new Set(ids).size,counts[i]);
    assert.equal(ids.length,counts[i]);
    if(!i)assert.equal(await p.locator(marker('water')).count(),0);
  }
  await tap('#mapLayers summary');
  assert.deepEqual(await view(),full);
  for(const [i,kind] of kinds.entries()){
    const cluster='#geo [data-'+kind+'*=","]';
    await tap(cluster);
    const card='.canvas .place-info';
    assert.match(await p.innerText(card),/unverified/i);
    await tap(card+' [data-group]');
    assert.ok((await view())[0]>full[0]);
    assert.equal(await p.isVisible(card),false);
    await tap('#fit');
    await tap(cluster);
    await tap(card+' [data-center]');
    assert.match(await p.innerText(card),i?/drinkability unknown/:/Still needs exploring/);
    assert.equal(await p.locator(card+' a').count(),0);
    assert.equal(await p.locator('#geo .lead-area').count(),i?0:1);
    assert.equal(await p.locator(marker(kind)+'.highlight').count(),1);
    const zoomed=await view();
    await tap(card+' [data-dismiss]');
    assert.equal(await p.locator('#geo .lead-area').count(),0);
    await tap('#mapLayers summary');
    await tap(select(kind));
    assert.equal(await p.locator(marker(kind)).count(),0);
    assert.ok(await p.isChecked(select(kinds[1-i])));
    assert.deepEqual(await view(),zoomed);
    await tap(select(kind));
    await tap('#mapLayers summary');
    await tap('#fit');
    // Every finder entry must center on its own exact source point, even when grouped.
    const n=await p.evaluate(k=>{
      const options=Array.from($('placeFinder').querySelectorAll('[data-leads="'+k+'"] option'));
      const subset=layers.leads.filter(r=>r.kind===(k==='water'?'water':'camp_group'));
      for(const opt of options){
        $('placeFinder').value=opt.value;
        $('placeFinder').onchange();
        const pin=$('geo').querySelector('[data-'+k+'].highlight');
        const node=document.querySelector('.canvas .place-info');
        const index=Number(node.querySelector('b').textContent.split(' ').at(-1))-1;
        const row=subset[index];
        const [x,y]=pt(row.point);
        const circle=$('geo').querySelector('.lead-area ellipse');
        if(!pin||pin.dataset[k]!==opt.value.split('-')[1]||cx!==x||cy!==y||node.hidden||
           !node.innerText.includes(row.point[1]+', '+row.point[0])||node.scrollWidth>node.clientWidth+1||
           (k==='water'?!!circle:!circle||Math.abs(Number(circle.getAttribute('ry'))-
             row.radius_km*61*zoom/(6371*Math.PI/180))>1e-6))throw Error('Unexpected reference placement');
        const button=node.querySelector('[data-check-lead]');
        if(k==='water'){
          if(button||!node.querySelector('[data-verify-water]'))throw Error('Expected a water verification action');
          continue;
        }
        const expected=sites.filter(s=>Planner.distance({lat:row.point[1],lon:row.point[0]},s)<=row.radius_km);
        const shore=layers.leadShore?.[index];
        const report=layers.leadEvidence?.[index];
        if(expected.length||!button||!node.querySelector('[data-new-pin]')||
           opt.textContent.includes('Access note')!==!!report)throw Error('Unexpected area action');

        if(button.getBoundingClientRect().bottom>node.getBoundingClientRect().bottom+1)
          throw Error('Hidden area check');
        button.click();
        const dialog=$('leadCheck'),listed=[...dialog.querySelectorAll('.listed-pin')];
        if(!dialog.open||$('leadHeading').textContent!==node.querySelector('b').textContent||
           listed.length!==expected.length)throw Error('Wrong area or listings');
        const note=dialog.querySelector('.access-note');
        if(!!note!==!!report)throw Error('Wrong access note');
        if(report){
          if(!button.textContent.includes('Access note')||note.querySelector('b').textContent!==report.place||
             !note.textContent.includes(report.note)||!note.textContent.includes(report.checked)||
             report.km>row.radius_km)throw Error('Incorrect report');
          note.querySelector('summary').click();
          const links=[...note.querySelectorAll('a')];
          if(!note.querySelector('details').open||links.length!==report.sources.length||
             links.some((a,i)=>a.protocol!=='https:'||!a.relList.contains('noreferrer')||
               a.getAttribute('href')!==report.sources[i].url||a.textContent!==report.sources[i].title))
            throw Error('Check access sources');
        }
        const photo=dialog.querySelector('.satellite img'),image=layers.leadViews?.[index];
        if(!!photo!==!!image||image&&(!photo.src.endsWith(image.jpeg)||
           Math.abs(parseFloat(dialog.querySelector('mark').style.width)-200000*row.radius_km/image.span)>.001))
          throw Error('Incorrect satellite context');
        if(shore?.landCount>=2){
          for(const [range,key] of [[1,'near'],[10,'far']]){
            const toggle=dialog.querySelector('[data-range="'+range+'"]');
            toggle.click();
            const arcs=[...dialog.querySelectorAll('svg path')];
            if(toggle.getAttribute('aria-pressed')!=='true'||arcs.length!==16||
              arcs.some((e,i)=>(e.getAttribute('fill')==='#ae491d')!==shore[key].includes(i)))
              throw Error('Unexpected exposure direction');
          }
          const split=shore.localLand!==shore.globalLand;
          if(node.innerText.includes('Shorelines disagree')!==split)throw Error('Incorrect map caution');
          dialog.querySelector('.guide-note').open=true;
        }else if(dialog.querySelector('svg'))throw Error('Insufficient map coverage');
        if(dialog.scrollWidth>dialog.clientWidth+1)throw Error('Area dialog overflow');
        $('closeLead').click();
        if(cx!==x||cy!==y||node.hidden)throw Error('Lost position after area check');
      }
      return options.length;
    },kind);
    assert.equal(n,counts[i]);
    await tap('#fit');
    assert.deepEqual(await choices(),before);
    const local='#siteDialog .pin-map';
    const nearby=await p.evaluate(k=>{
      const s=sites.find(site=>LocalMap.view(site)&&Places.local(site,.1).pins.includes('data-'+k));
      if(!s)return false;
      seeMore('about',1,s);
      return true;
    },kind);
    if(!nearby){
      assert.equal(kind,'explore','Expected a water stop on a local map');
      continue;
    }
    assert.ok(await p.isChecked(select(kind,local)));
    await tap(local+' [data-'+kind+']');
    if(await p.isVisible(local+' [data-center]'))await tap(local+' [data-center]');
    assert.match(await p.innerText(local+' .place-info'),i?/drinkability unknown/:/km radius/);
    if(await p.isVisible(local+' [data-check-lead]')){
      await tap(local+' [data-check-lead]');
      assert(await p.isVisible('#leadCheck'));
      await p.keyboard.press('Escape');
      assert(await p.isHidden('#leadCheck'));
      assert(await p.isVisible(local+' .place-info'));
    }
    await tap(local+' [data-width="1"]');
    assert.equal(await p.isVisible(local+' .place-info'),false);
    await tap(select(kind,local));
    await tap('#closeSite');
    assert.equal(await p.isChecked(select(kind)),false);
    await tap('#mapLayers summary');
    await tap(select(kind));
    await tap('#mapLayers summary');
  }
  await tap('#reset');
  for(const kind of kinds)assert.equal(await p.isChecked(select(kind)),false);
  assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  assert.deepEqual(errors,[]);
  await p.close();
  console.log(width,'offline groups, exact positions, coverage, imagery, access notes, compass, toggles and close-ups passed');
}

(async()=>{
  const browser=await chromium.launch({headless:true});
  try{
    for(const w of [320,390,768,1366])await check(browser,w);
    const p=await browser.newPage({offline:true});
    const html=readFileSync(file,'utf8');
    await p.setContent(html.replace('const Places=(()=>{','delete layers.leads;const Places=(()=>{'));
    assert.equal(await p.locator('.lead-options').count(),0);
    assert.ok(await p.locator('#marker [data-id]').count());
    assert.ok(await p.locator(select('diving')).count());
    await p.close();
    console.log('Atlas without private references passed');
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
