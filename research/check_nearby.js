// Optional offline browser check. Uses a fresh context and no saved user decisions.
const {chromium} = require('playwright-core');
const assert = require('node:assert/strict');
const {resolve} = require('node:path');
const {pathToFileURL} = require('node:url');

async function check(browser, width) {
  const mobile = width <= 740;
  const page = await browser.newPage({offline:true, viewport:{width, height:width===320?640:850}});
  const failures = [];
  page.setDefaultTimeout(5000);
  page.on('pageerror', () => failures.push('Page error'));
  page.on('request', request => {
    if (/^https?:/.test(request.url())) failures.push('Network request');
  });
  await page.goto(pathToFileURL(resolve(__dirname, '../data/sites/index.html')).href);
  const value = id => page.inputValue('#'+id);
  const visible = () => page.isVisible('#listNear');
  const size = () => page.locator('.stop').count();
  const position = () => page.locator('#listNear').evaluate(el => el.getBoundingClientRect().top);
  // Inspect the rendered geography. Hiding the bar can resize the SVG, so
  // comparing zoom variables alone misses a visible change in scale.
  const view = () => page.evaluate(() => {
    const map = $('geo').getBoundingClientRect(), screen = $('surface').getScreenCTM();
    const point = new DOMPoint(map.x+map.width/2,map.y+map.height/2).matrixTransform(screen.inverse());
    return {x:point.x,y:point.y,scale:screen.a,selected:selected?.id,home:home?.id};
  });
  const sameView = (before,after) => {
    assert(Math.hypot(before.x-after.x,before.y-after.y)<.001,'Map center differs');
    assert(Math.abs(after.scale/before.scale-1)<1e-5,'Visible scale differs');
  };
  const staysPut = async action => {
    const before = await view();
    await action();
    const after = await view();
    sameView(before,after);
    assert(before.selected===after.selected && before.home===after.home,'Camp changed');
  };
  const pan = async () => {
    await page.click('#plus');
    const map = page.locator('#geo');
    await map.scrollIntoViewIfNeeded();
    const b = await map.boundingBox();
    const x=b.x+b.width/2,y=b.y+b.height/2;
    const before = await view();
    await page.mouse.move(x,y);
    await page.mouse.down();
    await page.mouse.move(x+56,y-30,{steps:5});
    await page.mouse.up();
    await page.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done))));
    assert(Math.abs((await view()).x-before.x)>.01,'Map did not pan');
  };
  const synced = async () => {
    assert(await value('nearCenter') === await value('listCenter'));
    assert.equal(await value('nearKm'), await value('listKm'));
    assert.equal(await size(), parseInt(await page.innerText('#count'), 10));
    assert(await page.locator('html,#panel,#listNear,.list-bar,#list,#map').evaluateAll(
      nodes => nodes.every(node => node.scrollWidth <= node.clientWidth+2)));
  };
  assert(!await visible());
  const all = await size();
  const initial = await view();
  await pan();
  await staysPut(()=>page.click('#nearby')); // No center yet.
  await staysPut(()=>page.click('#nearby'));
  const choices = await page.locator('#home option').evaluateAll(nodes=>nodes.map(o=>o.value).filter(Boolean));
  assert(choices.length >= 2, 'Needs at least two eligible camps');
  const [home, other] = choices;
  await page.selectOption('#home',home);
  await page.locator('.stop[data-id="'+other+'"]').click();
  await page.click('#findNearby');
  assert.equal(await value('nearCenter'),other);
  await page.selectOption('#nearKm','25');
  assert(await size()<all);
  await pan();
  await staysPut(()=>page.click('#clearNear'));
  assert.equal(await size(),all);
  assert.equal(await page.locator('#searchArea > *').count(),0);
  assert(await page.evaluate(()=>$('nearBar').hidden&&document.activeElement===$('nearby')));
  await page.click('#fit');
  sameView(initial,await view());
  await page.click('#nearby');
  await page.fill('#q',await page.locator('.stop[aria-expanded="true"] strong').first().innerText());
  await page.click('#plus');
  await staysPut(()=>page.click('#clearQuery'));
  assert.equal(await value('nearCenter'),other);
  assert.equal(await value('q'),'');
  await staysPut(()=>page.selectOption('#nearCenter',''));
  assert.equal(await size(),all);
  assert.equal(await page.locator('#searchArea > *').count(),0);
  await page.selectOption('#nearCenter',home);
  await page.click('#plus');
  await staysPut(()=>page.click('#nearby'));
  assert.equal(await size(),all);
  await page.click('#nearby');
  assert.equal(await visible(), mobile);
  await synced();
  if (mobile) {
    await page.locator('#panel').evaluate(el=>el.scrollIntoView({block:'start'}));
    const top = await position();
    await page.selectOption('#listKm','25');
    const narrow = await size();
    await page.selectOption('#listKm','300');
    assert(await size() >= narrow);
    assert(Math.abs(await position()-top)<3, 'Radius control moved out of place');
    await page.selectOption('#listCenter',other);
    await synced();
    assert.equal(await value('order'),'distance');
    assert(await value('home') === home);
    await page.selectOption('#nearKm','50');
    await page.selectOption('#nearCenter',home);
    await synced();
    await pan();
    await staysPut(()=>page.click('#listClear'));
    assert.equal(await size(),all);
    assert(!await visible());
    assert.equal(await value('nearCenter'),'');
    assert(await page.locator('#order').evaluate(el=>el===document.activeElement));
    await page.click('#nearby');
  }
  await page.setViewportSize({width:mobile?1024:390,height:800});
  assert.equal(await visible(),!mobile);
  await page.click('#reset');
  assert(!await visible());
  assert(await page.evaluate(()=>zoom===1 && cx===270 && cy===345 && !$('searchArea').childElementCount));
  assert(await value('home') === home);
  assert.deepEqual(failures,[]);
  await page.close();
}

(async () => {
  const browser = await chromium.launch({headless:true});
  try {
    for (const width of [320,390,740,741,768,1024,1366,1440]) await check(browser,width);
    console.log('Offline nearby search, clearing after a pan, Fit and Reset passed at eight widths');
  } finally {
    await browser.close();
  }
})().catch(error => {console.error(error);process.exitCode=1;});
