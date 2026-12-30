// Run on a private local build with both optional layers and campsite close-ups.
'use strict';
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const {resolve}=require('node:path');
const {pathToFileURL}=require('node:url');
const {readFileSync}=require('node:fs');
const file=resolve(__dirname,'../data/sites/index.html');

async function check(browser,width){
  const touch=width<741;
  const page=await browser.newPage({offline:true,hasTouch:touch,viewport:{width,height:width===320?640:850}});
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  page.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('Network request')});
  page.setDefaultTimeout(5000);
  const tap=selector=>touch?page.tap(selector):page.click(selector);
  await page.goto(pathToFileURL(file).href);
  const state=()=>page.evaluate(()=>[visible.map(s=>s.id),selected?.id,picks.map(s=>s.id),home?.id]);
  const original=await state();
  const [towns,dives]=await page.evaluate(()=>[layers.resupply.items.length,layers.diving.items.length]);
  assert.ok(towns>0&&dives>0);
  assert.equal(await page.locator('#resupplyAreas [data-town]').count(),towns);
  assert.equal(await page.locator('#diveCenters [data-dives]').count(),0);
  await tap('#mapLayers summary');
  const birds=await page.evaluate(()=>layers.outings?.birding.length||0);
  assert.equal(await page.locator('#placeFinder optgroup option').count(),towns+dives+birds);
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
  const menu=await page.locator('#layerMenu').boundingBox();
  assert.ok(menu.x>=0&&menu.x+menu.width<=width);
  await tap('#placeOptions [data-overlay="diving"]');
  await tap('#placeOptions [data-overlay="resupply"]');
  assert.equal(await page.isVisible('#resupplyAreas'),false);
  await tap('#roadToggle input');
  assert.equal(await page.isVisible('#highways'),false);
  await tap('#mapLayers summary');
  const ids=await page.locator('#diveCenters [data-dives]').evaluateAll(nodes=>
    nodes.flatMap(n=>n.dataset.dives.split(',').map(Number)).sort((a,b)=>a-b));
  assert.deepEqual(ids,Array.from({length:dives},(_,i)=>i));
  const cluster='#geo [data-dives*=","]';
  const count=(await page.locator(cluster).first().getAttribute('data-dives')).split(',').length;
  await tap(cluster);
  assert.equal(await page.locator('.canvas [data-center]').count(),count);
  const choice=await page.locator('.canvas [data-center]').first().getAttribute('data-center');
  await tap('.canvas [data-center]');
  assert.equal(await page.locator('#geo [data-dives].highlight').getAttribute('data-dives'),choice);
  assert.ok(await page.isVisible('.canvas .place-info a'));
  await tap('.canvas [data-dismiss]');
  const find=async label=>{
    await tap('#mapLayers summary');
    await page.selectOption('#placeFinder',{label});
    assert.equal(await page.isVisible('#layerMenu'),false);
  };
  await find('Loreto');
  assert.ok(await page.isChecked('#placeOptions [data-overlay="resupply"]'));
  assert.equal(await page.isChecked('#roads'),false);
  await tap('.canvas [data-dismiss]');
  // The representative point is at the center after "Find a place".
  const box=await page.locator('#geo').boundingBox();
  const x=box.x+box.width/2,y=box.y+box.height/2;
  if(touch)await page.touchscreen.tap(x,y);
  else await page.mouse.move(x,y);
  const info=touch?'.canvas .place-info':'.canvas .place-tip';
  assert.equal(await page.isVisible(info),true);
  assert.match(await page.innerText(info),/Loreto/);
  await find('La Paz · The Dive Gurus');
  const chosen=await page.locator('#geo [data-dives].highlight').getAttribute('aria-label');
  assert.equal(chosen,'The Dive Gurus');
  await tap('#fit');
  assert.equal(await page.isVisible('.canvas .place-info'),false);
  assert.deepEqual(await state(),original);
  await page.evaluate(()=>{
    const camp=sites.find(s=>LocalMap.view(s)&&Places.local(s,.1).pins&&Places.local(s,.1).shapes);
    seeMore('about',1,camp);
  });
  const host='#siteDialog .pin-map ';
  assert.ok(await page.isVisible(host+'[data-town]'));
  assert.ok(await page.isVisible(host+'[data-dives]'));
  await tap(host+'[data-dives]');
  if(await page.isVisible(host+'[data-center]'))await tap(host+'[data-center]');
  assert.ok(await page.isVisible(host+'.place-info a'));
  await tap(host+'[data-width="1"]');
  assert.equal(await page.isVisible(host+'.place-info'),false);
  await tap(host+'[data-overlay="diving"]');
  assert.equal(await page.locator('#geo [data-dives]').count(),0);
  await tap(host+'[data-overlay="resupply"]');
  assert.equal(await page.locator(host+'[data-town]').count(),0);
  await tap('#closeSite');
  await tap('#reset');
  assert.ok(await page.isChecked('#roads'));
  assert.ok(await page.isChecked('#placeOptions [data-overlay="resupply"]'));
  assert.equal(await page.isChecked('#placeOptions [data-overlay="diving"]'),false);
  assert.deepEqual(await state(),original);
  assert.deepEqual(errors,[]);
  await page.close();
  console.log('Map interactions passed at',width,'px');
}

(async()=>{
  const browser=await chromium.launch({headless:true});
  try{
    for(const width of [320,390,768,1366])await check(browser,width);
    const html=readFileSync(file,'utf8');
    for(const missing of [['diving'],['resupply'],['diving','resupply']]){
      const page=await browser.newPage({offline:true});
      const errors=[];
      page.on('pageerror',e=>errors.push(e.message));
      await page.setContent(html.replace('const Places=(()=>{',missing.map(k=>'delete layers.'+k+';').join('')+'const Places=(()=>{'));
      assert.ok(await page.locator('#marker [data-id]').count()>0);
      assert.equal(await page.isVisible('#highways'),true);
      for(const key of ['resupply','diving']){
        assert.equal(await page.locator('[data-overlay="'+key+'"]').count(),Number(!missing.includes(key)));
      }
      assert.deepEqual(errors,[]);
      await page.close();
    }
    console.log('Independent layer fallbacks passed');
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
