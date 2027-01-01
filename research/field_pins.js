// Private observations live in this browser, outside the published site roster.
const FieldPins=(()=>{
  const check=ok=>{if(!ok)throw Error('Check the pin details, coordinates and verification photo.')};
  const key=point=>'water:'+point.join(',');
  const fees=['Unknown','Free','Paid','Variable'];
  const setting=['Unknown','Beach','Coast','Inland'];
  const coordinate=(lat,lon)=>Number.isFinite(lat)&&Number.isFinite(lon)&&
    lat>=22.7&&lat<=32.85&&lon>=-118.7&&lon<=-109.1;
  const today=()=>{
    const t=new Date();
    return new Date(+t-t.getTimezoneOffset()*60000).toISOString().slice(0,10);
  };
  function validate(r,checkVisit=true){
    check(r&&coordinate(r.lat,r.lon)&&typeof r.id==='string');
    const text=(v,n)=>typeof v==='string'&&v.length<=n;
    const water=r.id===key([r.lon,r.lat]);
    const fields=['id','lat','lon','verification'];
    if(!water){
      check(/^camp-[a-f0-9]{32}$/.test(r.id)&&text(r.name,90)&&r.name.trim()&&
        ['BC','BCS'].includes(r.state)&&fees.includes(r.fee)&&setting.includes(r.setting)&&
        text(r.cost,80)&&text(r.access,250)&&text(r.notes,1500));
      fields.push('name','state','fee','setting','cost','access','notes');
    }
    check(Object.keys(r).every(k=>fields.includes(k)));
    const v=r.verification;
    if(water||v!==null){
      check(v&&typeof v.date==='string'&&/^\d{4}-\d\d-\d\d$/.test(v.date)&&
        Number.isFinite(Date.parse(v.date))&&new Date(v.date).toISOString().startsWith(v.date)&&
        (!checkVisit||v.date<=today())&&text(v.notes,1000)&&text(v.photo,3000000)&&
        /^data:image\/jpeg;base64,\/9j\/[A-Za-z0-9+/]+={0,2}$/.test(v.photo)&&
        Object.keys(v).every(k=>['date','notes','photo'].includes(k)));
    }
    return r;
  }
  const samePoint=(a,b)=>a.lat===b.lat&&a.lon===b.lon;
  const rounded=p=>[+p.lat.toFixed(2),+p.lon.toFixed(2),[p.id]];
  const covered=(area,pins,distance)=>pins.some(p=>distance({lon:area.point[0],lat:area.point[1]},p)<=area.radius_km);
  return {validate,fees,setting,coordinate,key,today,samePoint,rounded,covered};
})();
if(typeof module!=='undefined')module.exports=FieldPins;

