// Test the installed file, including the saved outlook after a failed update.
'use strict';
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const {resolve}=require('node:path');
const {pathToFileURL}=require('node:url');
const url=pathToFileURL(resolve(__dirname,'../data/sites/index.html')).href;
async function check(browser,width){
 const touch=width<400,errors=[];
 const p=await browser.newPage({viewport:{width,height:780},offline:true,hasTouch:touch});
 p.setDefaultTimeout(9000);
 p.on('pageerror',e=>errors.push(e.message));
 p.on('request',r=>{if(r.url()!==url)errors.push('Network request')});
 await p.goto(url);
 const tap=s=>touch?p.tap(s):p.click(s);
 const audit=await p.evaluate(()=>{
   const before=JSON.stringify([sites,stations,localStorage,picks,outlook.bySite]);
   const at=Date.parse(asof+'Z'),hour=3600000;
   const old=Date.now;
   seeMore('wind',0,sites[0]);
   let sample,extras=0,checks=0;
   for(const camp of sites){
     const key=camp.nearest_recent;
     if(!stations[key])continue;
     const ordered=Object.keys(stations).sort().map(k=>({
       k,km:Planner.distance(camp,stations[k]),pass:stations[k].siting?.join()==='pass',
       time:Date.parse(stations[k].report_utc)
     })).sort((a,b)=>a.km-b.km);
     if(ordered[0].k!==key)throw Error('Changed assignment');
     detailSite=camp;
     $('wind').replaceChildren();
     stationInfo($('wind'),false,false);
     const el=$('wind').querySelector('.station-info'),summary=el.querySelector('summary');
     if(el.open||!summary.innerText.includes(camp.station_km+' km')||!summary.querySelector('.station-age'))
       throw Error('Missing closed summary');
     if(!!summary.querySelector('.station-limit')!==(!ordered[0].pass||ordered[0].km>50))
       throw Error('Missing distance or siting warning');
     el.open=true;
     for(const offset of [0,6,18,24]){
       const now=at+offset*hour;
       stationAge(now);
       const expected=[6,24].map(h=>{
         const good=r=>r.pass&&r.km<=50&&now-r.time<24*hour&&now-r.time<=h*hour;
         return good(ordered[0])?null:ordered.find(good);
       }).find(Boolean);
       const button=el.querySelector('.other-station button');
       if(button?.dataset.key!==expected?.k)throw Error('Extra station disagrees with distance and clock');
       if(button){
         extras++;
         if(!el.querySelector('.other-station').innerText.includes(stations[expected.k].name))
           throw Error('Wrong station name');
         if(!sample)sample={camp:camp.id,key:expected.k,now};
       }
       if(offset===24&&!summary.innerText.includes('Archived'))throw Error('Stale station');
       checks++;
     }
     if(el.open!==true)throw Error('Collapsed while open');
   }
   Date.now=old;
   $('siteDialog').close();
   if(before!==JSON.stringify([sites,stations,localStorage,picks,outlook.bySite]))throw Error('Decision changed');
   if(forecast.failed&&(!outlook.warning||picks.length))throw Error('Bypassed failed refresh');
   return {sample,extras,checks,count:sites.length,failed:forecast.failed};
 });
 assert.equal(audit.checks,4*audit.count);
 assert(audit.sample);
 await tap('#starsOnly');
 const state=()=>p.evaluate(()=>JSON.stringify([sites,stations,localStorage.getItem('baja.wind.plans.v1'),home?.id]));
 const before=await state();
 await p.evaluate(({camp,now})=>{
   Date.now=()=>now;
   seeMore('wind',0,sites.find(s=>s.id===camp));
 },audit.sample);
 const card=p.locator('.station-info');
 assert(await card.locator('summary .station-age').isVisible());
 await tap('.station-info summary');
 await tap('[aria-controls=stationTimes]');
 await p.evaluate(()=>displayWind());
 assert(await p.isVisible('#stationTimes'));
 assert(await card.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
 const link='.other-station button';
 assert.match(await p.innerText(link),/Turn off Starred only/);
 await tap(link);
 assert.equal(await p.getAttribute('#starsOnly','aria-pressed'),'false');
 assert.equal(await p.locator('#geo .nearest-mark').count(),1);
 assert(await p.evaluate(({key,camp})=>{
   if(stationFocus?.other!==key||stationFocus.site?.id!==camp)return false;
   const [x,y]=xy(stations[key]),circle=$('geo').querySelector('.nearest-mark circle:last-child');
   return Number(circle.getAttribute('cx'))===x&&Number(circle.getAttribute('cy'))===y;
 },audit.sample));
 assert.equal(await state(),before);
 await p.evaluate(({camp,now})=>{
   const site=sites.find(s=>s.id===camp);
   choose(site);
   if(stationFocus)throw Error('Other station persisted');
   seeMore('wind',0,site);
   const refresh=()=>{displayWind();return $('wind').querySelector('.other-station button')};
   detailSite={...site,lat:site.lat+1};
   if(refresh())throw Error('Moved pin');
   detailSite={...site,station_check_utc:''};
   if(refresh())throw Error('Changed check');
   detailSite=site;
   if(!refresh())throw Error('Missing reference');
   Date.now=()=>Date.parse(asof+'Z')-1;
   stationAge();
   if($('wind').querySelector('.other-station button'))throw Error('Clock rollback');
   Date.now=()=>now;
   stationAge();
   const action=$('wind').querySelector('.other-station button');
   Date.now=()=>now+86400000;
   action.click();
   if(!$('siteDialog').open||action.isConnected||stationFocus)throw Error('Expired link');
 },audit.sample);
 assert.deepEqual(errors,[]);
 console.log(width,audit.failed?'saved outlook':'current file',audit.checks,'clock checks,',audit.extras,
             'alternatives, stars, map, pin changes and expiry passed');
 await p.close();
}
(async()=>{
 const browser=await chromium.launch({headless:true});
 try{for(const width of [320,390,768,1366])await check(browser,width)}
 finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
