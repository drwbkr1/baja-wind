// Only an explicit save records a check-in. This module never requests weather or device location.
const WindLog=(W=>{
  'use strict';
  const hour=3600000,prefix='baja.wind.checkin.v1.';
  const feelings={comfortable:'Comfortable',tolerable:'Tolerable',too_windy:'Too windy'};
  const shelter={unknown:'Shelter unknown',open:'Open',partial:'Some shelter',sheltered:'Well sheltered'};
  const missing={late:'No usable forecast from before that hour.',invalid:'Incomplete forecast.',
    superseded:'A newer atlas had already opened in this browser.',
    conflict:'Forecasts disagree.',clock:'Check the device clock.',missing:'No forecast available.',
    failed:'Wind update failed.',old:'Forecast was too old.',expired:'Forecast had expired.'};
  const validDate=s=>typeof s==='string'&&Number.isFinite(Date.parse(s))&&
    new Date(s).toISOString()===s.replace(/(\d\d:\d\d:\d\d)Z$/,'$1.000Z');
  const bounded=(n,max)=>Number.isFinite(n)&&n>=0&&n<=max;
  const score=(f,p)=>W.scoreHour({speed:f.speedKmh/1.609344,gust:f.gustKmh/1.609344},p);
  function sound(f,start){
    if(!f||!validDate(f.init)||!validDate(f.fetched)||Date.parse(f.target)!==start||
       !validDate(f.target))return false;
    const init=Date.parse(f.init),receipt=Date.parse(f.fetched);
    return init%(12*hour)===0&&receipt>=init+6*hour&&receipt<start&&start<init+24*hour&&
      Number.isFinite(f.cellLat)&&Math.abs(f.cellLat)<=90&&Number.isFinite(f.cellLon)&&Math.abs(f.cellLon)<=180&&
      bounded(f.speedKmh,500)&&bounded(f.gustKmh,500)&&bounded(f.fromDeg,360);
  }
  function match(site,now,active,previous){
    const start=Math.floor(now/hour)*hour;
    const timing=W.freshness(active,now);
    if(timing.warning)return {match:timing.status,wind:null};
    if(timing.fetched>now)return {match:'clock',wind:null};
    if(timing.init%(12*hour)!==0||timing.fetched<timing.init+6*hour)
      return {match:'invalid',wind:null};
    // Use the preceding full run only when the current one arrived during this hour.
    const prior=timing.fetched>=start;
    const fc=prior?previous:active;
    const t=W.freshness(fc,now);
    if(prior&&(t.warning||t.init!==timing.init-12*hour||t.fetched>=start))
      return {match:'late',wind:null};
    const g=fc.data[site.id],i=(start-t.init)/hour;
    if(!g||![g.speed,g.gust,g.direction].every(a=>Array.isArray(a)&&a.length===216))
      return {match:'invalid',wind:null};
    const wind={init:fc.init,fetched:fc.fetched,target:new Date(start).toISOString(),
      cellLat:g.lat,cellLon:g.lon,speedKmh:g.speed[i],gustKmh:g.gust[i],fromDeg:g.direction[i]};
    if(!sound(wind,start))return {match:'invalid',wind:null};
    return {match:prior?'previous':'active',wind};
  }
  function valid(r){
    if(!r||r.scoreVersion!==1||typeof r.id!=='string'||!/^[a-f0-9]{32}$/.test(r.id)||!validDate(r.recorded)||
       !r.camp||![r.camp.id,r.camp.name].every(v=>typeof v==='string'&&v.length>0)||
       !['BC','BCS'].includes(r.camp.state)||!['site','area','pin'].includes(r.camp.precision)||
       typeof r.feel!=='string'||typeof r.shelter!=='string'||typeof r.match!=='string'||
       !Object.hasOwn(feelings,r.feel)||!Object.hasOwn(shelter,r.shelter))return false;
    if(r.camp.precision==='pin'){
      if(!/^spot-[a-f0-9]{64}$/.test(r.camp.id)||!r.camp.name.trim()||r.camp.name.length>90||
         Object.keys(r.camp).some(k=>!['id','name','state','precision'].includes(k)))return false;
    }else if(r.camp.id.startsWith('spot-'))return false;
    const stamp=Date.parse(r.recorded),start=Math.floor(stamp/hour)*hour;
    const local=W.local(stamp,r.camp.state);
    if(local.hour!==r.localHour||local.offset!==r.offset)return false;
    const settings=W.settings(r.prefs);
    if(!Object.keys(settings).every(k=>settings[k]===r.prefs?.[k]))return false;
    if(r.wind===null)return Object.hasOwn(missing,r.match);
    return ['active','previous'].includes(r.match)&&sound(r.wind,start)&&
      (r.match!=='previous'||start>=Date.parse(r.wind.init)+18*hour)&&r.wind.score===score(r.wind,settings);
  }
  function capture(id,site,feel,cover,now,prefs,active,previous,spot){
    const {name,state,precision}=site;
    const campId=precision==='pin'?spot:site.id;
    const local=W.local(now,state);
    const row={id,camp:{id:campId,name,state,precision},feel,shelter:cover,recorded:new Date(now).toISOString(),
      localHour:local.hour,offset:local.offset,scoreVersion:1,prefs:W.settings(prefs),...match(site,now,active,previous)};
    if(row.wind)row.wind.score=score(row.wind,row.prefs);
    if(!valid(row))throw Error('Check camp, clock and entry');
    return row;
  }
  // Keep separate positions separate even within one rounded forecast point.
  // The export omits the random source ID and exact position. It is still private.
  async function spotId(pin){
    if(!/^camp-[a-f0-9]{32}$/.test(pin.id)||![pin.lat,pin.lon].every(Number.isFinite))
      throw Error('Invalid camp pin');
    const bytes=new TextEncoder().encode(JSON.stringify([pin.id,pin.lat,pin.lon]));
    const hash=await crypto.subtle.digest('SHA-256',bytes);
    return 'spot-'+Array.from(new Uint8Array(hash),v=>v.toString(16).padStart(2,'0')).join('');
  }
  // A separate key for every observation avoids read/replace races across tabs.
  function book(storage){
    const pending=new Map();
    function read(){
      const rows=new Map(pending);
      let unavailable=false,skipped=0;
      try{
        const store=storage();
        for(let i=0;i<store.length;i++){
          const k=store.key(i);
          if(!k?.startsWith(prefix))continue;
          const raw=store.getItem(k);
          try{
            const row=JSON.parse(raw);
            if(!valid(row)||k!==prefix+row.id)throw Error();
            rows.set(row.id,row);
          }catch{skipped++}
        }
      }catch{unavailable=true}
      return {rows:[...rows.values()].sort((a,b)=>Date.parse(b.recorded)-Date.parse(a.recorded)),
        unavailable,skipped,temporary:pending.size};
    }
    function add(row){
      if(!valid(row))throw Error('Invalid check-in');
      const key=prefix+row.id,raw=JSON.stringify(row);
      if(pending.has(row.id))throw Error('Duplicate check-in');
      let duplicate=false;
      try{
        const store=storage();
        duplicate=store.getItem(key)!==null;
        if(!duplicate){
          store.setItem(key,raw);
          if(store.getItem(key)===raw)return true;
        }
      }catch{} // Storage may be blocked or full. Keep an exportable copy in this tab.
      if(duplicate)throw Error('Duplicate check-in');
      pending.set(row.id,row);
      return false;
    }
    function remove(row){
      const key=prefix+row.id;
      try{
        const store=storage(),raw=store.getItem(key);
        if(raw!==null){
          if(raw!==JSON.stringify(row))return false;
          store.removeItem(key);
          if(store.getItem(key)!==null)return false;
        }
      }catch{if(!pending.has(row.id))return false}
      pending.delete(row.id);
      return true;
    }
    return {read,add,remove};
  }
  return {feelings,shelter,missing,prefix,valid,capture,spotId,book};
})(typeof module!=='undefined'?require('./wind.js'):Wind);
if(typeof module!=='undefined')module.exports=WindLog;
const WindCheckIn=typeof document==='undefined'?null:(()=>{
  const {feelings,shelter,missing,prefix}=WindLog;
  const book=WindLog.book(()=>localStorage),dialog=$('logDialog'),form=$('logForm');
  const selector=$('logCamp'),pins=new Map();
  let lastId=null,origin='',generation=0;
  function describe(row){
    const date=new Date(row.recorded),h=row.localHour;
    const time=(h%12||12)+':'+String(date.getUTCMinutes()).padStart(2,'0')+(h<12?' AM':' PM');
    const stamp=Wind.local(+date,row.camp.state).date+' · '+time+' '+row.offset;
    const f=row.wind;
    return '<b>'+(row.camp.precision==='pin'?'Private pin · ':'')+esc(row.camp.name)+'</b><small>'+esc(stamp)+'</small><p>'+
      feelings[row.feel]+' · '+shelter[row.shelter]+'</p>'+
      (f?'<small>Hourly forecast · Score '+Wind.hourLabel(f.score)+' · Wind '+Wind.num(f.speedKmh/1.609344)+
        ' mph · gusts to '+Wind.num(f.gustKmh/1.609344)+' mph</small><small>'+
        (row.match==='previous'?'Earlier IFS run':'IFS run')+' · '+f.init.slice(0,13).replace('T',' ')+
        ' UTC · Downloaded before the hour</small>':
        '<small>Feeling only · '+missing[row.match]+'</small>');
  }
  function choice(){
    $('logPinInfo').hidden=!pins.has(selector.value);
    $('logError').hidden=true;
  }
  selector.onchange=choice;
  function reset(){
    generation++;
    lastId=null;
    form.reset();
    form.inert=false;
    selector.value=origin||home?.id||'';
    choice();
    $('logResult').hidden=$('newLog').hidden=true;
    $('logResult').replaceChildren();
    $('logHistory').open=false;
    form.hidden=false;
    dialog.scrollTop=0;
  }
  function refresh(){
    const {rows,skipped,temporary,unavailable}=book.read();
    $('logStorage').textContent=[
      unavailable?'Cannot read browser storage.':'',
      temporary?temporary+' in this tab only. Export before closing or reloading.':'',
      skipped?skipped+' unreadable. Left in storage and excluded from export.':''
    ].filter(Boolean).join(' ');
    $('logCount').textContent='Past check-ins · '+rows.length;
    $('logHistory').hidden=!rows.length;
    $('logEntries').innerHTML=rows.map(row=>'<div class="log-row">'+describe(row)+
      '<button type="button" data-remove-log="'+row.id+'">Delete</button></div>').join('');
    if(lastId&&!unavailable&&!rows.some(r=>r.id===lastId))reset();
    return rows;
  }
  function open(pin){
    $('guide').open=false;
    selector.innerHTML=$('home').innerHTML;
    selector.options[0].textContent='Choose your camp';
    pins.clear();
    origin=pin?.id||'';
    function addPins(){
      const camps=Pins.list();
      if(!camps.length)return;
      const group=document.createElement('optgroup');
      group.label='My private camps';
      for(const {id,name,lat,lon,state} of camps){
        pins.set(id,{id,name,lat,lon,state,precision:'pin'});
        const duplicate=camps.some(p=>p.id!==id&&p.name===name&&p.state===state);
        const label='Private · '+name+' · '+state+(duplicate?' · '+lat+', '+lon:'');
        group.append(new Option(label,id));
      }
      selector.options[0].after(group);
    }
    addPins();
    reset();
    refresh();
    dialog.showModal();
    // A slow IndexedDB open should never block a catalog check-in.
    const view=generation;
    if(!pins.size)Pins.ready().then(()=>{
      if(view===generation&&dialog.open&&!pins.size)addPins();
    });
  }
  $('openLog').onclick=$('campLog').onclick=()=>open();
  $('closeLog').onclick=()=>dialog.close();
  $('newLog').onclick=()=>{reset();$('logCamp').focus()};
  form.onsubmit=async e=>{
    e.preventDefault();
    if(form.hidden||form.inert)return;
    const pin=pins.get(selector.value);
    const site=pin||findHome(selector.value);
    if(!site)return;
    const view=generation,live=()=>view===generation&&dialog.open;
    function problem(text){
      $('logError').textContent=text;
      $('logError').hidden=false;
    }
    form.inert=true;
    try{
      checkClock();
      const now=Date.now(),profile=prefs,feel=form.elements.feel.value,cover=$('logShelter').value;
      let active=forecast,previous=layers.previousIssue,spot;
      if(pin){
        spot=await WindLog.spotId(pin);
        const data=await Pins.logWeather(pin);
        if(!live())return;
        if(!data)return problem('This pin changed. Close the check-in and reopen the pin before saving.');
        active=data.forecast;
        previous=data.previous;
      }
      const id=Array.from(crypto.getRandomValues(new Uint8Array(16)),v=>v.toString(16).padStart(2,'0')).join('');
      const row=WindLog.capture(id,site,feel,cover,now,profile,active,previous,spot);
      const saved=book.add(row);
      lastId=id;
      form.hidden=true;
      $('logHistory').open=false;
      $('logResult').innerHTML='<h3>'+(saved?'Saved in this browser':'Kept in this tab only')+'</h3>'+describe(row);
      $('logResult').hidden=$('newLog').hidden=false;
      refresh();
      $('newLog').focus();
      dialog.scrollTop=0;
    }catch{
      if(live())problem(pin?'Could not check this private pin. Reopen it and check browser storage.':
        'Could not record this check-in. Check the camp and device clock.');
    }finally{if(view===generation)form.inert=false}
  };
  $('logEntries').onclick=e=>{
    const b=e.target.closest('[data-remove-log]');
    if(!b)return;
    if(!b.dataset.confirm){
      b.dataset.confirm='yes';
      b.textContent='Confirm delete';
      return;
    }
    const row=book.read().rows.find(r=>r.id===b.dataset.removeLog);
    const removed=row&&book.remove(row);
    refresh();
    if(!removed)$('logStorage').textContent='Could not confirm deletion. Check browser storage.';
  };
  $('logExport').onclick=()=>{
    const rows=refresh();
    if(!rows.length)return;
    const a=document.createElement('a');
    a.href=URL.createObjectURL(new Blob([JSON.stringify({version:1,rows},null,2)],{type:'application/json'}));
    a.download='baja-private-checkins.json';
    a.click();
    setTimeout(()=>URL.revokeObjectURL(a.href),1000);
  };
  window.addEventListener('storage',e=>{
    if(dialog.open&&(e.key===null||e.key.startsWith(prefix)))refresh();
  });
  return {open};
})();
