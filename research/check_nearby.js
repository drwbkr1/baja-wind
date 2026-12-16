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
  const synced = async () => {
    assert(await value('nearCenter') === await value('listCenter'));
    assert.equal(await value('nearKm'), await value('listKm'));
    assert.equal(await size(), parseInt(await page.innerText('#count'), 10));
    assert(await page.locator('html,#panel,#listNear,.list-bar,#list,#map').evaluateAll(
      nodes => nodes.every(node => node.scrollWidth <= node.clientWidth+2)));
  };
  assert(!await visible());
  const choices = await page.locator('#home option').evaluateAll(nodes=>nodes.map(o=>o.value).filter(Boolean));
  assert(choices.length >= 2, 'Needs at least two eligible camps');
  const [home, other] = choices;
  await page.selectOption('#home',home);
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
    await page.click('#listClear');
    assert(!await visible());
    assert.equal(await value('nearCenter'),'');
    assert(await page.locator('#order').evaluate(el=>el===document.activeElement));
    await page.click('#nearby');
  }
  await page.setViewportSize({width:mobile?1024:390,height:800});
  assert.equal(await visible(),!mobile);
  await page.click('#reset');
  assert(!await visible());
  assert(await value('home') === home);
  assert.deepEqual(failures,[]);
  await page.close();
}

(async () => {
  const browser = await chromium.launch({headless:true});
  try {
    for (const width of [320,390,740,741,768,1024,1366,1440]) await check(browser,width);
    console.log('Offline nearby search passed at eight widths');
  } finally {
    await browser.close();
  }
})().catch(error => {console.error(error);process.exitCode=1;});
