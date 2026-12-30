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
  const requireValid=ok=>{if(!ok)throw Error('Incomplete or inconsistent wind data')};
  const signature=g=>JSON.stringify([g.lat,g.lon,g.speed,g.direction,g.gust]);
  function same(a,b){
    return Object.keys(a.data).length===Object.keys(b.data).length&&
      Object.entries(a.data).every(([id,g])=>b.data[id]&&signature(g)===signature(b.data[id]));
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
    function validate(packet){
      const {init,batches}=packet;
      requireValid(Number.isSafeInteger(init)&&init%cycle===0&&Array.isArray(batches)&&batches.length===groups.length);
      const times=Array.from({length:hours},(_,i)=>minute(init+i*HOUR));
      const grids=new Map(),data={};
      let receipt=init+6*HOUR;
      for(const [index,group] of groups.entries()){
        const {cells,fetched}=batches[index];
        requireValid(Number.isSafeInteger(fetched)&&fetched>=receipt&&fetched<init+24*HOUR&&
          Array.isArray(cells)&&cells.length===group.length);
        receipt=fetched;
        for(const [i,[lat,lon,ids]] of group.entries()){
          const c=cells[i],g={lat:c.latitude,lon:c.longitude};
          requireValid((c.location_id===undefined?0:c.location_id)===i&&c.utc_offset_seconds===0&&
            Number.isFinite(g.lat)&&Number.isFinite(g.lon)&&Math.abs(g.lat)<=90&&Math.abs(g.lon)<=180&&
            distance({lat,lon},g)<40&&Array.isArray(c.hourly.time)&&c.hourly.time.length===hours&&
            times.every((time,j)=>time===c.hourly.time[j]));
          for(const [field,name,unit,max] of fields){
            const values=c.hourly[field];
            requireValid(c.hourly_units[field]===unit&&Array.isArray(values)&&values.length===hours);
            for(const [j,v] of values.entries())requireValid((v===null&&name==='gust'&&j===0)||
              (Number.isFinite(v)&&v>=0&&v<=max));
            g[name]=values;
          }
          const point=g.lat+','+g.lon,values=signature(g);
          requireValid(!grids.has(point)||grids.get(point)===values);
          grids.set(point,values);
          for(const id of ids)data[id]={...g,km:Math.round(distance(byId.get(id),g)*10)/10};
        }
      }
      return {init:utc(init),fetched:utc(receipt),hours,failed:false,data};
    }
    async function download(init,signal,progress,request=fetch){
      requireValid(init===eligible(Date.now()));
      const batches=[];
      for(const group of groups){
        signal.throwIfAborted();
        progress(batches.length+1,groups.length);
        const response=await request(url(init,group),{signal,credentials:'omit',referrerPolicy:'no-referrer',
          redirect:'error',mode:'cors',cache:'no-store'});
        requireValid(response.ok);
        const body=await response.json();
        signal.throwIfAborted();
        batches.push({fetched:Date.now(),cells:Array.isArray(body)?body:[body]});
      }
      const packet={init,batches};
      validate(packet);
      return packet;
    }
    return {validate,download,binding:JSON.stringify(points)};
  }

  function open(sites,points,file,prior,storage=()=>localStorage){
    const {validate,download,binding}=prepare(sites,points);
    let state={forecast:file,previous:prior,note:''},saved={binding};
    const decoded=raw=>{
      const copy=JSON.parse(raw);
      if(copy?.binding!==binding)return null;
      const active=copy.current?validate(copy.current):null;
      const attempted=copy.failedFor;
      if(attempted!=null)requireValid(Number.isSafeInteger(attempted)&&attempted%cycle===0);
      return {copy,active};
    };
    const start=f=>Date.parse(f?.init)||0;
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
      if(copy.failedFor>start(forecast)){
        if(forecast)forecast={...forecast,failed:true};
        note='Download failed. No forecast was replaced. Check your connection and try again.';
      }
      if(previous&&(start(previous)!==start(forecast)-cycle||previous.failed||
          !(Date.parse(previous.fetched)<Date.parse(forecast.fetched))))previous=null;
      state={forecast,previous,note};
    }
    try{
      const record=decoded(storage().getItem(key));
      if(record)apply(record);
    }catch{state.note='Browser weather unavailable. Using the file.'}
    function finish(init,packet){
      // A different tab may already have finished the update.
      let other;
      try{other=decoded(storage().getItem(key))}catch{}
      if(other&&start(other.active)>=init){
        apply(other);
        if(packet&&start(other.active)===init&&!same(other.active,validate(packet))){
          state.forecast={...state.forecast,conflict:true};
          state.note='Two downloads disagree. Wait for the next run.';
          saved={...saved,conflictFor:init};
          try{storage().setItem(key,JSON.stringify(saved))}catch{}
        }
        return;
      }
      if(other&&start(other.active)>start(state.forecast))apply(other);
      if(init<=start(state.forecast))return;
      const copy=packet?{binding,current:packet}:{...saved,failedFor:init};
      if(packet&&saved.current?.init===init-cycle&&!state.forecast?.conflict)copy.previous=saved.current;
      if(packet&&state.forecast?.conflict)copy.conflictFor=start(state.forecast);
      apply(decoded(JSON.stringify(copy)));
      try{storage().setItem(key,JSON.stringify(copy))}
      catch{
        delete copy.previous;
        try{storage().setItem(key,JSON.stringify(copy))}
        catch{
          state.note=packet?'Wind updated for this tab only. Reopening may restore older weather.':
            'Download failed. This browser could not save the warning.';
        }
      }
    }
    return {get state(){return state},async update(signal,progress,request){
      const init=eligible(Date.now());
      if(!(init>start(state.forecast)))return;
      let packet;
      try{packet=await download(init,signal,progress,request)}
      catch{if(signal.aborted&&signal.reason!=='timeout')return}
      if(!signal.aborted||signal.reason==='timeout')finish(init,packet);
    }};
  }
  return {key,eligible,prepare,open,same};
})(typeof module!=='undefined'?require('./planner.js'):Planner);
if(typeof module!=='undefined')module.exports=BrowserWeather;
