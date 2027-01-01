// Opt-in browser downloads. Only the builder's fixed, rounded points go on the wire.
const BrowserWeather=(planner=>{
  'use strict';
  const {distance}=planner;
  const HOUR=3600000, cycle=12*HOUR, batchSize=40, hours=216;
  const key='baja.wind.weather.v1';
  const fields=[
    ['wind_speed_10m','speed','km/h',500],
    ['wind_direction_10m','direction','°',360],
    ['wind_gusts_10m','gust','km/h',500]
  ];
  const eligible=now=>Math.floor((now-6*HOUR)/cycle)*cycle;
  const utc=ms=>new Date(ms).toISOString().replace('.000Z','Z');
  const minute=ms=>utc(ms).slice(0,16);
  class InvalidWind extends Error{}
  class MissingWind extends InvalidWind{}
  class GridConflict extends InvalidWind{}
  const requireValid=ok=>{if(!ok)throw new InvalidWind('Incomplete or inconsistent wind data')};
  const signature=g=>JSON.stringify([g.lat,g.lon,g.speed,g.direction,g.gust]);
  function same(a,b){
    return Object.keys(a.data).length===Object.keys(b.data).length&&
      Object.entries(a.data).every(([id,g])=>b.data[id]&&signature(g)===signature(b.data[id]));
  }

  function checkGrid(g,lat,lon,grids){
    requireValid(g&&Number.isFinite(g.lat)&&Number.isFinite(g.lon)&&Math.abs(g.lat)<=90&&
      Math.abs(g.lon)<=180&&distance({lat,lon},g)<40);
    for(const [,name,,max] of fields){
      const values=g[name];
      requireValid(Array.isArray(values)&&values.length===hours);
      for(const [j,v] of values.entries()){
        if(v===null&&name==='gust'&&j===0)continue;
        if(v===null)throw new MissingWind();
        requireValid(Number.isFinite(v)&&v>=0&&v<=max);
      }
    }
    const point=g.lat+','+g.lon,values=signature(g);
    if(grids.has(point)&&grids.get(point)!==values)throw new GridConflict();
    grids.set(point,values);
    return point;
  }

  // A new file does not replace this tab's catalog or its downloaded weather.
  // Share only the run and receipt, scoped to the builder's fixed weather points.
  function fileNotice(points,version,file,storage){
    if(typeof version!=='string'||!/^[a-f0-9]{20}$/.test(version))return {};
    const fileKey='baja.wind.opened.v1.'+version;
    const valid=s=>s&&Number.isSafeInteger(s.init)&&s.init>0&&s.init%cycle===0&&
      Number.isSafeInteger(s.fetched)&&s.fetched>=s.init+6*HOUR&&s.fetched<s.init+24*HOUR;
    const stamp={init:Date.parse(file?.init),fetched:Date.parse(file?.fetched)};
    const matches=(ms,raw)=>utc(ms)===raw||new Date(ms).toISOString()===raw;
    let complete=false,latest;
    try{
      requireValid(valid(stamp)&&matches(stamp.init,file.init)&&matches(stamp.fetched,file.fetched)&&
        !file.failed&&!file.conflict&&file.hours===hours);
      const grids=new Map();
      let count=0;
      for(const [lat,lon,ids] of points){
        const cells=new Set(ids.map(id=>checkGrid(file.data[id],lat,lon,grids)));
        requireValid(cells.size===1);
        count+=ids.length;
      }
      complete=count===Object.keys(file.data).length;
    }catch{} // An incomplete file must never pause another tab.
    return {fileKey,newerFile(active,now=Date.now()){
      const here=Date.parse(active?.init);
      if(!Number.isFinite(here)||!Number.isFinite(now))return;
      const usable=s=>valid(s)&&s.fetched<=now&&now<s.init+24*HOUR;
      // A damaged or older write cannot reopen a preview we already paused.
      let local,raw,seen;
      try{
        local=storage();
        raw=local.getItem(fileKey);
      }catch{local=null}
      try{seen=JSON.parse(raw)}catch{}
      if(usable(seen)&&(!usable(latest)||seen.init>latest.init))latest=seen;
      if(usable(latest)&&latest.init>here)return latest.init;
      if(!complete||here!==stamp.init||active.failed||active.conflict||!usable(stamp))return;
      if(usable(seen)&&seen.init>=here)return;
      try{
        local?.setItem(fileKey,JSON.stringify(stamp));
      }catch{} // File storage can be unavailable or read-only.
    }};
  }

  function prepare(sites,points){
    const byId=new Map(sites.filter(s=>s.forecast_point==='rounded').map(s=>[s.id,s]));
    const seen=new Set(),groups=[];
    requireValid(Array.isArray(points)&&points.length>0);
    for(const [lat,lon,ids] of points){
      requireValid(Array.isArray(ids)&&ids.length&&Number.isFinite(lat)&&Number.isFinite(lon)&&
        Number(lat.toFixed(2))===lat&&Number(lon.toFixed(2))===lon);
      for(const id of ids){
        const s=byId.get(id);
        requireValid(s&&!seen.has(id)&&Math.abs(lat-s.lat)<=.005000001&&Math.abs(lon-s.lon)<=.005000001);
        seen.add(id);
      }
    }
    requireValid(seen.size===byId.size);
    for(let i=0;i<points.length;i+=batchSize)groups.push(points.slice(i,i+batchSize));
    function url(init,group){
      const axis=i=>group.map(p=>p[i].toFixed(2)).join(',');
      return 'https://single-runs-api.open-meteo.com/v1/forecast?'+new URLSearchParams({
        latitude:axis(0),longitude:axis(1),hourly:fields.map(f=>f[0]).join(','),models:'ecmwf_ifs',
        run:minute(init),forecast_hours:String(hours),cell_selection:'land',wind_speed_unit:'kmh',timezone:'GMT'
      });
    }

    // Check both downloads and saved copies against the same run, units and point order.
    function check(packet,partial){
      const {init,batches}=packet;
      requireValid(Number.isSafeInteger(init)&&init%cycle===0&&Array.isArray(batches)&&
        (partial?batches.length>0&&batches.length<groups.length:batches.length===groups.length));
      const times=Array.from({length:hours},(_,i)=>minute(init+i*HOUR));
      const grids=new Map(),data={};
      let receipt=init+6*HOUR;
      for(const [index,{cells,fetched}] of batches.entries()){
        const group=groups[index];
        requireValid(Number.isSafeInteger(fetched)&&fetched>=receipt&&fetched<init+24*HOUR&&
          Array.isArray(cells)&&cells.length===group.length);
        receipt=fetched;
        for(const [i,[lat,lon,ids]] of group.entries()){
          const c=cells[i];
          requireValid(c&&c.hourly&&c.hourly_units);
          const g={lat:c.latitude,lon:c.longitude};
          requireValid((c.location_id===undefined?0:c.location_id)===i&&c.utc_offset_seconds===0&&
            Array.isArray(c.hourly.time)&&c.hourly.time.length===hours&&
            times.every((time,j)=>time===c.hourly.time[j]));
          for(const [field,name,unit] of fields){
            requireValid(c.hourly_units[field]===unit);
            g[name]=c.hourly[field];
          }
          checkGrid(g,lat,lon,grids);
          for(const id of ids)data[id]={...g,km:Math.round(distance(byId.get(id),g)*10)/10};
        }
      }
      if(!partial)return {init:utc(init),fetched:utc(receipt),hours,failed:false,data};
    }
    const validate=packet=>check(packet,false);
    const binding=JSON.stringify(points);
    // A pending group never supplies scores. Recheck it against the current request on every retry.
    async function checksum(init,batches){
      const bytes=new TextEncoder().encode(JSON.stringify([binding,init,batches]));
      const hash=await crypto.subtle.digest('SHA-256',bytes);
      return Array.from(new Uint8Array(hash),v=>v.toString(16).padStart(2,'0')).join('');
    }
    async function resume(init,pending){
      if(pending?.init!==init)return [];
      try{
        check(pending,true);
        if(pending.batches.at(-1).fetched<=Date.now()&&
           await checksum(init,pending.batches)===pending.digest)return pending.batches.slice();
      }catch{} // Damaged storage or an unavailable digest requires a full request.
      return [];
    }
    async function download(init,signal,progress,request=fetch,pending,onPartial=()=>{}){
      requireValid(init===eligible(Date.now()));
      const batches=await resume(init,pending);
      const reused=batches.length;
      if(reused)onPartial(batches.slice());
      for(const group of groups.slice(reused)){
        signal.throwIfAborted();
        progress(batches.length+1,groups.length,reused);
        const response=await request(url(init,group),{signal,credentials:'omit',referrerPolicy:'no-referrer',
          redirect:'error',mode:'cors',cache:'no-store'});
        requireValid(response.ok);
        const body=await response.json();
        signal.throwIfAborted();
        batches.push({fetched:Date.now(),cells:Array.isArray(body)?body:[body]});
        if(batches.length<groups.length){
          check({init,batches},true);
          onPartial(batches.slice());
        }
      }
      const packet={init,batches};
      validate(packet);
      return packet;
    }
    return {validate,download,binding,checksum};
  }

  function open(sites,points,file,prior,storage=()=>localStorage,version){
    const {validate,download,binding,checksum}=prepare(sites,points);
    const notice=fileNotice(points,version,file,storage);
    let state={forecast:file,previous:prior,note:''},saved={binding},lastRead;
    const decoded=raw=>{
      const copy=JSON.parse(raw);
      if(copy?.binding!==binding)return null;
      const active=copy.current?validate(copy.current):null;
      const attempted=copy.failedFor;
      if(attempted!=null)requireValid(Number.isSafeInteger(attempted)&&attempted%cycle===0);
      return {copy,active};
    };
    const start=f=>Date.parse(f?.init)||0;
    // A failed request is neither a receipt nor a change to the model's
    // clock. Do not guess when an older browser or file made its attempt.
    function lastFailure(forecast,copy,now=Date.now()){
      const current=start(forecast),target=eligible(now);
      const failure=(source,init,at)=>{
        if(!(init>current&&init<=target))return;
        const timed=Number.isSafeInteger(at)&&at<=now&&eligible(at)===init&&
          (!forecast||Date.parse(forecast.fetched)<=at);
        return {source,init,at:timed?at:null,older:init<target};
      };
      const parsed=s=>typeof s==='string'&&Number.isFinite(Date.parse(s))&&utc(Date.parse(s))===s?Date.parse(s):NaN;
      const update=current===start(file)&&file?.failed&&file.failedUpdate;
      const disk=update&&failure('File',parsed(update.init),parsed(update.at));
      const browser=failure('Browser',copy.failedFor,copy.failedAt);
      if(!browser)return disk;
      if(disk&&(disk.init>browser.init||disk.init===browser.init&&browser.at&&disk.at>browser.at))return disk;
      return browser;
    }
    function apply(record){
      const {copy,active}=record;
      saved=copy;
      let forecast=file,previous=prior,note='';
      if(active&&start(active)>start(file)){
        forecast=active;
        previous=start(file)===start(active)-cycle&&copy.conflictFor!==start(file)?file:null;
        if(copy.previous?.init===start(active)-cycle&&copy.conflictFor!==copy.previous.init){
          try{
            const previousCopy=validate(copy.previous);
            previous=previous&&!same(previous,previousCopy)?null:previous||previousCopy;
          }catch{} // Comparison is optional.
        }
        note='Wind saved in this browser. The file and station reports are unchanged.';
      }else if(active&&start(active)===start(file)&&!same(active,file)){
        saved.conflictFor=start(file);
      }else if(active&&start(active)===start(file)-cycle){
        previous=copy.conflictFor===start(active)||(prior&&!same(prior,active))?null:prior||active;
      }
      if(forecast&&copy.conflictFor===start(forecast)){
        forecast={...forecast,conflict:true};
        note='Two copies disagree. Wait for the next run.';
      }
      if(copy.failedFor>start(forecast)&&lastFailure(forecast,copy)?.source!=='File'){
        if(forecast)forecast={...forecast,failed:true,missingWind:false};
        note=copy.reason==='missing'?'The new run has missing wind values.':
          copy.reason==='conflict'?'Two groups disagree at a shared forecast point. Retry both groups.':
          copy.reason==='invalid'?'The new wind data failed validation. Try again later.':
          copy.reason==='timeout'?'The update timed out. Retry when connected.':
          'Download interrupted. Check your connection and try again.';
        if(copy.pending?.init===copy.failedFor&&copy.failedFor===eligible(Date.now()))
          note+=' Retry will recheck saved groups first.';
      }
      if(previous&&(start(previous)!==start(forecast)-cycle||previous.failed||
          !(Date.parse(previous.fetched)<Date.parse(forecast.fetched))))previous=null;
      state={forecast,previous,note};
    }
    try{
      lastRead=storage().getItem(key);
      const record=decoded(lastRead);
      if(record)apply(record);
    }catch{state.note='Could not read saved wind in this browser. Using the file.'}
    // Events can arrive late or out of order. Re-read shared storage, never the event payload.
    // A removed, unrelated or damaged copy cannot undo this tab's last verified download.
    function sync(){
      let record;
      try{
        const raw=storage().getItem(key);
        if(raw===lastRead)return false;
        lastRead=raw;
        record=decoded(raw);
      }catch{return false}
      if(!record)return false;
      const {copy,active}=record,here=start(state.forecast),incoming=start(active);
      const failed=copy.failedFor||0;
      if(incoming<here&&failed<=here)return false;
      if(saved.failedFor>Math.max(incoming,failed))return false;
      if(incoming===here&&active&&(state.forecast.conflict||!same(state.forecast,active)))
        copy.conflictFor=here;
      if(incoming<here&&saved.current?.init===here){
        // A peer may have failed after we obtained a newer, tab-only copy.
        record.active=validate(saved.current);
        record.copy={...saved,failedFor:failed,failedAt:copy.failedAt,reason:copy.reason,pending:copy.pending};
      }
      apply(record);
      if(incoming>here&&!state.forecast.conflict&&!state.forecast.failed)
        state.note='Wind updated in another tab. The file and station reports are unchanged.';
      return true;
    }
    function finish(init,packet,reason,pending,failedAt){
      // A different tab may already have finished the update.
      sync();
      if(start(state.forecast)>=init){
        if(packet&&start(state.forecast)===init&&!same(state.forecast,validate(packet))){
          state.forecast={...state.forecast,conflict:true};
          state.note='Two downloads disagree. Wait for the next run.';
          saved={...saved,conflictFor:init};
          try{
            const raw=JSON.stringify(saved);
            storage().setItem(key,raw);
            lastRead=raw;
          }catch{}
        }
        return;
      }
      if(saved.failedFor>init)return;
      const copy=packet?{binding,current:packet}:{...saved,failedFor:init,failedAt,reason,pending};
      if(packet&&saved.current?.init===init-cycle&&!state.forecast?.conflict)copy.previous=saved.current;
      if(packet&&state.forecast?.conflict)copy.conflictFor=start(state.forecast);
      // Preserve active weather and the warning ahead of optional data if space runs out.
      for(const omit of [null,'pending','previous']){
        if(omit&&!copy[omit])continue;
        if(omit)delete copy[omit];
        const raw=JSON.stringify(copy);
        try{storage().setItem(key,raw)}
        catch{continue}
        lastRead=raw;
        apply(decoded(raw));
        return;
      }
      apply(decoded(JSON.stringify(copy)));
      state.note=packet?'Wind updated for this tab only. Reopening may restore older weather.':
        'Download failed. This browser could not save the warning.';
    }
    return {get state(){
      const attempt=lastFailure(state.forecast,saved);
      if(!attempt||state.forecast&&!state.forecast.failed)return state;
      const note=attempt.older?'A newer run is eligible. Start a fresh update.':state.note;
      // Space out manual checks after a partial response. This clock says
      // nothing about provider readiness and must never gate a download.
      const missing=attempt.source==='File'?file.missingWind===true:saved.reason==='missing';
      const view={...state,attempt,note};
      if(missing&&attempt.at&&!attempt.older&&!state.forecast?.conflict){
        const retryAt=(Math.ceil(attempt.at/60000)+10)*60000;
        if(eligible(retryAt)===attempt.init)view.retryAt=retryAt;
      }
      return view;
    },sync,fileKey:notice.fileKey,
      newerFile:now=>notice.newerFile?.(state.forecast,now),
      async update(signal,progress,request){
      sync();
      const init=eligible(Date.now());
      if(!(init>start(state.forecast)))return;
      let packet,pending,reason,prefix,failedAt;
      const retry=saved.failedFor===init?saved.pending:null;
      try{packet=await download(init,signal,progress,request,retry,groups=>{prefix=groups})}
      catch(e){
        if(signal.aborted&&signal.reason!=='timeout')return;
        failedAt=Date.now();
        reason=signal.aborted?'timeout':e instanceof GridConflict?'conflict':e instanceof MissingWind?'missing':
          e instanceof InvalidWind||e instanceof SyntaxError?'invalid':'interrupted';
        if(prefix&&reason!=='conflict'){
          try{pending={init,batches:prefix,digest:await checksum(init,prefix)}}catch{}
        }
      }
      if(!signal.aborted||signal.reason==='timeout')finish(init,packet,reason,pending,failedAt);
    }};
  }
  return {key,eligible,prepare,open,same};
})(typeof module!=='undefined'?require('./planner.js'):Planner);
if(typeof module!=='undefined')module.exports=BrowserWeather;
