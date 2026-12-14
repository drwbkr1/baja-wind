// Hourly values arrive in UTC and km/h. Make calendar and display choices locally.
const Wind = (() => {
  const HOUR = 3600000;
  const zones = {BC:'America/Tijuana', BCS:'America/Mazatlan'};
  const compass = 'N NNE NE ENE E ESE SE SSE S SSW SW WSW W WNW NW NNW'.split(' ');
  const fmt = Object.fromEntries(Object.entries(zones).map(([s,timeZone]) => [s,
    new Intl.DateTimeFormat('en-US',{timeZone,month:'short',day:'numeric',year:'numeric',
      weekday:'short',hour:'numeric',hourCycle:'h23',timeZoneName:'shortOffset'})]));
  const mph = x => x == null ? null : x / 1.609344;
  const num = x => x == null ? '—' : Math.round(x);
  const direction = deg => deg == null ? '—' : compass[Math.round(deg/22.5)%16];
  const time = h => (h%12||12)+(h<12?' AM':' PM');
  function local(ms,state) {
    const p=Object.fromEntries(fmt[state].formatToParts(ms).map(part=>[part.type,part.value]));
    return {date:p.month+' '+p.day+', '+p.year,weekday:p.weekday,day:p.day,month:p.month,
      hour:Number(p.hour),offset:p.timeZoneName};
  }
  function summary(hours) {
    const speed=hours.map(h=>h.speed).filter(Number.isFinite);
    const gust=hours.map(h=>h.gust).filter(Number.isFinite);
    return {mean:speed.length ? speed.reduce((a,b)=>a+b)/speed.length : null,
      peak:gust.length ? Math.max(...gust) : null};
  }
  function build(fc,sites,clock=Date.now()) {
    if(!fc)return {bySite:{},message:'No saved forecast',warning:true};
    const init=Date.parse(fc.init), fetched=Date.parse(fc.fetched);
    const badClock=clock<fetched-300000;
    const age=(clock-init)/HOUR;
    const stale=age>=24||badClock;
    const anchor=stale?fetched:Math.max(clock,fetched);
    const first=Math.floor((anchor-init)/HOUR);
    const bySite={}, dates={}, groups=new Map();
    const times=Array.from({length:fc.hours-first},(_,i)=>init+(i+first)*HOUR);
    for(const s of sites) {
      const g=fc.data[s.id];
      if(!g)continue;
      const key=g.lat+','+g.lon;
      if(!groups.has(key))groups.set(key,[]);
      groups.get(key).push(s.name);
      if(!dates[s.state])dates[s.state]=times.map(ms=>local(ms,s.state));
      const days=[];
      dates[s.state].forEach((stamp,i)=>{
        const lead=first+i;
        if(stamp.date!==days.at(-1)?.date)days.push({...stamp,hours:[]});
        days.at(-1).hours.push({...stamp,lead,speed:mph(g.speed[lead]),gust:mph(g.gust[lead]),
          direction:g.direction[lead],utc:times[i]});
      });
      days.length=Math.min(days.length,8);
      for(const [i,d] of days.entries()){
        // The remainder of the current day may contain no more daylight hours.
        const period=i===0?d.hours:d.hours.filter(h=>h.hour>=9&&h.hour<17);
        Object.assign(d,summary(period));
      }
      bySite[s.id]={days,km:g.km,shares:groups.get(key)};
    }
    const reason=badClock?'Check device time':age>=fc.hours?'Expired forecast':stale?'Old forecast':
      fc.failed?'Refresh failed':'';
    const message=(reason?reason+' · ':'')+'IFS 9 km · '+fc.init.slice(0,10)+' · '+fc.init.slice(11,16)+' UTC';
    return {bySite,message,warning:!!reason,stale,fetched,init};
  }

  function scale(hours) {
    const top=Math.max(10,Math.ceil(Math.max(...hours.flatMap(h=>[h.speed,h.gust]))/10)*10);
    const x=i=>30+355*(hours.length===1 ? .5 : i/(hours.length-1));
    const y=v=>117-v*105/top;
    return {top,x,y};
  }
  function chart(hours,{top,x,y}) {
    const path=k=>hours.map((h,i)=>(i?'L':'M')+x(i).toFixed(1)+' '+y(h[k]).toFixed(1)).join(' ');
    let content='';
    for(const v of [0,top/2,top]){
      content+='<text x="20" y="'+(y(v)+4)+'" text-anchor="end">'+v+'</text><path d="M30 '+y(v)+' H385" stroke="#d9e1df"/>';
    }
    const day=hours.map((h,i)=>h.hour>=9&&h.hour<17?i:-1).filter(i=>i>=0);
    if(day.length)content+='<rect x="'+(x(day[0])-5)+'" y="8" width="'+(x(day.at(-1))-x(day[0])+10)+'" height="109" fill="#d4e7d9" opacity=".55"/>';
    if(hours.length>1){
      content+='<path d="'+path('speed')+' L385 117 L30 117Z" fill="#08736b" opacity=".12"/>';
      content+='<path d="'+path('gust')+'" stroke="#b4532c" stroke-dasharray="5 3" stroke-width="2.1" fill="none"/>';
      content+='<path d="'+path('speed')+'" stroke="#0c7166" stroke-width="2.5" fill="none"/>';
    }
    const ticks=new Set([0,Math.round((hours.length-1)*.25),Math.round((hours.length-1)*.5),
      Math.round((hours.length-1)*.75),hours.length-1]);
    for(const i of ticks)content+='<text text-anchor="middle" x="'+x(i)+'" y="137">'+time(hours[i].hour)+'</text>';
    content+='<g id="cursor"></g>';
    return '<svg class="plot" viewBox="0 0 414 145" role="img" aria-label="Hourly wind and gusts in mph. Daytime highlighted.">'+content+'</svg>';
  }

  function show(panel,model,site,offset,onDay) {
    const fc=model.bySite[site.id];
    if(!fc){panel.textContent='No wind forecast saved for this location.';return}
    const days=fc.days, day=days[offset];
    if(!day){panel.textContent='No outlook available for that day.';return}
    const today=days[0], hours=day.hours, axes=scale(hours);
    const offsets=[...new Set(hours.map(h=>h.offset))].join(' → ');
    const cards=days.slice(1).map((d,i)=>
      '<button data-day="'+(i+1)+'" aria-pressed="'+(offset===i+1)+'" aria-label="'+d.date+', mean '+num(d.mean)+' mph, gust '+num(d.peak)+' mph">'+
      '<span>'+d.weekday+'</span><small>'+d.day+'</small><b>'+num(d.mean)+'</b><em>'+num(d.peak)+'</em></button>').join('');
    const prior=model.stale?'Saved remainder':'Rest of today';
    panel.innerHTML='<div class="forecast-title"><strong>Seven-day wind</strong><span>mph · '+offsets+'</span></div>'+
      '<button class="today" data-day="0" aria-pressed="'+(offset===0)+'">'+prior+' · '+today.month+' '+today.day+
      '<b>'+num(today.mean)+' mph &nbsp;·&nbsp; gust '+num(today.peak)+'</b></button>'+
      '<div class="forecast-key"><span>Daytime mean</span><span>Peak gust</span><small>9 AM – 5 PM</small></div>'+
      '<div class="week">'+cards+'</div>'+
      '<div class="day-label"><strong>'+day.weekday+', '+day.month+' '+day.day+'</strong><small>Local time · '+hours.length+(hours.length===1?' hour':' hours')+'</small></div>'+
      chart(hours,axes)+'<div class="readout" aria-live="polite"></div>'+
      '<input class="scrub" type="range" min="0" max="'+(hours.length-1)+'" aria-label="Hourly wind time">'+
      '<details><summary>Hourly forecast</summary><table><thead><tr><th>Local</th><th>Wind</th><th>From</th><th>Gust</th></tr></thead><tbody>'+
      hours.map(h=>'<tr><td>'+time(h.hour)+' '+h.offset+'</td><td>'+h.speed.toFixed(1)+'</td><td>'+direction(h.direction)+' '+h.direction+'°</td><td>'+h.gust.toFixed(1)+'</td></tr>').join('')+
      '</tbody></table></details><div class="grid-info">Model point '+fc.km.toFixed(1)+' km from pin'+
      (fc.shares.length>1?' · Shared by '+fc.shares.length+' locations':'')+'</div>'+
      '<details class="method"><summary>Forecast source and limits</summary>'+
      '<p>10 m wind from <a href="https://open-meteo.com/en/docs/ecmwf-api" target="_blank" rel="noopener">ECMWF IFS via Open-Meteo</a>. Saved '+new Date(model.fetched).toISOString().slice(0,16).replace('T',' ')+' UTC.</p>'+
      '<p>Day cards use eight hourly samples from 9 AM through 4 PM. The first button covers the remaining local hours, including the current hour. Gust values cover the preceding three hours. Direction is where the wind comes from.</p>'+
      '<p>Times beyond model hour 90 include interpolation. The model uses 3-hour steps, then 6-hour steps beyond hour 144. Regional guidance may miss local shelter.</p>'+
      '<p>Modified ECMWF data · <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noopener">CC BY 4.0</a></p></details>';
    for(const b of panel.querySelectorAll('[data-day]'))b.onclick=()=>onDay(Number(b.dataset.day));
    const slider=panel.querySelector('.scrub'),plot=panel.querySelector('.plot');
    function pick(i){
      const h=hours[i], x=axes.x(i), y=axes.y;
      plot.querySelector('#cursor').innerHTML='<path stroke="#748c87" d="M'+x+' 8V117"/>'+
        '<circle cx="'+x+'" cy="'+y(h.speed)+'" r="4" fill="#08736b"/><circle cx="'+x+'" cy="'+y(h.gust)+'" r="3.5" fill="#b4532c"/>';
      const label=time(h.hour)+(offsets===h.offset?'':' '+h.offset);
      panel.querySelector('.readout').innerHTML='<strong>'+label+'</strong> <span>'+h.speed.toFixed(1)+' mph from '+direction(h.direction)+'</span> <span>Gust '+h.gust.toFixed(1)+'</span>';
      slider.value=i;slider.setAttribute('aria-valuetext',time(h.hour)+' '+h.offset);
    }
    slider.disabled=hours.length===1;
    slider.oninput=()=>pick(Number(slider.value));
    plot.onpointermove=plot.onpointerdown=e=>{
      const rect=plot.getBoundingClientRect();
      const f=((e.clientX-rect.left)/rect.width*414-30)/355;
      pick(Math.round(Math.max(0,Math.min(1,f))*(hours.length-1)));
    };
    pick(offset===0?0:Math.max(0,hours.findIndex(h=>h.hour===12)));
  }
  return {build,show,num,direction,local};
})();
if(typeof module!=='undefined')module.exports=Wind;
