// Real pointer, wheel and touch input in a disposable browser with no network.
'use strict';
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const {resolve}=require('node:path');
const {pathToFileURL}=require('node:url');
const file=pathToFileURL(resolve(__dirname,'../data/sites/index.html')).href;

async function check(browser,width){
  const p=await browser.newPage({offline:true,hasTouch:true,viewport:{width,height:820}});
  const errors=[];
  p.on('pageerror',()=>errors.push('Script error'));
  p.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('Network request')});
  p.setDefaultTimeout(6000);
  await p.goto(file);
  const client=await p.context().newCDPSession(p);
  const render=()=>p.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve()))));
  const state=()=>p.evaluate(()=>({cx,cy,zoom,selected:!!selected,scroll:scrollY,
    selection:getSelection().toString(),pageScale:visualViewport.scale}));
  const initial=await p.evaluate(()=>[visible.map(s=>s.id),picks.map(s=>s.id),home?.id,localStorage.length]);
  const at=async(sel,dx=.5,dy=.5)=>{
    const el=p.locator(sel).first();
    await el.scrollIntoViewIfNeeded();
    const b=await el.boundingBox();
    return [Math.floor(b.x+b.width*dx),Math.floor(b.y+b.height*dy)];
  };
  const mapPoint=xy=>p.evaluate(([x,y])=>{
    const a=new DOMPoint(x,y).matrixTransform($('surface').getScreenCTM().inverse());
    return [a.x,a.y];
  },xy);
  const anchored=async(xy,expected)=>{
    await render();
    const [x,y]=await mapPoint(xy);
    assert(Math.hypot(x-expected[0],y-expected[1])<.001,'Zoom drifted from the pointer');
  };
  const wheel=([x,y],deltaY,modifiers=2)=>client.send('Input.dispatchMouseEvent',
    {type:'mouseWheel',x,y,modifiers,deltaY,deltaX:0});
  const touch=(type,...xs)=>client.send('Input.dispatchTouchEvent',{type:'touch'+type,
    touchPoints:xs.map(([id,x,y])=>({id,x,y}))});

  await at('#geo');
  const [x,y]=await at('#towns text');
  await p.mouse.move(x,y);await p.mouse.down();
  await p.mouse.move(x+95,y+65,{steps:5});await p.mouse.up();
  let s=await state();
  assert.equal(s.selection,'');assert(!s.selected&&s.cx!==270&&s.cy!==345);
  await p.click('#fit');
  const focus=await at('#geo',.64,.38),world=await mapPoint(focus);
  const base=await state();
  await p.mouse.dblclick(...focus);await anchored(focus,world);
  assert.equal((await state()).zoom,2);
  await wheel(focus,-32);await p.waitForFunction(()=>zoom>2);await anchored(focus,world);
  await wheel(focus,32);await p.waitForFunction(()=>Math.abs(zoom-2)<1e-6);await anchored(focus,world);
  s=await state();
  assert.equal(s.pageScale,base.pageScale);assert.equal(s.scroll,base.scroll);
  assert.equal(s.selection,'');
  await p.keyboard.down('Shift');await p.mouse.dblclick(...focus);await p.keyboard.up('Shift');
  await render();assert(Math.abs((await state()).zoom-1)<1e-6);

  // Safari's gesture events report cumulative scale. Exercise that event contract in Chromium.
  const safari=(type,scale)=>p.evaluate(([type,scale,[clientX,clientY]])=>{
    const e=Object.assign(new Event('gesture'+type,{bubbles:true,cancelable:true}),{clientX,clientY,scale});
    return !$('geo').dispatchEvent(e);
  },[type,scale,focus]);
  assert(await safari('start',1));assert(await safari('change',1.4));assert(await safari('change',2.5));
  assert(await safari('end',2.5));await anchored(focus,world);assert.equal((await state()).zoom,2.5);
  await p.click('#fit');
  const [mx,my]=await at('#geo',.48,.44),pin=await mapPoint([mx,my]);
  await touch('Start',[1,mx-32,my],[2,mx+32,my]);
  await touch('Move',[1,mx-64,my],[2,mx+64,my]);await anchored([mx,my],pin);
  assert.equal((await state()).zoom,2);
  await touch('Move',[1,mx-48,my],[2,mx+48,my]);await touch('End');
  await anchored([mx,my],pin);assert.equal((await state()).zoom,1.5);
  await touch('Start',[1,mx,my]);await touch('Move',[1,mx+24,my]);await touch('Cancel');
  const paused=await state();await p.mouse.move(mx+90,my);
  assert.deepEqual(await state(),paused);assert.equal(paused.selected,false);

  await p.click('#fit');
  await p.click('#mapLayers summary');await p.selectOption('#placeFinder',{label:'Loreto'});
  await p.click('.canvas [data-dismiss]');
  const town=await at('#geo');await p.mouse.move(...town);
  assert.match(await p.innerText('.canvas .place-tip'),/Loreto/);
  const point=await mapPoint(town),z=(await state()).zoom;
  await p.mouse.dblclick(...town);await anchored(town,point);
  assert.equal((await state()).zoom,Math.min(480,z*2));
  assert.equal((await state()).selection,'');
  assert(await p.isHidden('.canvas .place-info'));
  await p.click('#fit');
  assert.deepEqual(await p.evaluate(()=>[visible.map(s=>s.id),picks.map(s=>s.id),home?.id,localStorage.length]),initial);
  await p.mouse.move(...await at('#geo'));
  const before=await state();
  await p.mouse.wheel(0,120);
  await p.waitForFunction(top=>scrollY!==top,before.scroll);
  assert.equal((await state()).zoom,before.zoom);
  await at('#geo');
  const camp=await p.evaluate(()=>{
    for(const g of document.querySelectorAll('#marker [data-id]')){
      const b=g.getBoundingClientRect(),x=b.x+b.width/2,y=b.y+b.height/2;
      if(y>60&&y<innerHeight-70&&document.elementFromPoint(x,y)?.closest('[data-id]')===g)
        return {x,y,id:g.dataset.id};
    }
  });
  assert(camp);
  const pinAt=[camp.x,camp.y].map(Math.floor),pinUnder=await mapPoint(pinAt);
  const beforeClick=await state();
  await p.mouse.dblclick(...pinAt);
  await p.waitForTimeout(450); // A pending single-click scroll must have been cancelled.
  assert.equal((await state()).scroll,beforeClick.scroll);
  assert.equal((await state()).zoom,2);
  await anchored(pinAt,pinUnder);
  await p.click('#fit');await at('#geo');
  await p.mouse.click(camp.x,camp.y);
  assert(await p.evaluate(id=>selected?.id===id&&!!$('quick'),camp.id));
  async function panAway(){
    const [x,y]=await at('#geo',.55,.43);
    await p.mouse.move(x,y);await p.mouse.down();await p.mouse.move(x-87,y+49,{steps:5});
    await p.mouse.up();await render();
    const prior=await state();
    const center=()=>p.evaluate(()=>[cx,cy]);
    const place=await center();
    assert(await p.evaluate(()=>Math.hypot(cx-xy(selected)[0],cy-xy(selected)[1])>1e-5));
    await p.click('#plus');
    assert.deepEqual(await center(),place);
    assert.equal((await state()).zoom,prior.zoom*2);
    await p.click('#minus');
    assert.deepEqual(await center(),place);
    assert.equal((await state()).zoom,prior.zoom);
    assert(await p.evaluate(id=>selected?.id===id&&!!$('quick'),camp.id));
  }
  await panAway();
  const [gx,gy]=await at('#geo',.43,.47);
  const landmark=await mapPoint([gx,gy]);
  for(const scaleFactor of [1.8,.75]){
    const prior=await state();
    await client.send('Input.synthesizePinchGesture',{x:gx,y:gy,scaleFactor,relativeSpeed:800,gestureSourceType:'mouse'});
    await p.waitForFunction(goal=>Math.abs(zoom-goal)<.01,prior.zoom*scaleFactor);
    await anchored([gx,gy],landmark);
    assert.equal((await state()).pageScale,base.pageScale);
    assert(await p.evaluate(id=>selected?.id===id&&!!$('quick'),camp.id));
  }
  await p.click('#fit');
  assert(await p.evaluate(()=>cx===270&&cy===345&&zoom===1));
  if(await p.evaluate(()=>!!stations[selected.nearest_recent])){
    await p.evaluate(()=>seeMore('wind',1,selected));
    await p.click('.station-info summary');await p.click('.station-info button');
    assert(await p.evaluate(()=>!!stationFocus));
    await panAway();
    await p.click('#fit');
  }
  await p.evaluate(()=>seeMore('about',1,sites.find(s=>LocalMap.view(s))));
  const view='#siteDialog .pin-view',control='#siteDialog .pin-map';
  await p.mouse.dblclick(...await at(view,.3,.45));
  assert.equal(await p.getAttribute(control,'data-width'),'1');
  await wheel(await at(view),40);
  await p.waitForSelector(control+'[data-width="4"]');
  assert.equal((await state()).zoom,1);
  assert.deepEqual(errors,[]);
  await p.close();
  console.log(width,'drag, selection, double click, pinch, pan after selection, scroll and close-ups passed');
}
(async()=>{
  const browser=await chromium.launch({headless:true});
  try{for(const width of [390,1366,320,768])await check(browser,width)}
  finally{await browser.close()}
})().catch(e=>{console.error(e.stack.slice(0,550));process.exitCode=1});
