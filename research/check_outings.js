// Exercise every private pin offline. No image or trip keys in public output.
'use strict';
const assert=require('node:assert/strict');
const {chromium}=require('playwright-core');
const {pathToFileURL}=require('node:url');
const {resolve}=require('node:path');
const {readFileSync}=require('node:fs');
const file=resolve(__dirname,'../data/sites/index.html');

async function check(browser,width){
  const touch=width<=390;
  const p=await browser.newPage({offline:true,hasTouch:touch,viewport:{width,height:touch?720:850}});
  p.setDefaultTimeout(5000);
  const errors=[];
  p.on('pageerror',e=>errors.push(e.message));
  p.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('Network request')});
  await p.goto(pathToFileURL(file).href);
  const tap=sel=>touch?p.tap(sel):p.click(sel);
  const state=()=>p.evaluate(()=>[visible.map(s=>s.id),selected?.id,picks.map(s=>s.id),home?.id]);
  const before=await state();
  const {birds,stars,camps}=await p.evaluate(()=>({birds:layers.outings.birding,
    stars:layers.outings.stars,camps:sites.length}));
  assert.ok(birds.length&&stars.length);
  assert.equal(await p.locator('#marker .guide-star').count(),await p.locator('.stop .guide-mark').count());
  assert.equal(await p.locator('#geo [data-birds]').count(),0);
  await tap('#mapLayers summary');
  await tap('#placeOptions [data-overlay="birding"]');
  assert.equal(await p.locator('#geo [data-dives]').count(),0);
  const ids=await p.locator('#geo [data-birds]').evaluateAll(els=>els.flatMap(el=>el.dataset.birds.split(',')));
  assert.equal(new Set(ids).size,birds.length);
  await tap('#mapLayers summary');
  await tap('#geo [data-birds]');
  if(await p.isVisible('.canvas [data-center]'))await tap('.canvas [data-center]');
  assert.match(await p.innerText('.canvas .place-info'),/Town reference/);
  for(const [i,b] of birds.entries()){
    await tap('#mapLayers summary');
    await p.selectOption('#placeFinder','birding-'+i);
    assert.equal(await p.locator('.canvas .outing>a').getAttribute('href'),b.url);
    assert.equal(await p.locator('#geo [data-birds].highlight').count(),1);
  }
  assert.deepEqual(await state(),before);
  await tap('#reset');
  assert.equal(await p.locator('[data-birds]').count(),0);
  for(const [i,e] of stars.entries()){
    await tap('#mapLayers summary');
    await tap('#showPicks');
    await p.selectOption('#guideRegion',{label:e.region});
    const btn='#guideList [data-star="'+i+'"]';
    const links=await p.locator(btn).evaluate(el=>Array.from(el.parentElement.querySelectorAll('a'),a=>a.getAttribute('href')));
    assert.equal(new Set(links).size,e.sources.length);
    assert.ok(links.length>=2&&links.every(url=>url.startsWith('https://')));
    await tap(btn);
    assert.equal(await p.isVisible('#guidePicks'),false);
    if(e.activity==='camp'){
      assert.equal(await p.innerText('#siteName'),e.name);
      assert.equal(await p.locator('#about .guide-note a').count(),links.length);
      await tap('#closeSite');
    }else{
      assert.equal(await p.locator('.canvas .guide-note a').count(),links.length);
      assert.ok(await p.locator('.canvas [data-birds].highlight,.canvas [data-dives].highlight').count());
    }
  }
  await tap('#reset');
  const counts=await p.evaluate(async()=>{
    let photos=0,satellites=0,galleries=0,satelliteOnly=0;
    for(const s of sites){
      seeMore('about',1,s);
      const box=$('about'),sat=box.querySelector('.satellite img'),ground=box.querySelector('.ground-photo img');
      const expected=layers.campViews[s.id];
      if(!sat||!sat.alt.includes(s.name)||sat.src!=='data:image/jpeg;base64,'+expected.satellite.jpeg)
        throw Error('Missing or misplaced satellite image');
      if(Boolean(ground)!==Boolean(expected.photo)||ground&&ground.src!=='data:image/jpeg;base64,'+expected.photo.jpeg)
        throw Error('Missing or misplaced ground photo');
      if(ground){
        photos++;
        if(!box.querySelector('.ground-photo a[href^="https://creativecommons.org/"]'))throw Error('Missing credit');
        box.querySelector('.also-satellite').open=true;
      }
      for(const image of box.querySelectorAll('.camp-media img')){
        await image.decode();
        if(!image.naturalWidth||!image.src.startsWith('data:image/jpeg;base64,'))throw Error('Broken image');
      }
      satellites++;
      const gallery=box.querySelector('.gallery-link a');
      if(gallery?.getAttribute('href')!==expected.gallery?.url)throw Error('Wrong photo report');
      if(gallery){
        if(gallery.protocol!=='https:'||gallery.target!=='_blank'||!gallery.relList.contains('noreferrer'))
          throw Error('Unexpected gallery link');
        galleries++;
      }else if(!ground)satelliteOnly++;
      if($('siteDialog').scrollWidth>$('siteDialog').clientWidth+1)throw Error('Dialog overflow');
      $('siteDialog').close();
    }
    return {photos,satellites,galleries,satelliteOnly};
  });
  assert.equal(counts.satellites,camps);
  assert.ok(counts.photos>0&&counts.galleries>0);
  assert.deepEqual(await state(),before);
  assert.deepEqual(errors,[]);
  console.log(width,'offline trips',birds.length,'regional picks',stars.length,counts);
  await p.close();
}

(async()=>{
  const browser=await chromium.launch({headless:true});
  try{
    for(const width of [320,390,768,1366])await check(browser,width);
    const p=await browser.newPage({offline:true});
    const errors=[];
    p.on('pageerror',e=>errors.push(e.message));
    const html=readFileSync(file,'utf8').replace('const FieldGuide=',
      'delete layers.outings;delete layers.campViews;const FieldGuide=');
    await p.setContent(html);
    await p.evaluate(()=>seeMore('about',1,sites[0]));
    assert.ok(await p.isVisible('#about .pin-map'));
    assert.equal(await p.locator('.guide-star,.camp-media,[data-overlay="birding"]').count(),0);
    assert.deepEqual(errors,[]);
    console.log('Original atlas without supplements passed');
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