const Pins=typeof document==='undefined'?null:(()=>{
  const {key,validate,coordinate,fees:pinFees,setting,today,samePoint,rounded}=FieldPins;
  const dialog=$('pinDialog'),body=$('pinBody'),cache=new Map(),records=new Map();
  const cacheKey=id=>'baja.wind.private-weather.v1.'+id;
  const list=()=>[...records.values()].filter(p=>p.id.startsWith('camp-'));
  const verified=point=>records.get(key(point))?.verification;
  let db,ready,tabOnly=false,channel,aim,active,openWind,revision=0;
  const guard=(ok,message)=>{if(!ok)throw Error(message)};
  const notice=message=>{
    $('pinNotice').textContent=[message,tabOnly?'Storage unavailable. Changes last only in this tab. Export a backup before closing.':''].filter(Boolean).join(' ');
    $('pinNotice').hidden=!$('pinNotice').textContent;
  };
  function stop(){active?.abort();active=null;openWind=null}
  function display(title,html){
    stop();revision++;
    $('pinHeading').textContent=title;
    body.innerHTML=html;
    notice('');
    if(!dialog.open)dialog.showModal();
    dialog.scrollTop=0;
  }
  const on=(id,action)=>$(id).onclick=action;
  function install(rows,reveal=false){
    // Travel across a time zone at midnight should never hide yesterday's saves.
    for(const row of rows)validate(row,false);
    const next=new Map(rows.map(r=>[r.id,r]));
    for(const p of list()){
      if(next.has(p.id)&&samePoint(p,next.get(p.id)))continue;
      cache.delete(p.id);
    }
    records.clear();
    for(const [id,r] of next)records.set(id,r);
    Places.refreshPins(reveal);
  }
  const database=()=>new Promise((resolve,reject)=>{
    const req=indexedDB.open('baja.wind.field-pins',1);
    req.onupgradeneeded=()=>req.result.createObjectStore('points',{keyPath:'id'});
    req.onsuccess=()=>resolve(req.result);
    req.onerror=()=>reject(req.error);
  });
  // Check for another tab's edits in the same read/write transaction as the update.
  function transact(changes=[]){
    const apply=rows=>{
      const table=new Map(rows.map(row=>[validate(row,false).id,row]));
      for(const [before,after] of changes){
        const id=(before||after).id;
        guard(JSON.stringify(table.get(id))===JSON.stringify(before),
          'This point changed in another tab. Reopen it before saving.');
        if(after)table.set(id,validate(after));
        else table.delete(id);
      }
      const positions=new Set();
      for(const row of table.values())if(row.id.startsWith('camp-')){
        const pos=[row.lat,row.lon].join(',');
        guard(!positions.has(pos),'There is already a private camp at this spot. Edit that pin instead.');
        positions.add(pos);
      }
      return [...table.values()];
    };
    if(tabOnly)return Promise.resolve(apply([...records.values()]));
    return new Promise((resolve,reject)=>{
      const tx=db.transaction('points',changes.length?'readwrite':'readonly');
      const store=tx.objectStore('points'),request=store.getAll();
      let rows,reason;
      request.onsuccess=()=>{
        try{
          rows=apply(request.result);
          for(const [before,after] of changes){
            if(after)store.put(after);
            else store.delete(before.id);
          }
        }catch(e){reason=e;tx.abort()}
      };
      tx.oncomplete=()=>resolve(rows);
      tx.onabort=()=>reject(reason||Error('Could not save. Check browser storage and try again.'));
    });
  }
  async function save(changes,reveal=false){
    await ready;
    const rows=await transact(changes);
    // Only clear wind for moves and deletions committed here. A peer may have new weather.
    for(const [before,after] of changes){
      if(before?.id.startsWith('camp-')&&(!after||!samePoint(before,after))&&!tabOnly){
        try{localStorage.removeItem(cacheKey(before.id))}catch{}
      }
    }
    install(rows,reveal);
    channel?.postMessage('changed');
  }
  async function init(){
    try{db=await database()}catch{tabOnly=true;return}
    const reload=async()=>{
      const rows=await transact();
      if(rows.length||records.size)install(rows);
    };
    await reload();
    if(typeof BroadcastChannel!=='undefined'){
      channel=new BroadcastChannel('baja.wind.field-pins');
      channel.onmessage=async()=>{
        try{
          await reload();
          if(!dialog.open)return;
          if(openWind){
            const {pin}=openWind;
            if(JSON.stringify(records.get(pin.id))===JSON.stringify(pin))return;
            menu();
            notice('This pin changed in another tab. Check the updated list before requesting wind.');
          }else notice('Points changed in another tab. Reopen this view for the latest details.');
        }catch{notice('Reopen the atlas to check saved points.')}
      };
    }
  }
  // Decode locally and re-encode pixels only. Strip original file metadata, including GPS.
  async function photo(file){
    guard(file&&file.size&&file.size<=30*1024*1024&&/^image\/(jpeg|png|webp|heic|heif)$/.test(file.type),
      'Choose a camera photo up to 30 MB, such as a JPEG or PNG.');
    let image;
    try{image=await createImageBitmap(file,{imageOrientation:'from-image'})}
    catch{throw Error('Could not open that photo. Try a JPEG or PNG.')}
    try{
      const scale=Math.min(1,1280/Math.max(image.width,image.height));
      const canvas=document.createElement('canvas');
      canvas.width=Math.max(1,Math.round(image.width*scale));
      canvas.height=Math.max(1,Math.round(image.height*scale));
      canvas.getContext('2d').drawImage(image,0,0,canvas.width,canvas.height);
      return canvas.toDataURL('image/jpeg',.82);
    }finally{image.close()}
  }
  function submit(task){
    const form=body.querySelector('form'),view=revision;
    form.onsubmit=async e=>{
      e.preventDefault();
      if(form.ariaBusy==='true')return;
      form.ariaBusy='true';notice('');
      try{await task(new FormData(form),e.submitter,()=>view===revision&&dialog.open)}
      catch(error){if(view===revision)notice(error.message)}
      finally{form.ariaBusy='false'}
    };
  }
  function backup(){
    const blob=new Blob([JSON.stringify({version:1,points:[...records.values()]})],{type:'application/json'});
    const a=document.createElement('a');
    a.download='private-baja-pins-'+today()+'.json';
    a.href=URL.createObjectURL(blob);a.click();
    setTimeout(()=>URL.revokeObjectURL(a.href),30000);
  }
  async function restore(file){
    if(!file)return;
    try{
      const {version,points}=JSON.parse(await file.text());
      guard(version===1&&Array.isArray(points),'Choose a private pins backup.');
      const changes=[],ids=new Set();
      for(const row of points){
        validate(row);
        guard(!ids.has(row.id),'Duplicate point in backup. No changes saved.');
        ids.add(row.id);
        if(records.has(row.id))continue;
        if(row.verification){
          const raw=atob(row.verification.photo.split(',')[1]);
          const bytes=Uint8Array.from(raw,c=>c.charCodeAt(0));
          guard(raw.endsWith('\xff\xd9'),'Invalid photo in backup.');
          row.verification.photo=await photo(new Blob([bytes],{type:'image/jpeg'}));
        }
        changes.push([undefined,row]);
      }
      if(changes.length)await save(changes,true);
      menu();notice('Restored '+changes.length+' points. Skipped '+(points.length-changes.length)+' existing records.');
    }catch(error){notice('Restore failed. '+error.message)}
  }
  function menu(){
    const camps=list(),stops=[...records.values()].filter(p=>p.id.startsWith('water:'));
    display('My pins','<div class="pin-actions"><button class="main-action" id="pinPlace">Place on map</button>'+
      '<button id="pinType">Enter coordinates</button></div>'+
      '<p>Private camps have their own wind outlook. They stay separate from the ranked list and trip planner.</p>'+
      camps.map(p=>'<button class="saved-pin" data-saved="'+p.id+'">'+esc(p.name)+
        '<small>'+(p.verification?'✓ Verified · '+p.verification.date:'Unverified')+' · '+p.fee+'</small></button>').join('')+
      (stops.length?'<h3>Verified water stops</h3>'+stops.map((r,i)=>{
        const s=Places.stopAt(r.id);
        return '<button class="saved-pin" data-stop="'+i+'">'+esc(s?.name||'Water stop')+
          '<small>✓ '+r.verification.date+' · '+r.lat+', '+r.lon+'</small></button>';
      }).join(''):'')+
      '<hr><p>Saved in this browser. Back up your exact locations, notes and photos before changing devices or clearing browser data. Forecasts download separately.</p>'+
      '<div class="pin-actions"><button id="pinExport" '+(records.size?'':'disabled')+'>Export backup</button>'+
      '<button id="pinImport">Restore missing points</button></div><input hidden id="pinFile" type="file" accept=".json">');
    on('pinPlace',()=>place());on('pinType',()=>edit());
    for(const b of body.querySelectorAll('[data-saved]'))b.onclick=()=>show(b.dataset.saved);
    for(const b of body.querySelectorAll('[data-stop]'))b.onclick=()=>{
      const r=stops[b.dataset.stop];
      water(Places.stopAt(r.id)||{name:'Water stop',point:[r.lon,r.lat]});
    };
    on('pinExport',backup);on('pinImport',()=>$('pinFile').click());
    $('pinFile').onchange=e=>restore(e.target.files[0]);
  }

  const centerPoint=()=>({lat:+(33.6-cy/61).toFixed(6),lon:+(cx/54-118.25).toFixed(6)});
  function position(){
    if(!aim)return;
    const {lat,lon}=centerPoint();
    $('pinPosition').textContent=lat+', '+lon+(coordinate(lat,lon)?'':' · Outside Baja');
    $('pinUse').disabled=!coordinate(lat,lon);
  }
  function endAim(cancel){
    if(!aim)return;
    if(cancel)[cx,cy,zoom]=aim.start;
    aim=null;
    $('pinPlacement').hidden=$('pinAim').hidden=true;
    draw();
  }
  function map(){
    for(const d of document.querySelectorAll('dialog[open]'))d.close();
    $('mapLayers').open=false;Places.clear();Places.stars(false);
    stationFocus=null;
    $('map').scrollIntoView({block:'center'});
  }
  function place(lead){
    map();
    aim={lead,start:[cx,cy,zoom]};
    if(lead){
      [cx,cy]=pt(lead.point);
      zoom=Math.min(320,210/lead.radius_km);
    }
    $('pinPlacement').hidden=$('pinAim').hidden=false;
    $('pinPlacement').querySelector('b').textContent=lead?
      'Area center only. Tap your actual spot or drag the map.':'Tap a spot or drag the map under the crosshair';
    draw();
  }
  function focus(p){
    [cx,cy]=pt([p.lon,p.lat]);
    zoom=Math.max(80,zoom);Places.reveal(p.id);draw();
  }
  const input=(name,label,value='',length=90,required=false)=>'<label>'+label+
    '<input name="'+name+'" maxlength="'+length+'" value="'+esc(value)+'" '+(required?'required':'')+'></label>';
  const select=(name,label,choices,chosen)=>'<label>'+label+'<select name="'+name+'">'+choices.map(v=>
    '<option '+(v===chosen?'selected':'')+'>'+v+'</option>').join('')+'</select></label>';
  const notes=(value,max)=>'<label>Notes<textarea name="notes" rows="3" maxlength="'+max+'">'+esc(value||'')+'</textarea></label>';
  const terms='<p class="pin-help">Wind requests send this pin’s latitude and longitude rounded to 0.01° to Open-Meteo. Names, photos and notes stay here.</p>';
  const cancel='<button type="button" id="pinBack">Cancel</button>';
  function edit(original,point=original||{},lead){
    const p=original||{};
    const axis=(k,title,min,max)=>'<label>'+title+'<input type="number" step="any" required min="'+min+
      '" max="'+max+'" name="'+k+'" value="'+(point[k]??'')+'"></label>';
    display(original?'Edit camp':'New camp pin','<form>'+
      (lead?'<p class="lead-hold">'+esc(lead.name)+' is an area. Confirm your actual coordinates before saving.</p>':'')+
      (p.verification?'<p class="lead-hold">Moving this pin removes its verification, photo and saved wind.</p>':'')+
      input('name','Name',p.name,90,true)+'<div class="pin-grid">'+
      axis('lat','Latitude',22.7,32.85)+axis('lon','Longitude',-118.7,-109.1)+'</div>'+
      '<small>Decimal degrees · West longitude is negative</small>'+
      '<div class="pin-grid">'+select('state','Local time',['Auto','BC','BCS'],p.state)+
      select('setting','Setting',setting,p.setting)+select('fee','Fee',pinFees,p.fee)+input('cost','Cost or terms',p.cost,80)+'</div>'+
      input('access','Road and overnight access',p.access,250)+notes(p.notes,1500)+terms+
      // Enter in a text field activates the first submit button. Keep that action local.
      '<div class="pin-actions"><button id="pinSave">Save offline</button>'+
      '<button class="main-action" id="pinForecast">Save &amp; get wind</button>'+cancel+'</div></form>');
    on('pinBack',()=>original?show(p.id):menu());
    submit(async(data,button,current)=>{
      const row=Object.fromEntries(data);
      row.name=row.name.trim();row.lat=Number(row.lat);row.lon=Number(row.lon);
      if(row.state==='Auto')row.state=row.lat>=28?'BC':'BCS';
      row.id=p.id||'camp-'+Array.from(crypto.getRandomValues(new Uint8Array(16)),n=>n.toString(16).padStart(2,'0')).join('');
      row.verification=samePoint(row,p)?p.verification:null;
      if(p.verification&&!row.verification&&!confirm('Move this pin and remove the photo, verification and wind?'))return;
      await save([[original,row]],true);
      if(!current())return;
      focus(row);show(row.id,button.id==='pinForecast');
    });
  }

  function controller(p){
    if(!cache.has(p.id)){
      const storage=()=>{
        guard(!tabOnly,'Temporary tab');
        return {
          getItem:()=>localStorage.getItem(cacheKey(p.id)),
          setItem:(_,data)=>{
            guard(records.has(p.id)&&samePoint(records.get(p.id),p),'Pin moved');
            localStorage.setItem(cacheKey(p.id),data);
          }
        };
      };
      cache.set(p.id,BrowserWeather.open([{...p,forecast_point:'rounded'}],[rounded(p)],null,null,storage));
    }
    return cache.get(p.id);
  }
  // A check-in uses just the camp selected in the form. Re-read it even in
  // browsers without tab notifications. Never copy the pin's notes or photo.
  async function logWeather(p){
    await ready;
    const same=r=>r&&p.id===r.id&&samePoint(p,r)&&p.state===r.state&&p.name===r.name;
    if(!tabOnly){
      const current=await new Promise((resolve,reject)=>{
        const tx=db.transaction('points','readonly');
        const get=tx.objectStore('points').get(p.id);
        tx.oncomplete=()=>resolve(get.result);
        tx.onabort=()=>reject(tx.error);
      });
      if(!same(current))return null;
    }
    if(!same(records.get(p.id)))return null;
    const engine=controller(p);
    engine.sync();
    return engine.state;
  }
  // The pick lasts only while this card is open. Never set the current camp,
  // add a private point to the catalog or send a request from these controls.
  function comparison(p){
    const panel=$('pinCompare'),result=$('pinCompareResult');
    const camp=$('pinCompareCamp'),by=$('pinSetup');
    const km=s=>Planner.distance(p,s);
    const label=s=>(km(s)<1?'<1':Math.round(km(s)))+' km';
    const options=sites.filter(Planner.eligible).sort((a,b)=>km(a)-km(b));
    for(const s of options)camp.add(new Option(label(s)+' · '+s.name,s.id));
    by.innerHTML='<option value="">Unsure</option>'+outingTimes(9);
    let previous,date;
    function write(html){
      if(previous===html)return;
      const keep=result.querySelector('.score-margin')?.open;
      result.innerHTML=html;previous=html;
      const margin=result.querySelector('.score-margin');
      if(keep&&margin)margin.open=true;
    }
    camp.onchange=()=>{by.value='';checkClock()};
    by.onchange=checkClock;
    panel.ontoggle=()=>{if(panel.open)checkClock();else write('')};
    return (model,now)=>{
      if(!panel.open)return;
      const s=findHome(camp.value),first=model?.bySite[p.id]?.days[1];
      if(date!==first?.date){by.value='';date=first?.date}
      by.disabled=!s||!!active;
      if(!s)return write('<small>Stay at this pin or drive tomorrow? Choose a camp by straight-line distance. Your saved plan stays unchanged.</small>');
      if(active)return write('<small>Checking wind…</small>');
      const r=Planner.fromPin(p,s,model,outlook,by.value?Number(by.value):undefined,now);
      const info='<small>'+esc(s.name)+' · '+esc(label(s))+' direct · '+pinLabel(s)+' · '+fees[s.fee_status][0]+
        (s.access_alert?'<span class="pick-alert">'+esc(s.access_alert)+'</span>':'')+'</small>';
      if(r.reason){by.disabled=true;return write(info+'<strong>'+esc(r.reason)+'</strong>')}
      const {rows,changeText}=outingSummary(r);
      const limit=setupLimit(r,first.month+' '+first.day);
      const when=by.value?'Setup by '+outingTime(Number(by.value)):'Setup between 9 AM and 5 PM';
      const margin=ScoreMargin.outing(p,s,outlook,r.days.map(d=>d.date),by.value?Number(by.value):undefined,r,model);
      write(info+'<strong>Forecast · '+pickDates(r)+' · '+changeText+'</strong>'+
        '<table aria-label="Comfortable hours over five days"><thead><tr><th scope="col">Daytime 80+</th>'+
        '<th scope="col">Stay here</th><th scope="col">After drive</th></tr></thead><tbody>'+rows+'</tbody></table>'+
        (limit?'<small class="setup-limit">'+limit+'</small>':'')+
        '<small>'+when+' on '+first.month+' '+first.day+' at the other camp. Counts use 9 AM–5 PM local time. '+
        'Check roads and access. Your saved plan stays unchanged.</small>'+ScoreMargin.render(margin,true));
    };
  }
  function wind(p,fetchNow){
    const engine=controller(p),button=$('pinUpdate'),panel=$('pinWind');
    const compare=comparison(p);
    let day=1,view='comfort',model,lastState,profile;
    const selected=()=>model?.bySite[p.id]?.days[day]?.hours[panel.querySelector('.scrub')?.valueAsNumber];
    function drawWind(utc){
      Wind.show(panel,model,p,day,(d,hour)=>{day=d;drawWind(hour)},view,v=>{
        view=v;drawWind(selected()?.utc);
      },utc);
    }
    function refresh(now=Date.now()){
      if(!dialog.open)return;
      if(active)return compare(null,now);
      engine.sync();
      const {forecast,note}=engine.state;
      // A pin's receipt and eligibility can differ from those of the catalog.
      if(lastState===engine.state&&profile===prefs){
        const timing=Wind.freshness(forecast,now);
        if(timing.hour===model.hour&&timing.status===model.status)return compare(model,now);
      }
      const hour=selected();
      lastState=engine.state;profile=prefs;
      model=Wind.build(forecast,[p],now,prefs);
      compare(model,now);
      const current=forecast&&Date.parse(forecast.init)>=BrowserWeather.eligible(now);
      button.textContent=current?'Latest run':forecast?'Update wind':'Get wind';
      button.disabled=!!current;
      $('pinRun').textContent=(forecast?model.message+' · '+forecast.init.slice(0,16).replace('T',' ')+' UTC'+
        (model.warning?' · Reference only':''):'No saved forecast.')+
        (note&&!note.startsWith('Wind saved')?' '+note.replace(' Using the file.',''):'');
      $('pinRun').className=forecast&&model.warning?'lead-hold':'';
      if(!forecast){panel.replaceChildren();return}
      // The same local date moves a column at midnight. UTC distinguishes repeated hours.
      if(hour)day=Math.max(0,model.bySite[p.id].days.findIndex(d=>d.date===hour.date));
      drawWind(hour?.utc);
    }
    button.onclick=async()=>{
      const request=active=new AbortController();
      $('pinRun').textContent='Checking wind…';
      compare(null,Date.now());
      button.disabled=true;
      const timer=setTimeout(()=>request.abort('timeout'),30000);
      try{await engine.update(request.signal,()=>{})}
      finally{
        clearTimeout(timer);
        if(active===request){active=null;lastState=null;refresh()}
      }
    };
    openWind={pin:p,refresh};
    refresh();
    if(fetchNow&&!button.disabled)button.click();
  }
  const status=v=>v?'<span class="pin-good">✓ Verified · '+v.date+'</span>':'<span class="lead-intro">Unverified</span>';
  const evidence=v=>v?'<p class="pin-text">'+esc(v.notes)+'</p><img class="pin-proof" alt="My verification photo" src="'+v.photo+'">':'';
  function show(id,fetchNow=false){
    const p=records.get(id);
    if(!p)return menu();
    const v=p.verification;
    display(p.name,status(v)+' · '+p.lat+', '+p.lon+' · '+p.state+
      '<p>'+p.setting+' · '+p.fee+' '+esc(p.cost)+'</p>'+
      '<div class="pin-actions"><button id="pinMap">On map</button><button id="pinEdit">Edit pin</button>'+
      '<button id="pinCheck">'+(v?'Review photo':'Verify camp')+'</button>'+
      '<button id="pinLog" aria-haspopup="dialog">Wind check-in</button></div>'+
      (p.access||p.notes?'<p class="pin-text">'+esc([p.access,p.notes].filter(Boolean).join('\n'))+'</p>':'')+
      (v?'<details><summary>Verification photo &amp; notes</summary>'+evidence(v)+'</details>':'')+
      '<hr><div class="pin-actions"><button class="main-action" id="pinUpdate">Get wind</button>'+
      '<small role="status" id="pinRun"></small></div>'+terms+
      '<details class="outing-panel" id="pinCompare"><summary>Compare five days from this pin</summary>'+
      '<div class="outing-inputs"><label>Listed camp<select id="pinCompareCamp"><option value="">Choose a camp</option></select></label>'+
      '<label>Set up by<select id="pinSetup" disabled></select></label></div>'+
      '<div id="pinCompareResult" aria-live="polite" aria-atomic="true"></div></details><div id="pinWind"></div>'+
      '<hr><div class="pin-actions"><button id="pinMenu">All pins</button><button id="pinDelete">Delete pin</button></div>');
    on('pinMap',()=>{map();focus(p)});
    on('pinLog',()=>WindCheckIn.open(p));
    on('pinMenu',menu);on('pinEdit',()=>edit(p));on('pinCheck',()=>verify(p));
    on('pinDelete',async()=>{
      if(!confirm('Delete this private pin, its saved forecast and any verification photo? Past wind check-ins stay in your log.'))return;
      try{await save([[p,null]]);menu()}catch(error){notice(error.message)}
    });
    wind(p,fetchNow);
  }
  function water(s){
    const [lon,lat]=s.point;
    verify(records.get(key(s.point))||{id:key(s.point),lat,lon},s);
  }
  function verify(p,stop){
    const v=p.verification,isWater=!!stop,previous=isWater&&!v?undefined:p;
    const name=stop?.name||p.name;
    display(name,status(v)+' · '+p.lat+', '+p.lon+
      '<p>'+(isWater?'Confirm that you saw the stop here. Water quality and availability can change.':
        'Confirm that you visited this spot. Check overnight permission separately.')+'</p>'+
      '<form>'+ (v?evidence(v):'')+
      '<label>'+(v?'Replace photo (optional)':'Photo of this spot (required)')+
      '<input type="file" name="photo" accept="image/jpeg,image/png,image/webp,image/heic,image/heif" '+(v?'':'required')+'></label>'+
      '<small>Choose or take a photo. Only a smaller copy is kept in this browser.</small>'+
      '<img hidden id="pinPreview" class="pin-proof" alt="Photo to save">'+
      '<label>Date visited<input type="date" name="date" required value="'+(v?.date||today())+'" max="'+today()+'"></label>'+
      notes(v?.notes,1000)+'<div class="pin-actions"><button class="main-action" id="pinConfirm" '+(v?'':'disabled')+'>'+
      (v?'Save changes':isWater?'Verify stop':'Verify camp')+'</button>'+cancel+
      (v&&isWater&&Places.stopAt(p.id)?'<button type="button" id="pinWaterMap">On map</button>':'')+
      (v?'<button type="button" id="pinUndo">Undo verification</button>':'')+'</div></form>');
    const file=body.querySelector('[name=photo]'),preview=$('pinPreview'),confirmButton=$('pinConfirm');
    let picture=v?.photo;
    file.onchange=async()=>{
      const selected=file.files[0];
      picture=null;preview.hidden=true;confirmButton.disabled=true;
      notice('');
      try{
        const data=selected?await photo(selected):v?.photo;
        if(selected!==file.files[0]||!data)return;
        picture=data;preview.src=data;preview.hidden=!selected;confirmButton.disabled=false;
      }catch(error){notice(error.message)}
    };
    on('pinBack',()=>isWater?dialog.close():show(p.id));
    if($('pinWaterMap'))on('pinWaterMap',()=>{map();focus(p);Places.showStop(p.id)});
    const finish=()=>{
      if(!isWater){show(p.id);return}
      dialog.close();Places.showStop(p.id);
    };
    if(v)on('pinUndo',async()=>{
      if(!confirm('Remove verification, its photo and visit notes?'))return;
      try{
        await save([[p,isWater?null:{...p,verification:null}]]);
        finish();
      }catch(error){notice(error.message)}
    });
    submit(async(data,button,current)=>{
      guard(picture&&!confirmButton.disabled,'Attach a photo before verifying.');
      const verification={date:data.get('date'),notes:data.get('notes'),photo:picture};
      await save([[previous,{...p,verification}]]);
      if(current())finish();
    });
  }
  function bind(){
    ready=init().catch(()=>{tabOnly=true;db=null});
    on('myPins',async()=>{await ready;endAim(false);menu()});
    window.addEventListener('storage',e=>{
      if(openWind&&e.key===cacheKey(openWind.pin.id))openWind.refresh();
    });
    on('pinClose',()=>dialog.close());
    dialog.onclose=()=>{stop();revision++};
    on('pinCancel',()=>endAim(true));
    on('pinUse',()=>{
      const point=centerPoint(),lead=aim.lead;
      endAim(false);edit(undefined,point,lead);
    });
    document.addEventListener('keydown',e=>{
      if(aim&&e.key==='Escape'&&!document.querySelector('dialog[open]'))endAim(true);
    });
  }
  return {bind,position,placing:()=>!!aim,list,verified,place,show,water,logWeather,
    ready:()=>ready,refresh:now=>openWind?.refresh(now)};
})();
