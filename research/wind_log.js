// Only an explicit save records a check-in. This module never requests weather or device location.
const WindLog=(W=>{
  'use strict';
  const hour=3600000,prefix='baja.wind.checkin.v1.';
  const feelings={comfortable:'Comfortable',tolerable:'Tolerable',too_windy:'Too windy'};
  const shelter={unknown:'Shelter unknown',open:'Open',partial:'Some shelter',sheltered:'Well sheltered'};
  const reasons={planned:'I picked this time in advance',free:'I had a moment',
    calm:'I noticed how calm it was',windy:'I noticed how windy it was',forecast:'The forecast prompted me'};
  const missing={late:'No usable forecast from before that hour.',invalid:'Incomplete forecast.',
    superseded:'A newer atlas had already opened in this browser.',
    conflict:'Forecasts disagree.',clock:'Check the device clock.',missing:'No forecast available.',
    failed:'Wind update failed.',old:'Forecast was too old.',expired:'Forecast had expired.'};
  const validDate=s=>typeof s==='string'&&Number.isFinite(Date.parse(s))&&
    new Date(s).toISOString()===s.replace(/(\d\d:\d\d:\d\d)Z$/,'$1.000Z');
  const bounded=(n,max)=>Number.isFinite(n)&&n>=0&&n<=max;
  const kmh={mph:1.609344,'km/h':1,'m/s':3.6,kn:1.852};
  const meterMph=m=>m.speed*kmh[m.unit]/kmh.mph;
  const periods=[null,0,60,120,300,600,900,1800];
  // A clock suggestion only. Never feed this target into capture().
  function meterTarget(now,seconds,minute=45){
    if(!Number.isFinite(now)||!(seconds>0&&periods.includes(seconds))||![40,45].includes(minute))return null;
    const start=Math.floor(now/hour)*hour;
    const end=start+minute*60000+(now>=start+(minute+1)*60000?hour:0);
    return {from:end-seconds*1000,end,now:now>=end};
  }
  // The target is a printed minute. Starting at :30:20 still permits
  // ten full minutes by :40:20. Keep the first target for a running meter.
  function meterSchedule(now,seconds,minute=45){
    const slot=meterTarget(now,seconds,minute);
    if(!slot)return null;
    const phase=now<slot.from?'early':now<slot.from+60000?'start':'late';
    const next=phase==='late'?meterTarget(slot.end+60000,seconds,minute):null;
    return {slot,phase,next};
  }
  // Use only the saved station layer. A private pin never needs a position
  // lookup outside this file. Never switch networks as an offline file ages.
  function stationAtPin(site,stations,asof,now,distance){
    const point=p=>p&&Number.isFinite(p.lat)&&Math.abs(p.lat)<=90&&Number.isFinite(p.lon)&&Math.abs(p.lon)<=180;
    if(!point(site)||!stations||!validDate(asof+'Z')||!Number.isFinite(now)||typeof distance!=='function')return null;
    const checked=Date.parse(asof+'Z');
    if(checked>now)return null;
    let id,km=Infinity;
    for(const key of Object.keys(stations).sort()){
      const s=stations[key];
      if(!point(s))return null;
      const d=distance(site,s);
      if(d<km){id=key;km=d}
    }
    const s=stations[id];
    if(!id||!s||!Number.isFinite(km)||km<0||typeof s.name!=='string'||!s.name.trim()||
       !['SMN','SEMAR','IEM'].includes(s.agency)||!validDate(s.report_utc)||!validDate(s.receipt_utc))return null;
    const report=Date.parse(s.report_utc),receipt=Date.parse(s.receipt_utc);
    if(report>receipt||receipt>checked||checked-report>24*hour)return null;
    if(site.precision!=='pin'&&(site.nearest_recent!==id||site.station_check_utc!==asof||
       site.station_report_utc!==s.report_utc||site.station_receipt_utc!==s.receipt_utc||
       !Number.isFinite(site.station_km)||Math.abs(site.station_km-km)>.050001))return null;
    return {id,ref:{name:s.name,agency:s.agency,minute:s.agency==='SMN'?40:45,
      km:site.precision==='pin'?Math.round(km*10)/10:site.station_km,archived:now-report>=24*hour}};
  }
  function meterReference(site,stations,asof,now,distance){
    return stationAtPin(site,stations,asof,now,distance)?.ref??null;
  }
  function meterGuide(site,stations,asof,now,distance,alternative){
    const saved=stationAtPin(site,stations,asof,now,distance);
    if(!saved)return null;
    const option=alternative({...site,nearest_recent:saved.id},stations,asof,now,distance);
    if(!option)return {...saved,other:null};
    const s=stations[option.id];
    return {...saved,other:{id:option.id,name:s.name,agency:s.agency,km:Math.round(option.km*10)/10,
      minute:s.agency==='SMN'?40:45,age:option.time.label}};
  }
  function meterWindow(observed,seconds,now){
    if(!Number.isFinite(observed)||!Number.isFinite(now)||!(seconds>0&&periods.includes(seconds)))return null;
    const from=observed-seconds*1000,start=Math.floor(observed/hour)*hour;
    const until=start+hour;
    const state=now<observed?'rollback':from<start?'split':now>=until?'late':'fits';
    return {from,until,state};
  }
  const meterFields=['version','observed','speed','unit','seconds','peak','heightM','fromDeg','instrument'];
  function validMeter(m,when){
    return !!m&&m.version===1&&Object.keys(m).length===meterFields.length&&
      meterFields.every(k=>Object.hasOwn(m,k))&&validDate(m.observed)&&Date.parse(m.observed)<=when&&
      typeof m.unit==='string'&&Object.hasOwn(kmh,m.unit)&&bounded(m.speed,500/kmh[m.unit])&&
      periods.includes(m.seconds)&&(m.peak===null||
        (m.seconds>0&&bounded(m.peak,500/kmh[m.unit])&&m.peak>=m.speed))&&
      (m.heightM===null||(bounded(m.heightM,100)&&m.heightM>0))&&
      (m.fromDeg===null||bounded(m.fromDeg,360))&&typeof m.instrument==='string'&&
      m.instrument.length<=40&&m.instrument.trim()===m.instrument;
  }
  // This checks clock coverage only. A meter at camp can have a different
  // height, exposure and sampling period from the model's 10 m wind.
  function meterTiming(row){
    const m=row.meter;
    if(!m)return null;
    if(m.seconds===null)return 'unknown';
    if(m.seconds===0)return 'instant';
    const start=Math.floor(Date.parse(row.recorded)/hour)*hour;
    if(Date.parse(m.observed)-m.seconds*1000<start)return 'cross_hour';
    return row.wind?'within_hour':'unmatched';
  }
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
    if(Object.hasOwn(r,'reason')&&(typeof r.reason!=='string'||!Object.hasOwn(reasons,r.reason)))return false;
    if(r.camp.precision==='pin'){
      if(!/^spot-[a-f0-9]{64}$/.test(r.camp.id)||!r.camp.name.trim()||r.camp.name.length>90||
         Object.keys(r.camp).some(k=>!['id','name','state','precision'].includes(k)))return false;
    }else if(r.camp.id.startsWith('spot-'))return false;
    const stamp=Date.parse(r.recorded),start=Math.floor(stamp/hour)*hour;
    if(Object.hasOwn(r,'meter')&&!validMeter(r.meter,stamp))return false;
    if(Object.hasOwn(r,'meterExposure')&&(!Object.hasOwn(r,'meter')||
       !['open','partial','sheltered'].includes(r.meterExposure)))return false;
    const local=W.local(stamp,r.camp.state);
    if(local.hour!==r.localHour||local.offset!==r.offset)return false;
    const settings=W.settings(r.prefs);
    if(!Object.keys(settings).every(k=>settings[k]===r.prefs?.[k]))return false;
    if(r.wind===null)return Object.hasOwn(missing,r.match);
    return ['active','previous'].includes(r.match)&&sound(r.wind,start)&&
      (r.match!=='previous'||start>=Date.parse(r.wind.init)+18*hour)&&r.wind.score===score(r.wind,settings);
  }
  function capture(id,site,feel,cover,now,prefs,active,previous,spot,meter,reason,meterExposure){
    const {name,state,precision}=site;
    const campId=precision==='pin'?spot:site.id;
    const local=W.local(now,state);
    const row={id,camp:{id:campId,name,state,precision},feel,shelter:cover,recorded:new Date(now).toISOString(),
      localHour:local.hour,offset:local.offset,scoreVersion:1,prefs:W.settings(prefs),...match(site,now,active,previous)};
    if(row.wind)row.wind.score=score(row.wind,row.prefs);
    if(meter!==undefined)row.meter={...meter};
    if(meterExposure!==undefined)row.meterExposure=meterExposure;
    if(reason!==undefined)row.reason=reason;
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
  // Import the published version 1 shape only. Reject extra fields (including pin
  // notes or photos) before any row is offered to storage or to the preview.
  function shape(item,required,optional=[]){
    return item&&typeof item==='object'&&!Array.isArray(item)&&
      required.every(k=>Object.hasOwn(item,k))&&
      Object.keys(item).every(k=>required.includes(k)||optional.includes(k));
  }
  const entryKeys=['id','recorded','scoreVersion','camp','localHour','offset','prefs','feel','shelter','match','wind'];
  const campKeys=['id','name','precision','state'];
  const windKeys=['init','fetched','target','cellLat','cellLon','speedKmh','gustKmh','fromDeg','score'];
  const prefKeys=['wind','gust','daytime'],optionalKeys=['meter','reason','meterExposure'];
  const order=[...entryKeys,...optionalKeys,...campKeys,...windKeys,...prefKeys,...meterFields];
  function backupRow(row){
    return shape(row,entryKeys,optionalKeys)&&shape(row.camp,campKeys)&&shape(row.prefs,prefKeys)&&
      (row.wind===null||shape(row.wind,windKeys))&&valid(row)&&row.camp.name.trim().length>0&&
      row.camp.id.trim().length>0&&[row.recorded,row.wind?.init,row.wind?.fetched,row.wind?.target,
        row.meter?.observed].every(s=>s===undefined||/^(?!0000)\d{4}-/.test(s))&&
      [row.camp.id,row.camp.name,row.meter?.instrument??''].every(s=>!/[\uD800-\uDFFF]/u.test(s));
  }
  // Compare all fields, independent of object key order. Never merge by name or time.
  const signature=row=>JSON.stringify(row,order);
  function parseBackups(texts){
    const entries=new Map();
    let total=0;
    for(const text of texts){
      const data=JSON.parse(text);
      if(!shape(data,['version','rows'])||data.version!==1||!Array.isArray(data.rows))
        throw Error('Choose a version 1 wind check-in export.');
      let fields=2;
      for(const row of data.rows){
        if(!backupRow(row))throw Error('Invalid wind check-in.');
        for(const part of [row,row.camp,row.prefs,row.wind,row.meter]){
          if(part)fields+=Object.keys(part).length;
        }
        const item=entries.get(row.id);
        if(!item)entries.set(row.id,{row,key:signature(row)});
        else if(item.key!==signature(row))item.conflict=true;
        total++;
      }
      // JSON.parse takes the last value for a repeated field. Count all object
      // separators in the original JSON, excluding colons inside string values.
      const separators=text.replace(/"(?:[^"\\]|\\.)*"/g,'').match(/:/g);
      if(separators?.length!==fields)throw Error('Ambiguous wind check-in.');
    }
    return {entries,total,files:texts.length};
  }
  // A separate key for every observation avoids read/replace races across tabs.
  function book(storage){
    // Retain the exact serialized entry. The caller, current forecast and clock
    // can all change before the user has room to retry a failed write.
    const pending=new Map();
    const unsaved=()=>Array.from(pending.values(),raw=>JSON.parse(raw));
    function read(){
      const rows=new Map(unsaved().map(row=>[row.id,row]));
      let unavailable=false,skipped=0,conflicts=0;
      try{
        const store=storage();
        for(let i=0;i<store.length;i++){
          const k=store.key(i);
          if(!k?.startsWith(prefix))continue;
          const raw=store.getItem(k);
          const id=k.slice(prefix.length);
          if(pending.has(id)){
            if(pending.get(id)!==raw)conflicts++;
            continue;
          }
          try{
            const row=JSON.parse(raw);
            if(!valid(row)||k!==prefix+row.id)throw Error();
            rows.set(row.id,row);
          }catch{skipped++}
        }
      }catch{unavailable=true}
      return {rows:[...rows.values()].sort((a,b)=>Date.parse(b.recorded)-Date.parse(a.recorded)),
        unavailable,skipped,conflicts,temporary:pending.size};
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
      pending.set(row.id,raw);
      return false;
    }
    function retry(){
      let saved=0;
      for(const [id,raw] of pending){
        try{
          const store=storage(),key=prefix+id;
          if(store.getItem(key)===null)store.setItem(key,raw);
          if(store.getItem(key)!==raw)continue;
          pending.delete(id);
          saved++;
        }catch{} // Keep this entry available for another retry or private export.
      }
      return saved;
    }
    function remove(row){
      if(pending.has(row.id))return pending.get(row.id)===JSON.stringify(row)&&pending.delete(row.id);
      const key=prefix+row.id;
      try{
        const store=storage(),raw=store.getItem(key);
        if(raw!==null){
          if(raw!==JSON.stringify(row))return false;
          store.removeItem(key);
          if(store.getItem(key)!==null)return false;
        }
      }catch{return false}
      return true;
    }
    function status(store,item){
      if(item.conflict)return 'conflict';
      const id=item.row.id,raw=store.getItem(prefix+id),tab=pending.get(id);
      for(const copy of [raw,tab]){
        if(copy==null)continue;
        try{
          const other=JSON.parse(copy);
          if(!backupRow(other)||signature(other)!==item.key)return 'conflict';
        }catch{return 'conflict'}
      }
      return tab?'pending':raw===null?'missing':'saved';
    }
    function preview(backup){
      const store=storage(),items=[],counts={missing:0,saved:0,pending:0,conflict:0};
      let meters=0,pins=0;
      for(const item of backup.entries.values()){
        const state=status(store,item);
        counts[state]++;
        items.push({item,state});
        if(state==='missing'){
          if(item.row.meter)meters++;
          if(item.row.camp.precision==='pin')pins++;
        }
      }
      return {items,counts,meters,pins,total:backup.total,files:backup.files};
    }
    // Recheck the exact reviewed set, including local conflicts and pending
    // entries. A deletion in another tab cannot silently enlarge that set.
    function restore(plan){
      let added=0;
      try{
        const store=storage();
        for(const {item,state} of plan.items){
          if(!backupRow(item.row)||signature(item.row)!==item.key||status(store,item)!==state)
            return {added,state:'changed'};
        }
        for(const {item,state} of plan.items){
          if(state!=='missing')continue;
          const key=prefix+item.row.id,raw=JSON.stringify(item.row);
          if(status(store,item)!=='missing')return {added,state:'changed'};
          store.setItem(key,raw);
          if(store.getItem(key)!==raw)return {added,state:'interrupted'};
          added++;
        }
        return {added,state:'done'};
      }catch{return {added,state:'interrupted'}}
    }
    return {read,add,remove,retry,unsaved,preview,restore,isPending:id=>pending.has(id)};
  }
  return {feelings,shelter,reasons,missing,prefix,valid,capture,spotId,book,parseBackups,validMeter,meterTiming,meterMph,meterTarget,meterSchedule,meterWindow,meterReference,meterGuide};
})(typeof module!=='undefined'?require('./wind.js'):Wind);
if(typeof module!=='undefined')module.exports=WindLog;
const WindCheckIn=typeof document==='undefined'?null:(()=>{
  const {feelings,shelter,reasons,missing,prefix}=WindLog;
  for(const [key,label] of Object.entries(reasons))$('logReason').add(new Option(label,key));
  const book=WindLog.book(()=>localStorage),dialog=$('logDialog'),form=$('logForm');
  const selector=$('logCamp'),pins=new Map();
  const panel=$('meterPanel');
  let lastId=null,origin='',generation=0,reading=null;
  function stampAt(utc,state){
    const date=new Date(utc),local=Wind.local(+date,state),h=local.hour;
    const time=(h%12||12)+':'+String(date.getUTCMinutes()).padStart(2,'0')+(h<12?' AM':' PM');
    return local.date+' · '+time+' '+local.offset;
  }
  // Only the open guide or an unsaved average needs a live clock. Recheck
  // after a suspended tab wakes. The user's actual tap always stays fixed.
  const guide=$('meterGuide'),hint=$('meterHint');
  const mark=$('meterMark');
  let wake;
  const timeAt=(t,state)=>stampAt(t,state).split(' · ')[1];
  function showSchedule(now,state,minute){
    const seconds=Number($('meterLength').value);
    const plan=WindLog.meterSchedule(now,seconds,minute);
    if(!plan)return;
    const {slot,phase,next}=plan;
    const duration=seconds===60?'1 minute':seconds/60+' minutes';
    const day=t=>Wind.local(t,state).date+' local · '+new Date(t).toISOString().slice(0,16).replace('T',' ')+' UTC';
    // The live region should announce changes only, including after sleep.
    const set=(id,text)=>{if($(id).textContent!==text)$(id).textContent=text};
    set('meterCondition',next?'If already running':'');
    set('meterTarget',(slot.now?'Target minute now':'Aim for')+' · '+timeAt(slot.end,state));
    const start=timeAt(slot.from,state);
    set('meterStart',phase==='start'?'Start now and read after '+duration+'.':
      next?'Started at '+start+'? Wait the full '+duration+'.':'Start at '+start+' for '+duration+'.');
    set('meterDay',day(slot.end));
    set('meterNextStart',next?'Start · '+timeAt(next.from,state):'');
    set('meterNextTarget',next?'Read · '+timeAt(next.end,state):'');
    set('meterNextDay',next?day(next.end):'');
    $('meterNext').hidden=!next;
  }
  function clockGuide(){
    clearTimeout(wake);
    if(!dialog.open||form.hidden||document.hidden||(!reading&&!guide.open))return;
    const site=pins.get(selector.value)||findHome(selector.value);
    const now=Date.now();
    if(reading){
      const observed=Date.parse(reading.observed);
      const span=WindLog.meterWindow(observed,Number($('meterPeriod').value),now);
      hint.hidden=!span||!site;
      if(hint.hidden){hint.textContent='';return}
      const messages={
        rollback:'Check your device clock. It is earlier than the reading.',
        split:'This average began in the previous hour. You can save it as a reading only.',
        late:'The hour ended after you took this reading. You can still save it as a reading only.',
        fits:'Average from '+timeAt(span.from,site.state)+'. Save before '+timeAt(span.until,site.state)+
          ' to keep the reading and check-in in the same hour.'
      };
      if(hint.textContent!==messages[span.state])hint.textContent=messages[span.state];
      hint.classList.toggle('caution',span.state!=='fits');
    }else{
      $('meterSchedule').hidden=!site;
      $('meterChoose').hidden=!!site;
      if(!site)return;
      const info=WindLog.meterGuide(site,stations,asof,now,Planner.distance,StationTime.alternative);
      const ref=info?.ref,other=info?.other;
      const suggested=ref?.minute??45;
      const minute=Number(mark.value)||suggested;
      mark.options[0].textContent='Auto · :'+suggested;
      $('meterReference').textContent=ref?
        (ref.archived?'Archived station':'Nearest saved station')+' · '+ref.name+' · '+
          (ref.agency==='IEM'?'Airport':ref.agency)+' · '+ref.km+' km · Report '+
          StationTime.read(stations[info.id],asof,now).label:
        'No station reference. Auto uses the airport example.';
      const reasons={
        SMN:'At :40, SMN reports often line up. At :45, two can be equally close.',
        SEMAR:'In the study, SEMAR reports usually landed at :45.',
        IEM:'More airport reports fell within five minutes of :45. More matched :40 exactly.'
      };
      const limit=ref&&stationLimit(site,stations[info.id]);
      $('meterReason').textContent=(limit?limit+'. ':'')+reasons[ref?.agency??'IEM'];
      $('meterReason').classList.toggle('caution',!!limit);
      const switchMinute=$('meterSwitch');
      $('meterOther').hidden=!other;
      $('meterOtherName').textContent=other?'Another station · '+other.name+' · '+
        (other.agency==='IEM'?'Airport':other.agency)+' · '+other.km+' km':'';
      $('meterOtherTime').textContent=other?
        'Report '+other.age+' · '+(minute===other.minute?'Using':'Try')+' :'+other.minute+' past.':'';
      switchMinute.hidden=!other||minute===other.minute;
      switchMinute.textContent=other?'Use :'+other.minute+' past':'';
      switchMinute.onclick=other?()=>{
        // A suspended page may wake with a different option. Never switch the
        // minute unless the visible station is still the one being offered.
        const fresh=WindLog.meterGuide(site,stations,asof,Date.now(),Planner.distance,StationTime.alternative);
        if(selector.value!==site.id||fresh?.other?.id!==other.id||reading){clockGuide();return}
        mark.value=String(other.minute);
        clockGuide();
        mark.focus();
      }:null;
      showSchedule(now,site.state,minute);
    }
    wake=setTimeout(clockGuide,60000-now%60000+20);
  }
  guide.ontoggle=clockGuide;
  mark.onchange=$('meterLength').onchange=clockGuide;
  $('meterPeriod').onchange=clockGuide;
  dialog.addEventListener('close',()=>clearTimeout(wake));
  document.addEventListener('visibilitychange',clockGuide);
  window.addEventListener('pageshow',clockGuide);
  window.addEventListener('focus',clockGuide);
  function showMeter(row){
    const m=row.meter;
    if(!m)return '';
    const period=m.seconds===null?'Period unknown':m.seconds===0?'Instant':m.seconds/60+' min average';
    const details=[period,m.peak!==null?'Peak '+m.peak+' '+m.unit:'',
      m.heightM!==null?m.heightM+' m above ground':'',m.fromDeg!==null?'From '+m.fromDeg+'° true':'',
      esc(m.instrument)].filter(Boolean).join(' · ');
    const timing={unknown:'Reading only',instant:'Reading only',cross_hour:'Outside the check-in hour · reading only',
      unmatched:'No matching forecast',within_hour:'Average within the forecast hour'};
    const mph=m.unit==='mph'?'':' ('+WindLog.meterMph(m).toFixed(1)+' mph)';
    return '<div class="meter-result"><b>Meter · '+m.speed+' '+m.unit+mph+'</b>'+
      '<small>At meter · '+shelter[row.meterExposure??'unknown']+'</small><small>'+details+'</small>'+
      '<small>'+esc(stampAt(m.observed,row.camp.state))+'</small><small>'+timing[WindLog.meterTiming(row)]+'</small></div>';
  }
  function describe(row){
    const stamp=stampAt(row.recorded,row.camp.state);
    const f=row.wind;
    return '<b>'+(row.camp.precision==='pin'?'Private pin · ':'')+esc(row.camp.name)+'</b><small>'+esc(stamp)+'</small><p>'+
      (row.meter?'You · ':'')+feelings[row.feel]+' · '+shelter[row.shelter]+'</p>'+
      (row.reason?'<small>'+reasons[row.reason]+'</small>':'')+showMeter(row)+
      (f?'<small>Hourly forecast · Score '+Wind.hourLabel(f.score)+' · Wind '+Wind.num(f.speedKmh/1.609344)+
        ' mph · gusts to '+Wind.num(f.gustKmh/1.609344)+' mph</small><small>'+
        (row.match==='previous'?'Earlier IFS run':'IFS run')+' · '+f.init.slice(0,13).replace('T',' ')+
        ' UTC · Downloaded before the hour</small>':
        '<small>'+(row.meter?'Check-in · ':'Feeling only · ')+missing[row.match]+'</small>');
  }
  function clearMeter(){
    reading=null;
    clearTimeout(wake);
    guide.open=guide.hidden=false;
    hint.hidden=true;
    hint.textContent='';
    selector.disabled=$('addMeter').hidden=false;
    panel.hidden=panel.disabled=true;
    for(const input of panel.querySelectorAll('input,select'))input.value='';
  }
  $('addMeter').onclick=()=>{
    const site=pins.get(selector.value)||findHome(selector.value);
    if(!site){selector.reportValidity();return}
    reading={site:site.id,observed:new Date(Date.now()).toISOString()};
    guide.open=false;
    guide.hidden=true;
    clearTimeout(wake);
    $('meterTime').textContent='Taken '+stampAt(reading.observed,site.state).replace(' · ','\n');
    panel.hidden=panel.disabled=false;
    selector.disabled=$('addMeter').hidden=true;
    $('meterSpeed').focus();
    panel.scrollIntoView({block:'nearest'});
  };
  $('dropMeter').onclick=()=>{
    clearMeter();
    $('logError').hidden=true;
    $('addMeter').focus();
  };
  panel.oninput=()=>{$('logError').hidden=true;clockGuide()};
  function readMeter(){
    const number=id=>$(id).value===''?null:Number($(id).value);
    return {version:1,observed:reading.observed,unit:$('meterUnit').value,speed:number('meterSpeed'),
      seconds:number('meterPeriod'),heightM:number('meterHeight'),peak:number('meterPeak'),
      fromDeg:number('meterFrom'),instrument:$('meterName').value.trim()};
  }
  function choice(){
    mark.value='';
    $('logPinInfo').hidden=!pins.has(selector.value);
    $('logError').hidden=true;
    clockGuide();
  }
  selector.onchange=choice;
  function reset(){
    generation++;
    lastId=null;
    form.reset();
    clearMeter();
    form.inert=false;
    selector.value=origin||home?.id||'';
    choice();
    $('logResult').hidden=$('newLog').hidden=true;
    $('logResult').replaceChildren();
    $('retryReport').textContent='';
    $('logHistory').open=false;
    form.hidden=false;
    dialog.scrollTop=0;
  }
  function refresh(){
    const {rows,skipped,temporary,unavailable,conflicts}=book.read();
    $('logStorage').textContent=[
      unavailable?'Cannot read browser storage.':'',
      temporary?temporary+' in this tab only. Export before closing or reloading.':'',
      conflicts?conflicts+' conflicting. The tab copy is shown and exported. The stored copy stays separate.':'',
      skipped?skipped+' unreadable. Left in storage and excluded from export.':''
    ].filter(Boolean).join(' ');
    $('logRecovery').hidden=!temporary;
    for(const id of ['openLog','campLog'])$(id).textContent='Wind check-in'+(temporary?' · '+temporary+' unsaved':'');
    $('logCount').textContent='Past check-ins · '+rows.length;
    $('logHistory').hidden=!rows.length;
    $('logEntries').innerHTML=rows.map(row=>{
      const pending=book.isPending(row.id);
      return '<div class="log-row">'+(pending?'<small class="pending-log">In this tab only</small>':'')+
        describe(row)+'<button type="button" data-remove-log="'+row.id+'">'+
        (pending?'Discard tab copy':'Delete')+'</button></div>';
    }).join('');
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
  // Previewing files has no side effects. Leaving this panel cancels any
  // outstanding file read and drops all references to the proposed entries.
  let restoreView=0,selection=null,plan=null;
  const restorePanel=$('restorePanel'),notice=$('restoreStatus'),picker=$('logFiles');
  function message(text,caution=false){
    notice.classList.toggle('caution',caution);
    notice.textContent=text;
  }
  function clearPreview(){
    restoreView++;
    selection=plan=null;
    picker.value='';
    $('restorePreview').hidden=true;
    $('viewRestored').hidden=true;
    $('reviewLogs').open=false;
    $('restoreList').replaceChildren();
    $('applyLogs').disabled=false;
    message('');
  }
  function restoring(on){
    clearPreview();
    restorePanel.hidden=!on;
    $('checkinBody').hidden=$('showRestore').hidden=on;
    $('logHeading').textContent=on?'Restore check-ins':'Wind check-in';
    $('closeLog').textContent=on?'Back':'Close';
    if(dialog.open){
      $(on?'chooseLogs':'showRestore').focus({preventScroll:true});
      dialog.scrollTop=0;
      if(!on)clockGuide();
    }
  }
  function preview(){
    plan=null;
    $('restorePreview').hidden=true;
    $('reviewLogs').open=false;
    $('restoreList').replaceChildren();
    try{plan=book.preview(selection)}
    catch{
      message('Cannot read browser storage. Keep your files and choose them again when storage is available.',true);
      return;
    }
    const {items,counts,meters,pins,total,files}=plan;
    const noun=(n,label)=>n+' '+label+(n===1?'':'s');
    const repeated=total-items.length;
    $('restoreCaption').textContent=noun(items.length,'check-in')+' from '+noun(files,'file');
    $('restoreScope').textContent=[
      repeated?total+' records before grouping':'',
      meters?noun(meters,'meter reading')+' to add':'',
      pins?noun(pins,'private pin report')+' to add':'',
      counts.missing?'':'Nothing to add'
    ].filter(Boolean).join(' · ');
    for(const [state,n] of Object.entries(counts)){
      const cell=$(state+'Logs');
      cell.textContent=n;
      cell.parentElement.hidden=!n&&(state==='pending'||state==='conflict');
    }
    $('restoreRisk').textContent=[
      counts.conflict?'Different copies or unreadable records share an ID. Those entries stay untouched.':'',
      counts.pending?'Use Retry save on the check-in screen for tab copies.':''
    ].filter(Boolean).join(' ');
    $('restoreAction').hidden=!counts.missing;
    $('applyLogs').textContent='Restore '+noun(counts.missing,'missing check-in');
    $('applyLogs').disabled=false;
    $('reviewLogs').hidden=!items.length;
    $('restorePreview').hidden=false;
  }
  // Render names as text only, and only if a review is requested.
  $('reviewLogs').ontoggle=()=>{
    const list=$('restoreList');
    if(!plan||!$('reviewLogs').open||list.childElementCount)return;
    const labels={missing:'Missing',saved:'Already saved',pending:'In this tab only',conflict:'Skipped conflict'};
    const frag=document.createDocumentFragment();
    for(const {item:{row,conflict},state} of plan.items){
      const div=document.createElement('div'),tag=document.createElement('b'),meta=document.createElement('small');
      tag.textContent=labels[state]+' · '+(conflict?'Different entries with one ID':row.camp.name);
      meta.textContent=conflict?'Review the original files separately.':
        stampAt(row.recorded,row.camp.state)+(row.meter?' · Meter':'')+(row.wind?'':' · No forecast');
      div.append(tag,meta);
      frag.append(div);
    }
    list.append(frag);
  };
  $('showRestore').onclick=()=>{if(!form.inert||form.hidden)restoring(true)};
  $('viewRestored').onclick=()=>{
    restoring(false);
    $('logHistory').open=true;
    $('logCount').focus();
    $('logHistory').scrollIntoView({block:'center'});
  };
  $('closeLog').onclick=()=>{if(restorePanel.hidden)dialog.close();else restoring(false)};
  dialog.addEventListener('cancel',e=>{
    if(!restorePanel.hidden){e.preventDefault();restoring(false)}
  });
  dialog.addEventListener('close',()=>{if(!restorePanel.hidden)restoring(false)});
  $('chooseLogs').onclick=()=>picker.click();
  picker.onchange=async()=>{
    const files=[...picker.files];
    clearPreview();
    if(!files.length)return;
    const view=restoreView;
    message('Checking files on this device…');
    try{
      const texts=[];
      const decoder=new TextDecoder('utf-8',{fatal:true});
      for(const file of files){
        const bytes=await file.arrayBuffer();
        if(view!==restoreView||!dialog.open)return;
        texts.push(decoder.decode(bytes));
      }
      selection=WindLog.parseBackups(texts);
      message('');
      preview();
    }catch{
      if(view===restoreView)message('No changes made. Check each file is an unedited wind check-in JSON export. Use Pins for a point backup.',true);
    }
  };
  $('applyLogs').onclick=async()=>{
    if(!plan||!plan.counts.missing||$('applyLogs').disabled||restorePanel.hidden)return;
    const view=restoreView,reviewed=plan;
    $('applyLogs').disabled=true;
    const commit=()=>view===restoreView&&dialog.open?book.restore(reviewed):null;
    let outcome;
    // Serialize simultaneous restores across tabs where Web Locks are available.
    try{
      outcome=navigator.locks?await navigator.locks.request(prefix+'restore',commit):commit();
    }catch{outcome={added:0,state:'interrupted'}}
    if(view!==restoreView||!outcome)return;
    refresh();
    if(view!==restoreView)return;
    const {added,state}=outcome;
    $('viewRestored').hidden=!added||$('logHistory').hidden;
    message(added+' restored. '+(state==='done'?'Original times and forecasts preserved.':
      state==='changed'?'The log changed. Review the updated counts before continuing.':
      'Storage could not confirm every save. Keep your files. Retry any missing entries when space is available.'),state!=='done');
    preview();
    notice.focus({preventScroll:true});
    dialog.scrollTop=0;
  };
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
    try{
      checkClock();
      const now=Date.now(),profile=prefs,feel=form.elements.feel.value,cover=$('logShelter').value;
      const reason=$('logReason').value||undefined;
      const meter=reading?readMeter():undefined;
      const exposure=meter?$('meterExposure').value||undefined:undefined;
      if(meter){
        if(reading.site!==site.id||Date.parse(meter.observed)>now)
          return problem('Camp or clock changed. Remove the reading and take it again.');
        if(!WindLog.validMeter(meter,now)){
          if(meter.heightM===0)return problem('Enter height above zero or leave it blank.');
          if(meter.peak!==null&&!meter.seconds)return problem('Choose the averaging period or leave the peak blank.');
          if(meter.peak!==null&&meter.peak<meter.speed)return problem('The peak cannot be lower than the average.');
          return problem('Check meter speed, peak and units. The maximum is 500 km/h.');
        }
      }
      form.inert=true;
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
      const row=WindLog.capture(id,site,feel,cover,now,profile,active,previous,spot,meter,reason,exposure);
      const saved=book.add(row);
      lastId=id;
      $('retryReport').textContent='';
      clearTimeout(wake);
      form.hidden=true;
      $('logHistory').open=false;
      $('logResult').innerHTML='<h3>'+(saved?'Saved in this browser':'Kept in this tab only')+'</h3>'+describe(row);
      $('logResult').hidden=$('newLog').hidden=false;
      refresh();
      $(saved?'newLog':'retryLogs').focus();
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
      b.textContent=book.isPending(b.dataset.removeLog)?'Confirm discard':'Confirm delete';
      return;
    }
    const row=book.read().rows.find(r=>r.id===b.dataset.removeLog);
    const removed=row&&book.remove(row);
    if(removed&&lastId===row.id)reset();
    refresh();
    if(!removed)$('logStorage').textContent+=' Could not confirm deletion. Check browser storage.';
  };
  $('retryLogs').onclick=()=>{
    const last=book.isPending(lastId),saved=book.retry();
    if(last&&!book.isPending(lastId))$('logResult').querySelector('h3').textContent='Saved in this browser';
    refresh();
    $('retryReport').textContent=saved?saved+' saved with original times.':'Retry failed. Export unsaved to keep a copy.';
    if($('logRecovery').hidden)$('retryReport').focus();
  };
  function download(rows,name){
    if(!rows.length)return;
    const a=document.createElement('a');
    a.href=URL.createObjectURL(new Blob([JSON.stringify({version:1,rows},null,2)],{type:'application/json'}));
    a.download=name;
    a.click();
    setTimeout(()=>URL.revokeObjectURL(a.href),1000);
  }
  $('logExport').onclick=()=>download(refresh(),'baja-private-checkins.json');
  $('exportPending').onclick=()=>download(book.unsaved(),'baja-private-unsaved-checkins.json');
  let refreshSoon;
  window.addEventListener('storage',e=>{
    if(!dialog.open||(e.key!==null&&!e.key.startsWith(prefix)))return;
    // A bulk restore can send many storage events to a second open tab.
    clearTimeout(refreshSoon);
    refreshSoon=setTimeout(()=>{if(dialog.open)refresh()},40);
  });
  return {open};
})();
