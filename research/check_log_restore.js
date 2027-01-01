// Round trips between independent, offline browser profiles. All readings are simulated.
'use strict';
const assert=require('node:assert/strict');
const {chromium}=require('playwright-core');
const {execFileSync}=require('node:child_process');
const {readFileSync}=require('node:fs');
const {pathToFileURL}=require('node:url');
const {resolve}=require('node:path');
const Log=require('./wind_log.js');
const path=resolve(__dirname,'../data/sites/index.html'),url=pathToFileURL(path).href;
const file=readFileSync(path,'utf8');
const issue=JSON.parse(file.match(/(\{"sites":.*\});\r?\n/)[1]).forecast;
const time=(Math.floor(Date.parse(issue.fetched)/3600000)+1)*3600000+45*60000;
assert(time<Date.parse(issue.init)+86400000);
const json=(rows,name='checkins')=>({name:name+'.json',mimeType:'application/json',
  buffer:Buffer.from(JSON.stringify({version:1,rows}))});
const compare=(a,b)=>assert.deepEqual(a.map(r=>r.id).sort(),b.map(r=>r.id).sort());
async function download(p,selector='#logExport'){
  const [d]=await Promise.all([p.waitForEvent('download'),p.click(selector)]);
  const parts=[];
  for await(const chunk of await d.createReadStream())parts.push(chunk);
  await d.delete();
  const data=JSON.parse(Buffer.concat(parts));
  assert(data.version===1&&data.rows.every(Log.valid));
  return data.rows;
}
function verify(a,b){
  compare(a,b);
  const code=[
    'import checkins,json,sys',
    'a,b=json.load(sys.stdin.buffer)',
    'for rows in (a,b):',
    '    for row in rows: checkins.validate(row)',
    'assert {r["id"]:r for r in a}=={r["id"]:r for r in b}',
    'assert len(checkins.unique_reports([dict(version=1,rows=x) for x in (a,b)]))==len(a)'
  ].join('\n');
  execFileSync('python',['-S','-c',code],{cwd:__dirname,input:JSON.stringify([a,b])});
}
async function check(browser,width){
  const touch=width<700,errors=[];
  const tap=(p,id)=>touch?p.tap(id):p.click(id);
  const fresh=async zone=>{
    const ctx=await browser.newContext({offline:true,hasTouch:touch,permissions:[],
      viewport:{width,height:width===320?640:850},timezoneId:zone});
    ctx.setDefaultTimeout(7500);
    ctx.on('request',r=>{if(r.url()!==url)errors.push('External request')});
    ctx.on('page',p=>p.on('pageerror',()=>errors.push('Script error')));
    await ctx.addInitScript(t=>{Date.now=()=>t},time);
    const p=await ctx.newPage();
    await p.goto(url);await p.evaluate(()=>Pins.ready());
    return p;
  };
  const open=async p=>{await tap(p,'#guide > summary');await tap(p,'#openLog')};
  const a=await fresh('America/Tijuana');
  const origin=await a.evaluate(()=>sites.find(Planner.eligible).id);
  await a.selectOption('#home',origin);
  await open(a);
  await tap(a,'#logForm [value=comfortable]');
  await tap(a,'#saveLog');
  await tap(a,'#newLog');
  await tap(a,'#logForm [value=tolerable]');
  await a.selectOption('#logShelter','sheltered');
  await a.selectOption('#logReason','planned');
  await tap(a,'#addMeter');
  await a.fill('#meterSpeed','7.1');
  await a.selectOption('#meterUnit','kn');
  await a.selectOption('#meterPeriod','600');
  await a.selectOption('#meterExposure','open');
  await a.fill('#meterName','Meter <b> "D"');
  await tap(a,'#saveLog');
  await tap(a,'#logHistory summary');
  const source=await download(a);
  assert.equal(source.length,2);
  assert(source.every(r=>r.wind&&r.camp.id===origin));
  await tap(a,'#closeLog');await tap(a,'#myPins');await tap(a,'#pinType');
  for(const [k,v] of Object.entries({name:'Example <svg> "camp"',lat:'26.2',lon:'-112'}))
    await a.fill('#pinBody [name='+k+']',v);
  await tap(a,'#pinSave');await tap(a,'#pinLog');
  await tap(a,'#logForm [value=too_windy]');
  await a.evaluate(()=>{
    const old=Storage.prototype.setItem;
    Storage.prototype.setItem=function(k,v){
      if(k.startsWith(WindLog.prefix))throw Error('Full');
      old.call(this,k,v);
    };
  });
  await tap(a,'#saveLog');await a.waitForSelector('#exportPending');
  const temporary=await download(a,'#exportPending');
  assert(temporary.length===1&&temporary[0].camp.precision==='pin'&&!temporary[0].wind);
  await a.context().close();

  const b=await fresh('Asia/Tokyo');
  const read=()=>b.evaluate(()=>WindLog.book(()=>localStorage).read().rows);
  const fit=async()=>assert(await b.evaluate(()=>['logDialog','restorePanel','restorePreview','restoreList'].every(
    k=>$(k).scrollWidth<=$(k).clientWidth+1)));
  const choose=async files=>{
    const [picker]=await Promise.all([b.waitForEvent('filechooser'),tap(b,'#chooseLogs')]);
    await picker.setFiles(files);
    await b.waitForFunction(()=>$('restoreStatus').textContent!=='Checking files on this device…'&&
      (!$('restorePreview').hidden||$('restoreStatus').textContent.length>0));
  };
  const submit=async word=>{
    await tap(b,'#applyLogs');
    await b.waitForFunction(w=>$('restoreStatus').textContent.includes(w),word);
    await fit();
  };
  const view=()=>b.evaluate(()=>JSON.stringify([home?.id,prefs,visible.map(s=>s.id),picks.map(s=>s.id),
    cx,cy,zoom,forecast.init,localStorage.getItem('baja.wind.plans.v1'),Pins.list()]));
  const other=await b.evaluate(id=>sites.find(s=>s.id!==id&&Planner.eligible(s)).id,origin);
  await b.selectOption('#home',other);await b.selectOption('#pickLength','5');
  await tap(b,'#tripButton');await tap(b,'#savePlan');await tap(b,'#closeTrip');
  assert(await b.evaluate(()=>!!localStorage.getItem('baja.wind.plans.v1')));
  await b.selectOption('#stay','camp');
  const baseline=await view();
  await open(b);
  await tap(b,'#logForm [value=tolerable]');
  await tap(b,'#showRestore');
  const files=[json(source),json(temporary,'unsaved'),json([source[0]],'overlap')];
  await choose(files);
  assert.equal(await b.innerText('#missingLogs'),'3');
  assert.equal((await read()).length,0);
  await tap(b,'#reviewLogs summary');
  await b.waitForFunction(()=>$('restoreList').children.length===3);
  assert.equal(await b.locator('#restoreList svg').count(),0);
  await fit();
  await b.keyboard.press('Escape');
  await b.waitForSelector('#logForm');
  assert(await b.isChecked('#logForm [value=tolerable]'));
  assert.equal((await read()).length,0);
  await tap(b,'#showRestore');
  for(const bad of [{version:1,points:[]},{version:1,rows:[{...source[0],localHour:55}]},
    {version:1,rows:[{...source[1],meter:{...source[1].meter,unit:'km'}}]}]){
    await choose([...files,{name:'incorrect.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(bad))}]);
    assert.match(await b.innerText('#restoreStatus'),/No changes made/);
    assert(!await b.isVisible('#applyLogs'));
  }
  assert.equal((await read()).length,0);
  await choose(files);
  await b.evaluate(()=>{
    let capacity=1;
    const original=Storage.prototype.setItem;
    window.writesBack=()=>{Storage.prototype.setItem=original};
    Storage.prototype.setItem=function(k,v){
      if(k.startsWith(WindLog.prefix)&&capacity--<1)throw Error('Full');
      original.call(this,k,v);
    };
  });
  await submit('Storage could not confirm');
  assert.equal((await read()).length,1);
  assert.equal(await b.innerText('#missingLogs'),'2');
  await b.evaluate(()=>writesBack());
  await submit('2 restored');
  assert(!await b.isVisible('#applyLogs'));
  const all=[...source,...temporary];
  verify(all,await read());
  assert(await view()===baseline);
  await tap(b,'#viewRestored');
  assert(await b.isVisible('#logExport'));
  assert.equal(await b.locator('#logEntries svg').count(),0);
  verify(all,await download(b));
  assert.equal(await b.evaluate(()=>Pins.list().length),0);
  await b.reload();await b.evaluate(()=>Pins.ready());await open(b);await tap(b,'#showRestore');
  await choose(files);
  assert.equal(await b.innerText('#savedLogs'),'3');
  assert(!await b.isVisible('#applyLogs'));
  const next={...source[0],id:'0'.repeat(32)};
  const clash={...source[0],feel:'too_windy'};
  await choose([json([clash,next])]);
  assert.equal(await b.innerText('#conflictLogs'),'1');
  const peer=await b.context().newPage();
  await peer.goto(url);
  await peer.evaluate(r=>localStorage.setItem(WindLog.prefix+r.id,JSON.stringify(r)),next);
  await submit('log changed');
  assert.equal(await b.innerText('#savedLogs'),'1');
  assert(!await b.isVisible('#applyLogs'));
  verify([...all,next],await read());
  assert.deepEqual(errors,[]);
  await b.context().close();
  console.log(width,'offline transfer, pending file, cancellation, schema, interruption, retry, plan and two tabs passed');
}
(async()=>{
  const browser=await chromium.launch({headless:true});
  try{for(const width of [320,390,768,1366])await check(browser,width)}
  finally{await browser.close()}
})().catch(e=>{console.error(e.name,e.stack.split('\n').filter(l=>l.includes('check_log_restore.js:')));process.exitCode=1});
