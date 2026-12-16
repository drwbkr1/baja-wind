// Offline list audit for a full local atlas. No existing user storage is used.
'use strict';
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const {resolve}=require('node:path');
const {pathToFileURL}=require('node:url');

async function check(browser,width){
  const page=await browser.newPage({offline:true,viewport:{width,height:820}});
  const errors=[];
  page.on('pageerror',()=>errors.push('Page error'));
  page.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('Network request')});
  await page.goto(pathToFileURL(resolve(__dirname,'../data/sites/index.html')).href);
  await page.evaluate(()=>{
    Date.now=()=>Date.parse(forecast.init)+17*3600000;
    checkClock();
    if(outlook.warning)throw Error('Needs a complete atlas received within 17 hours of issue');
  });
  await page.selectOption('#order','score');
  const totals=await page.evaluate(()=>{
    const totals={lists:0,previousTiesLedByExcluded:0,higherExcluded:0};
    const lengths=Array.from($('pickLength').options,o=>o.value);
    const require=(ok,message)=>{if(!ok)throw Error(message)};
    const rows=()=>Array.from($('list').querySelectorAll('.stop'),el=>{
      const s=sites.find(c=>c.id===el.dataset.id);
      const score=el.querySelector('.grade').textContent;
      const rank=picks.indexOf(s);
      const limit=el.querySelector('.limited')?.textContent;
      const held=s.review==='hold';
      require(held?limit==='On hold':Planner.eligible(s)?!limit:
        limit===(s.kind==='host'?'Ask host':'Short stop'),'Incorrect restriction');
      require(el.scrollWidth<=el.clientWidth+1,'Location row overflow');
      return {id:s.id,score:score==='—'?-1:Number(score),eligible:Planner.eligible(s),
        priority:rank>=0?rank:Planner.eligible(s)?3:held?5:4};
    });
    for(const rank of ['daytime','general']){
      document.querySelector('[data-rank="'+rank+'"]').click();
      for(const length of lengths){
        $('pickLength').value=length;
        $('pickLength').dispatchEvent(new Event('change'));
        const list=rows();
        require(list.length===visible.length,'Lost a location');
        require(list.every((r,i)=>!i||r.score<list[i-1].score||
          r.score===list[i-1].score&&r.priority>=list[i-1].priority),'List out of order');
        const raw=s=>stayFor(s.id)?.comfort[rank]??-1;
        const old=[...visible].sort((a,b)=>raw(b)-raw(a)||b.lat-a.lat)[0];
        const winner=picks[0];
        require(winner&&list[0].score===Math.round(raw(old)),'Top score changed');
        if(Math.round(raw(old))===Math.round(raw(winner))){
          if(!Planner.eligible(old))totals.previousTiesLedByExcluded++;
          require(list[0].id===winner.id,'Numbered pick lost a tie');
        }else{
          require(!list[0].eligible,'Eligible winner missing');
          totals.higherExcluded++;
        }
        totals.lists++;
      }
    }
    // Force a tie even when the latest weather doesn't produce one.
    $('pickLength').value='1';
    $('pickLength').dispatchEvent(new Event('change'));
    for(const s of visible){
      const d=outlook.bySite[s.id]?.days[1];
      if(d)d.comfort.general=Planner.eligible(s)?99.51:100;
    }
    compare();
    require(rows()[0].priority===0,'Hidden decimals determine a displayed tie');
    const held=visible.find(s=>s.review==='hold'&&outlook.bySite[s.id]);
    if(held){
      for(const s of visible){
        const d=outlook.bySite[s.id]?.days[1];
        if(d)d.comfort.general=s===held?100:99.49;
      }
      compare();
      require(rows()[0].id===held.id,'Higher displayed score should remain first');
      $('skip').click();
      require(!rows().some(r=>r.priority===5),'Hold filter failed');
    }
    return totals;
  });
  assert.equal(totals.lists,56);
  assert.equal(await page.evaluate(()=>localStorage.getItem('baja.wind.plans.v1')),null);
  assert.deepEqual(errors,[]);
  await page.close();
  return totals;
}

(async()=>{
  const browser=await chromium.launch({headless:true});
  try{
    let first;
    for(const width of [320,390,768,1366]){
      const counts=await check(browser,width);
      first??=counts;
      assert.deepEqual(counts,first);
    }
    console.log('Score order passed at four widths',first);
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
