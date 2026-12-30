// Optional offline check against the private atlas. All browser storage is disposable.
'use strict';
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const {resolve}=require('node:path');
const {pathToFileURL}=require('node:url');

async function check(browser,width,all){
  const page=await browser.newPage({offline:true,viewport:{width,height:820}});
  page.setDefaultTimeout(5000);
  const errors=[];
  page.on('pageerror',()=>errors.push('Page error'));
  page.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('Network request')});
  await page.goto(pathToFileURL(resolve(__dirname,'../data/sites/index.html')).href);
  // Review at the instant this file's complete forecast arrived.
  const resetClock=()=>page.evaluate(()=>{
    Date.now=()=>Date.parse(forecast.fetched);
    checkClock();
    if(outlook.warning)throw Error('Needs a complete forecast');
  });
  await resetClock();
  await page.selectOption('#price','beach');
  await page.click('#tripButton');
  const results=await page.evaluate(all=>{
    const require=(ok,why)=>{if(!ok)throw Error(why)};
    const set=(key,value)=>{
      const node=$(key);
      node.value=value;
      require(node.value===String(value),'Setting absent');
      node.dispatchEvent(new Event('change',{bubbles:true}));
    };
    const camps=sites.filter(Planner.eligible);
    const totals={empty:0,offers:0,across:0,widerOnly:0,localOnly:0,both:0,neither:0,unpaired:0,cautions:0};
    let sample=null,drive=null;
    for(const home of camps){
      const opts={origin:home.id,scope:'beach',radius:100};
      const durations=all?Array.from($('duration').options,o=>o.value).filter(Boolean):['5'];
      if(all)require(durations.length===21,'Missing stay choices');
      for(const duration of durations){
        const {start,length}=stayWindow(duration);
        const options={...opts,days:start+length-1,wait:start>2?start-1:start===2};
        const watch=Planner.evaluate(sites,outlook,options);
        if(watch.kind!=='watch')continue;
        totals.empty++;
        set('origin',home.id);
        set('duration',duration);
        const offers=Planner.widen(sites,outlook,watch);
        const buttons=document.querySelectorAll('.more-camps button');
        require(buttons.length===offers.length,'Missing or extra offers');
        require($('coastLabel').textContent.includes(home.coast),'Stale coast label');
        const passed={};
        for(const [i,offer] of offers.entries()){
          const a=offer.lead;
          const across=new Set([a.coast,home.coast]);
          const crossing=across.has('Gulf')&&across.has('Pacific');
          const btn=buttons[i],text=btn.textContent;
          require(text.includes(a.name)&&text.includes(fees[a.fee][0]),'Wrong leading camp or fee');
          const alert=sites.find(s=>s.id===a.id).access_alert||'';
          require((btn.querySelector('.area-warning')?.textContent||'')===alert,'Incorrect access alert');
          const report=a.misses.length?'':layers.roadNotes?.[home.id+'|'+a.id]?.title||'';
          require((btn.querySelector('.road-label')?.textContent||'')===report,'Incorrect road report');
          require(text.includes(a.coast)&&text.includes('direct'),'Missing geography');
          require(!!btn.querySelector('.crossing')===crossing,'Wrong coast warning');
          require(text.includes('Wind gain')===!a.misses.length,'Unexpected advice');
          const pair=layers.detours?.[home.id+'|'+a.id];
          const gap=crossing&&Number.isFinite(pair?.[0])&&pair[1]===null&&
            pair[0]<=Planner.roadLimit(a)&&!a.misses.length;
          const caution=gap&&Planner.driveEstimate(a,length)?.outcome==='enough';
          require(text.includes('Check the crossing')===!!caution,'Incorrect road caution');
          if(caution)totals.cautions++;
          require(!!$(btn.getAttribute('aria-describedby')),'No accessible description');
          require([btn,btn.parentNode,$('tripDialog')].every(n=>n.scrollWidth<=n.clientWidth+2),'Overflow');
          if(offer.radius&&crossing)totals.across++;
          totals.offers++;
          const key=offer.radius?'wider':'local';
          passed[key]=!a.misses.length;
          const entry={id:home.id,duration,index:i,radius:offer.radius,scope:offer.scope};
          sample??=entry;
          if(!a.misses.length)drive??=entry;
        }
        if(offers.length!==2)totals.unpaired++;
        else totals[passed.wider?(passed.local?'both':'widerOnly'):(passed.local?'localOnly':'neither')]++;
      }
    }
    require(sample,'Need a watch with a comparison option');
    return {sample:drive||sample,hasDrive:!!drive,totals};
  },all);
  const {sample:s,hasDrive}=results;
  const set=async(id,value)=>{
    // A local fee offer can win instead of the wider-radius offer.
    if(id==='planScope'&&!await page.isVisible('#planScope'))await page.click('#tripOptions summary');
    await page.selectOption('#'+id,String(value));
  };
  const get=id=>page.inputValue('#'+id);
  const saved=()=>page.evaluate(()=>localStorage.getItem('baja.wind.plans.v1'));
  const offer='#widen'+s.index;
  await set('origin',s.id);
  await set('duration',s.duration);
  await page.click('#savePlan');
  const original=await saved();
  assert(original);
  await page.reload();
  await resetClock();
  await page.click('#tripButton');
  await page.click('#replan');
  await set('origin',s.id);
  await set('duration',s.duration);
  await page.focus(offer);
  await page.keyboard.press('Enter');
  assert.equal(await get('radius'),String(s.radius||100));
  assert.equal(await get('planScope'),s.scope||'beach');
  assert.equal(await get('duration'),s.duration);
  assert(await page.evaluate(()=>document.activeElement.matches('#tripChoice h3')));
  if(hasDrive)await page.check('#skipDrive');
  await set(s.radius?'radius':'planScope',s.radius?100:'beach');
  if(hasDrive){
    assert.match(await page.innerText(offer),/Ruled out/);
    assert.doesNotMatch(await page.innerText(offer),/Wind gain/);
    await page.click(offer);
    assert(await page.isChecked('#skipDrive'));
    await set(s.radius?'radius':'planScope',s.radius?100:'beach');
  }
  assert.equal(await saved(),original);
  await page.evaluate(()=>{
    Date.now=()=>Date.parse(forecast.init)+24*3600000;
    $('widen0').click();
  });
  assert.equal(await page.locator('.more-camps button,#savePlan').count(),0);
  assert.equal(await get('radius'),'100');
  assert.equal(await get('planScope'),'beach');
  assert.equal(await saved(),original);
  assert.deepEqual(errors,[]);
  console.log(width,all?'all stays':'five days',results.totals,'draft veto checked',hasDrive);
  await page.close();
}

(async()=>{
  const browser=await chromium.launch({headless:true});
  try{
    for(const w of [320,390,768,1366])await check(browser,w,w===320||w===1366);
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
