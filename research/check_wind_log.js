// Offline replay with synthetic responses to the comfort prompt in disposable browser contexts.
'use strict';
const assert=require('node:assert/strict');
const {chromium}=require('playwright-core');
const {pathToFileURL}=require('node:url');
const {resolve}=require('node:path');
const {execFileSync}=require('node:child_process');
const file=pathToFileURL(resolve(__dirname,'../data/sites/index.html')).href;
const Log=require('./wind_log.js');

async function download(p,button='#logExport'){
  const [download]=await Promise.all([p.waitForEvent('download'),p.click(button)]);
  const data=[];
  for await(const part of await download.createReadStream())data.push(part);
  const result=JSON.parse(Buffer.concat(data));
  await download.delete();
  assert.equal(result.version,1);
  assert(result.rows.every(Log.valid));
  const counts=execFileSync('python',['-c',[
    'import json,sys,checkins',
    'data=json.load(sys.stdin.buffer)',
    'n,_,matches=checkins.summarize([data,data])',
    'print(n,sum(matches.values()))'
  ].join('\n')],{cwd:__dirname,input:JSON.stringify(result),encoding:'utf8'});
  assert.equal(Number(counts.split(' ')[0]),result.rows.length);
  return result.rows;
}

async function check(browser,width){
  const context=await browser.newContext({offline:true,hasTouch:width<400,viewport:{width,height:width===320?640:850}});
  context.setDefaultTimeout(4000);
  const errors=[];
  context.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('Network request')});
  context.on('page',p=>p.on('pageerror',()=>errors.push('Page error')));
  const p=await context.newPage();
  await p.goto(file);
  const open=async page=>{
    await page.click('#guide > summary');
    await page.click('#openLog');
  };
  const fit=()=>p.evaluate(()=>['logDialog','logForm','logEntries'].every(k=>$(k).scrollWidth<=$(k).clientWidth+1));
  const before=()=>p.evaluate(()=>JSON.stringify([
    home?.id,picks.map(s=>s.id),visible.map(s=>s.id),zoom,cx,cy,forecast.init,
    localStorage.getItem('baja.wind.plans.v1'),localStorage.getItem(profileKey)
  ]));
  const [a,b]=await p.evaluate(()=>['BC','BCS'].map(state=>sites.find(s=>Planner.eligible(s)&&s.state===state).id));
  // The starting camp is independent of the camp selected for the log.
  await open(p);
  assert.equal(await p.inputValue('#logCamp'),'');
  await p.click('#saveLog');
  assert(await p.isVisible('#logForm'));
  assert(await fit());
  await p.click('#closeLog');
  await p.selectOption('#home',a);
  await p.click('#tripButton');
  await p.click('#savePlan');
  await p.waitForFunction(()=>!!localStorage.getItem('baja.wind.plans.v1'));
  if(await p.isVisible('#tripDialog'))await p.keyboard.press('Escape');
  await p.click('#campWind summary');
  await p.click('#campLog');
  const first=await before();
  assert.equal(await p.inputValue('#logCamp'),a);
  await p.selectOption('#logCamp',b);
  await p.click('#saveLog');
  assert(await p.isVisible('#logForm'));
  await p.click('#logForm [value=tolerable]');
  await p.selectOption('#logShelter','partial');
  await p.selectOption('#logReason','windy');
  await p.click('#saveLog');
  assert.match(await p.innerText('#logResult'),/I noticed how windy it was/);
  assert.match(await p.innerText('#logResult'),/Saved in this browser/);
  assert.equal(await before()===first,true);
  await p.click('#logHistory summary');
  assert(await fit());
  const [row]=await download(p);
  assert.equal(row.reason,'windy');
  assert(row.camp.id===b&&row.camp.state==='BCS'&&row.feel==='tolerable'&&row.shelter==='partial');
  assert(!('lat' in row.camp||'lon' in row.camp));
  assert(await p.evaluate(r=>{
    const start=Math.floor(Date.parse(r.recorded)/3600000)*3600000;
    const f=Date.parse(forecast.fetched)<start?forecast:layers.previousIssue;
    if(!f||Date.parse(f.init)+86400000<=start)return !r.wind;
    const g=f.data[r.camp.id],i=(start-Date.parse(f.init))/3600000;
    return r.wind?.init===f.init&&r.wind.speedKmh===g.speed[i]&&r.wind.gustKmh===g.gust[i];
  },row));
  await p.reload();
  await open(p);
  assert.equal(await p.locator('#logEntries .log-row').count(),1);
  assert.equal(await p.inputValue('#logReason'),'');
  assert.match(await p.textContent('#logEntries'),/I noticed how windy it was/);
  const q=await context.newPage();
  await q.goto(file);
  await open(q);
  await q.evaluate(()=>{forecast={...forecast,failed:true};refreshScores()});
  await q.click('#logForm [value=too_windy]');
  await q.click('#saveLog');
  assert.match(await q.innerText('#logResult'),/Feeling only/);
  await p.waitForFunction(()=>$('logEntries').children.length===2);
  await p.click('#logHistory summary');
  const rows=await download(p);
  assert.equal(rows.length,2);
  assert(rows[0].wind===null&&rows[0].match==='failed'&&rows[1].id===row.id);
  assert(!Object.hasOwn(rows[0],'reason'));
  await p.click('#logEntries button');
  assert.equal(await p.locator('#logEntries button').count(),2);
  await p.click('#logEntries [data-confirm]');
  assert.equal(await p.locator('#logEntries button').count(),1);
  await q.waitForFunction(()=>$('logEntries').children.length===1);
  await q.close();
  await p.click('#closeLog');
  await p.click('#reset');
  await open(p);
  assert.equal(await p.locator('#logEntries button').count(),1);
  await p.click('#closeLog');
  await p.evaluate(()=>{
    localStorage.setItem(WindLog.prefix+'broken','{');
    const put=Storage.prototype.setItem;
    window.originalWrite=put;
    Storage.prototype.setItem=function(k,v){
      if(k.startsWith(WindLog.prefix))throw new DOMException('Full','QuotaExceededError');
      put.call(this,k,v);
    };
  });
  await open(p);
  await p.selectOption('#logCamp',a);
  await p.click('#logForm [value=comfortable]');
  await p.click('#saveLog');
  assert.match(await p.innerText('#logStorage'),/this tab only.*unreadable/);
  await p.click('#logHistory summary');
  assert(await fit());
  const list=await download(p);
  assert.equal(list.length,2);
  const [pending]=await download(p,'#exportPending');
  assert(pending.wind&&list.some(item=>item.id===pending.id));
  // A confirmation can fail while other entries are already persistent.
  // Preserve the original report as forecast availability and the clock change.
  await p.click('#newLog');
  await p.selectOption('#logCamp',a);
  await p.evaluate(()=>{
    const later=Date.now()+90*60000;
    Date.now=()=>later;
    forecast={...forecast,failed:true};
  });
  await p.click('#logForm [value=too_windy]');
  await p.click('#saveLog');
  const [original,later]=await download(p,'#exportPending');
  assert.deepEqual(original,pending);
  assert.equal(later.wind,null);
  assert.equal(later.match,'failed');
  await p.evaluate(()=>{
    let capacity=1;
    const real=window.originalWrite;
    Storage.prototype.setItem=function(k,v){
      if(k.startsWith(WindLog.prefix)&&capacity--<1)throw Error('Full');
      real.call(this,k,v);
    };
  });
  await p.click('#retryLogs');
  assert.match(await p.innerText('#logStorage'),/1 in this tab only/);
  assert.match(await p.innerText('#logResult'),/Kept in this tab only/);
  assert.deepEqual(await download(p,'#exportPending'),[later]);
  assert(await p.evaluate(r=>localStorage.getItem(WindLog.prefix+r.id)===JSON.stringify(r),pending));
  // Losing the unsaved copy on reload must leave both durable records intact.
  await p.reload();
  await open(p);
  assert.equal(await p.locator('#logEntries button').count(),2);
  assert.match(await p.innerText('#logStorage'),/unreadable/);
  assert(!await p.isVisible('#logRecovery'));
  await p.click('#logHistory summary');
  assert.deepEqual(await download(p),list);
  assert.deepEqual(errors,[]);
  await context.close();
  console.log(width,'offline check-ins, plan, reload, two tabs, export, deletion and storage failures passed');
}

(async()=>{
  const browser=await chromium.launch({headless:true});
  try{for(const w of [320,390,768,1366])await check(browser,w)}
  finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
