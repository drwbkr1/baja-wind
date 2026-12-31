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
  const decimal = x => Number.isFinite(x) ? x.toFixed(1) : '—';
  const sector = deg => Math.round(deg/22.5)%16;
  const direction = deg => deg == null ? '—' : compass[sector(deg)];
  const time = h => (h%12||12)+(h<12?' AM':' PM');
  const isDay = h => h.hour>=9 && h.hour<17;
  const defaults = Object.freeze({wind:5, gust:15, daytime:75});
  const comfortCutoff = 80;
  // A displayed 80 must agree with the count of hours at or above the cutoff.
  const hourLabel = value => value!=null && value<comfortCutoff && num(value)===comfortCutoff
    ? '&lt;'+comfortCutoff : num(value);
  function settings(profile) {
    const read=(key,min,max,step=1)=>{
      const value=profile?.[key];
      return Number.isInteger(value)&&value>=min&&value<=max&&value%step===0 ? value : defaults[key];
    };
    return {wind:read('wind',2,12),gust:read('gust',10,30),daytime:read('daytime',50,90,5)};
  }
  // Scores express preferences. Only round for display, after aggregating.
  function scoreHour(h,p=defaults) {
    if(![h.speed,h.gust].every(v=>Number.isFinite(v)&&v>=0))return null;
    const windLoss=Math.min(75,5*Math.max(0,h.speed-p.wind));
    const gustLoss=Math.min(25,Math.max(0,h.gust-p.gust));
    return 100-windLoss-gustLoss;
  }
  // Use the earlier stretch when two runs of comfortable hours tie.
  function longestStretch(slots) {
    let longest=null,start,previous;
    for(const hour of slots){
      if(hour!==previous+1)start=hour;
      previous=hour;
      if(!longest||hour+1-start>longest.end-longest.start)longest={start,end:hour+1};
    }
    return longest;
  }
  // Whole-hour starts, with both endpoints inclusive. Never bridge a gap
  // or use the final slot as a start without a second hour.
  function twoHourStarts(slots){
    const groups=[];
    for(let i=1;i<slots.length;i++){
      const h=slots[i-1];
      if(slots[i]!==h+1)continue;
      const prior=groups.at(-1);
      if(prior&&prior.last+1===h)prior.last=h;
      else groups.push({first:h,last:h});
    }
    return groups;
  }
  function stretches(day) {
    const slots=day.filter(h=>h.score>=comfortCutoff).map(h=>h.hour);
    return {comfortable:slots.length,longest:longestStretch(slots)};
  }
  function comfort(hours,partial,p) {
    const result={daytime:null,general:null,other:null,comfortable:null,longest:null};
    if(partial)return result;
    const day=hours.filter(isDay),other=hours.filter(h=>!isDay(h));
    const mean=xs=>xs.every(h=>Number.isFinite(h.score)) ?
      xs.reduce((sum,h)=>sum+h.score,0)/xs.length : null;
    if(day.length===8&&day.every((h,i)=>h.hour===i+9))result.daytime=mean(day);
    if(result.daytime!==null)Object.assign(result,stretches(day));
    // A local date can contain 23 or 25 hours at the BC clock change.
    const complete=hours.length>=23&&hours.length<=25&&hours[0].hour===0&&hours.at(-1).hour===23&&
      hours.every((h,i)=>i===0||h.utc-hours[i-1].utc===HOUR);
    if(complete)result.other=mean(other);
    if(result.daytime!==null&&result.other!==null){
      result.general=(p.daytime*result.daytime+(100-p.daytime)*result.other)/100;
    }
    return result;
  }
  function local(ms,state) {
    const p=Object.fromEntries(fmt[state].formatToParts(ms).map(part=>[part.type,part.value]));
    return {date:p.month+' '+p.day+', '+p.year,weekday:p.weekday,day:p.day,month:p.month,
      hour:Number(p.hour),offset:p.timeZoneName};
  }
  // The other occurrence can already have rolled off the visible chart.
  function repeatedHour(h,state){
    return [-HOUR,HOUR].some(delta=>{
      const other=local(h.utc+delta,state);
      return other.date===h.date&&other.hour===h.hour;
    });
  }
  // The device can be in another time zone. Label both clocks for cross-state trips.
  function localCutoff(ms,state) {
    const states=Object.hasOwn(zones,state)?[state]:Object.keys(zones);
    const times=states.map(s=>local(ms,s));
    const label=t=>t.month+' '+t.day+' at '+time(t.hour);
    if(times.length===1)return label(times[0])+' '+state;
    if(label(times[0])===label(times[1]))return label(times[0])+' BC & BCS';
    return times.map((t,i)=>(i&&t.date===times[0].date?time(t.hour):label(t))+' '+states[i]).join(' / ');
  }
  function summary(hours) {
    const speed=hours.map(h=>h.speed).filter(Number.isFinite);
    const gust=hours.map(h=>h.gust).filter(Number.isFinite);
    return {mean:speed.length ? speed.reduce((a,b)=>a+b)/speed.length : null,
      peak:gust.length ? Math.max(...gust) : null};
  }
  // The hour underway is useful for wind, but it is no longer a whole hour outside.
  // Take the rest of the night before 9 AM. From 9 AM onward use the coming night.
  function campRemainder(model,site){
    const days=model?.bySite?.[site?.id]?.days,first=days?.[0]?.hours?.[0];
    if(!first||!Array.isArray(days)||!Object.hasOwn(zones,site.state)||model.warning||model.stale||
       !['current','due'].includes(model.status)||first.utc!==model.hour*HOUR)return null;
    const early=first.hour<9,daytime=[],night=[];
    let expected=first.utc,done=false,peak;
    // Check continuity in UTC, including both occurrences of a repeated local hour.
    for(const [index,day] of days.slice(0,early?1:2).entries()){
      if(!Array.isArray(day?.hours))return null;
      for(const h of day.hours){
        if(h?.utc!==expected)return null;
        const clock=local(h.utc,site.state);
        if(clock.hour!==h.hour||clock.date!==h.date||clock.date!==day.date||
           clock.offset!==h.offset)return null;
        if(!Number.isFinite(h.score)||h.score!==scoreHour(h,model.prefs))return null;
        if(!index&&isDay(h)&&h.utc>first.utc)daytime.push(h);
        // Compare forecast labels after 5 PM through 9 AM. The archived series
        // cannot be interpreted as exact rolling three-hour maxima.
        if(h.utc>first.utc&&((early||index===1)?h.hour<=9:h.hour>17)){
          night.push(h);
          if(!peak||h.gust>peak.gust)peak=h;
        }
        if(early?h.hour===16:index===1&&h.hour===9){
          done=true;
          break;
        }
        expected+=HOUR;
      }
    }
    // A jump needs the destination chart, which requires scores for the entire displayed date.
    if(!done||!peak||days.slice(0,peak.date===first.date?1:2).some(d=>
      d.hours.some(h=>!Number.isFinite(h?.score))))return null;
    const {comfortable,longest}=stretches(daytime);
    const start=daytime.find(h=>h.hour===longest?.start)??daytime[0];
    const peakTime=time(peak.hour)+(repeatedHour(peak,site.state)?' '+peak.offset:'');
    const peakCount=night.filter(h=>h.gust===peak.gust).length;
    return {first,daytime,comfortable,longest,start,night,peak,peakTime,peakCount};
  }

  function campLinks(info){
    if(!info)return '';
    const {first,daytime,comfortable,longest,start,peak,peakTime,peakCount}=info;
    const button=(kind,h,title,value)=>
      '<button type="button" data-camp-hour="'+kind+'" data-utc="'+h.utc+'"><span>'+title+'</span>'+
      '<b>'+value+' <span aria-hidden="true">›</span></b></button>';
    const period=isDay(first)?'Tonight':'Until 9 AM';
    const gust=button('gust',peak,period+' · Gusts to '+num(peak.gust)+' mph',peakTime+' forecast');
    let day='';
    if(start){
      const n=daytime.length;
      const label=n===1?'1 full hour left · '+(comfortable?'80+':'Below 80'):
        comfortable+' of '+n+' full hours at 80+';
      day=button('day',start,'Today · '+label,
        longest?time(longest.start)+'–'+time(longest.end):'See hours');
    }else if(first.hour===16){
      day=button('day',first,'Today · Last hour underway','Score '+hourLabel(first.score));
    }
    const note=(start&&isDay(first)?'Full hours start next hour. ':'')+
      (longest&&comfortable>longest.end-longest.start?'Longest stretch shown. ':'')+
      (isDay(first)?'Night check · 5 PM–9 AM. ':'')+
      (peakCount>1?'Showing the first of '+peakCount+' hours tied for peak gust. ':'')+
      'Gusts can arrive earlier.';
    return '<div class="camp-next">'+(first.hour<9?gust+day:day+gust)+'<small>'+note+'</small></div>';
  }
  function bindCampLinks(panel,model,site,open){
    for(const b of panel.querySelectorAll('[data-camp-hour]'))b.onclick=()=>{
      const utc=Number(b.dataset.utc);
      const offset=model.bySite[site.id].days.findIndex(d=>d.hours.some(h=>h.utc===utc));
      if(offset>=0)open(offset,utc,b);
    };
  }
  // Current camp only. Keep the current forecast hour, then the next five full local
  // days, independent of the date selector and any saved decision's original settings.
  function campWindow(model,id) {
    const days=model?.bySite?.[id]?.days.slice(0,6);
    if(!days||days.length!==6||model.warning||model.stale||!days.slice(1).every(complete))return null;
    const rows=[],spells=[];
    const first=days[0].hours[0];
    if(!first||first.utc!==Math.max(model.hour,Math.floor(model.fetched/HOUR))*HOUR)return null;
    let previous=null,isolated=false;
    for(const [offset,day] of days.entries()){
      for(const h of day.hours){
        if(h.date!==day.date||(previous!==null&&h.utc!==previous+HOUR))return null;
        previous=h.utc;
      }
      const hours=day.hours.filter(isDay);
      const start=offset?9:Math.min(17,Math.max(first.hour,9));
      if(hours.length!==17-start||hours.some((h,i)=>h.hour!==i+start||!Number.isFinite(h.score)))return null;
      if(!hours.length)continue;
      const row={offset,day,hours};
      rows.push(row);
      // A single outlying sample is visible in the row but does not start a stretch.
      for(let i=0;i<hours.length;){
        const begin=i,low=hours[i].score<comfortCutoff;
        while(i<hours.length&&(hours[i].score<comfortCutoff)===low)i++;
        if(i-begin<2){if(low)isolated=true;continue}
        const block=hours.slice(begin,i);
        const spell={offset,low,start:block[0].hour,end:block.at(-1).hour+1,...summary(block)};
        spells.push(spell);
        if(low&&!row.dip)row.dip=spell;
      }
    }
    const dip=spells.find(s=>s.low);
    const calmer=spells.find(s=>!s.low&&(!dip||s.offset>dip.offset||
      (s.offset===dip.offset&&s.start>=dip.end)));
    return {rows,dip,calmer,isolated,current:isDay(first)?first:null};
  }
  // Match outlook.eligible_run. A newer full run becomes eligible after 12 + 6 hours.
  // Eligibility alone cannot tell whether another download succeeded.
  function freshness(fc,clock) {
    const hour=Math.floor(clock/HOUR);
    if(!fc)return {hour,status:'missing',message:'No saved forecast',warning:true};
    function timestamp(s) {
      if(typeof s!=='string')return NaN;
      const t=Date.parse(s);
      // Round-trip UTC to reject impossible dates that a browser might normalize.
      return Number.isFinite(t)&&new Date(t).toISOString()===s.replace(/(\d\d:\d\d:\d\d)Z$/,'$1.000Z')?t:NaN;
    }
    const init=timestamp(fc.init),fetched=timestamp(fc.fetched);
    const next=init+18*HOUR,pause=init+24*HOUR;
    if(!Number.isFinite(init)||init%HOUR!==0||!Number.isFinite(fetched)||fetched<init||fetched>=pause||
       fc.hours!==216||!fc.data||!Object.keys(fc.data).length)
      return {hour,status:'invalid',message:'Incomplete forecast',warning:true};
    const badClock=!Number.isFinite(clock)||clock<fetched-300000;
    const age=badClock?null:Math.floor((clock-init)/HOUR);
    const status=badClock?'clock':age>=fc.hours?'expired':clock>=pause?'old':
      fc.conflict?'conflict':fc.failed?'failed':fc.newerFile>init?'superseded':clock>=next?'due':'current';
    const message={clock:'Check device time',expired:'Expired forecast',old:'Old forecast',
      conflict:'Forecasts disagree',failed:'Refresh failed',superseded:'Newer atlas opened',
      due:'Check for update',current:'IFS 9 km'}[status];
    return {hour,status,message,age,init,fetched,next,pause,warning:status!=='current'&&status!=='due',
      stale:badClock||clock>=pause};
  }
  function build(fc,sites,clock=Date.now(),profile=defaults) {
    const timing=freshness(fc,clock);
    const {init,fetched,stale}=timing;
    if(init==null)return {...timing,bySite:{}};
    const prefs=settings(profile);
    const anchor=stale?fetched:Math.max(clock,fetched);
    const first=Math.floor((anchor-init)/HOUR);
    const bySite={}, dates={}, groups=new Map();
    const times=Array.from({length:fc.hours-first},(_,i)=>init+(i+first)*HOUR);
    for(const s of sites) {
      const g=fc.data[s.id];
      if(!g||![g.speed,g.gust,g.direction].every(values=>Array.isArray(values)&&values.length===fc.hours))continue;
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
      // One extra local date can be needed across the BC/BCS midnight boundary.
      days.length=Math.min(days.length,9);
      for(const [i,d] of days.entries()){
        // The remainder of the current day may contain no more daylight hours.
        const period=i===0?d.hours:d.hours.filter(isDay);
        for(const h of d.hours)h.score=scoreHour(h,prefs);
        d.comfort=comfort(d.hours,i===0,prefs);
        Object.assign(d,summary(period));
      }
      bySite[s.id]={days:days.slice(0,8),extraDate:days[8],km:g.km,cell:key,shares:groups.get(key)};
    }
    return {...timing,bySite,prefs};
  }

  // Reference only. An old chart starts at receipt, which can be several
  // local dates before this hour. Never substitute its first or noon sample.
  function savedHour(model,site,fc,now=Date.now()){
    if(!site||!Object.hasOwn(zones,site.state)||!model?.warning||!fc||fc.conflict)return null;
    const t=freshness(fc,now);
    if(!['failed','old'].includes(t.status)||t.status!==model.status||t.hour!==model.hour||
       t.fetched!==model.fetched||t.init!==model.init||t.fetched>now||fc.newerFile>t.init)return null;
    const grid=model.bySite?.[site.id],g=fc.data[site.id];
    if(!Array.isArray(grid?.days)||!g||grid.cell!==g.lat+','+g.lon)return null;
    const utc=t.hour*HOUR,stamp=local(utc,site.state);
    const offset=grid.days.findIndex(d=>d?.date===stamp.date);
    const hours=grid.days[offset]?.hours;
    if(offset<0||offset>7||!Array.isArray(hours)||!hours.length||
       !hours.every((h,i)=>h&&h.utc===t.init+h.lead*HOUR&&(!i||h.utc===hours[i-1].utc+HOUR)&&
         Number.isFinite(h.score)&&h.score===scoreHour(h,model.prefs)&&h.speed===mph(g.speed?.[h.lead])&&
         h.gust===mph(g.gust?.[h.lead])&&Number.isFinite(h.direction)&&h.direction===g.direction?.[h.lead]))return null;
    const sample=hours.find(h=>h.utc===utc);
    if(!sample||sample.date!==stamp.date||sample.hour!==stamp.hour||sample.offset!==stamp.offset)return null;
    const repeated=repeatedHour(sample,site.state);
    return {offset,utc,age:t.age,label:stamp.month+' '+stamp.day+' · '+time(stamp.hour)+(repeated?' '+stamp.offset:'')};
  }

  const camping = s=>s.kind==='campground'||s.kind==='dispersed';
  const free = s=>['free_verified','free_reported'].includes(s.fee_status);
  const beachCamp = s=>s.shore==='beach'&&camping(s)&&s.review==='check_local';
  const freeBeach = s=>beachCamp(s)&&free(s);
  // The location list and trip planner must agree on the selected fee evidence.
  const feeFilters=Object.freeze({
    all:()=>true,beach:freeBeach,beach_all:beachCamp,free,
    free_verified:s=>s.fee_status==='free_verified',
    free_reported:s=>s.fee_status==='free_reported',
    paid:s=>s.fee_status==='paid',
    unclear:s=>['variable','unknown'].includes(s.fee_status)
  });
  // Start from the same text, region and stay filters as the map. These are
  // camping leads, so no forecast, ranking or shared-cell test belongs here.
  function beachSummary(matches,siteOnly,allFees){
    const camps=matches.filter(beachCamp);
    const pins=siteOnly?camps.filter(s=>s.precision==='site'):camps;
    const unpaid=pins.filter(free);
    const rows=allFees?pins:unpaid;
    const count=fee=>rows.filter(s=>s.fee_status===fee).length;
    return {rows,free:unpaid.length,total:pins.length,allPaid:pins.length>0&&pins.every(s=>s.fee_status==='paid'),
      listed:count('free_verified'),reported:count('free_reported'),paid:count('paid'),
      areas:rows.filter(s=>s.precision==='area').length,
      hiddenAreas:siteOnly?camps.filter(s=>s.precision==='area'&&(allFees||free(s))).length:0};
  }
  function complete(d){
    const hs=d?.hours,c=d?.comfort;
    return hs?.length>=23&&hs.length<=25&&hs[0].hour===0&&hs.at(-1).hour===23&&
      hs.every((h,i)=>Number.isFinite(h.utc)&&(!i||h.utc===hs[i-1].utc+HOUR)&&Number.isFinite(h.score))&&
      hs.filter(isDay).length===8&&[c?.daytime,c?.general,c?.comfortable,d.mean,d.peak].every(Number.isFinite);
  }
  // Match the planner's equal weight for each complete local date. Never pad
  // the seven-day outlook with the planner's cross-state extra date.
  function period(grid,day,length=1){
    if(!grid||!Number.isInteger(day)||day<0||!Number.isInteger(length)||length<1||day+length>8)return null;
    if(length===1)return grid.days[day]??null;
    if(!day)return null;
    const days=grid.days.slice(day,day+length);
    if(days.length!==length||!days.every((d,i)=>d?.date&&complete(d)&&
        (!i||d.hours[0].utc===days[i-1].hours.at(-1).utc+HOUR))||
        new Set(days.map(d=>d.date)).size!==length)return null;
    const sum=k=>days.reduce((total,d)=>total+d.comfort[k],0);
    return {days,mean:days.reduce((n,d)=>n+d.mean,0)/length,peak:Math.max(...days.map(d=>d.peak)),
      comfort:{daytime:sum('daytime')/length,general:sum('general')/length,comfortable:sum('comfortable')}};
  }
  // The map's forecast counts and the ranked cards need the same dates and scores.
  // A stay average can hide a date without even one full daytime hour at 80.
  // Inspect the exact eight local samples, including when ranking by General.
  function lowDays(model,site,start,length){
    if(!site||length<2||model?.stale||model?.warning||!['current','due'].includes(model?.status))return [];
    const grid=model.bySite[site.id],stay=period(grid,start,length);
    if(!grid?.cell||!stay?.days)return [];
    const result=[];
    for(const [i,d] of stay.days.entries()){
      const hours=d.hours.filter(isDay);
      if(hours.length!==8||hours.some((h,j)=>h.hour!==9+j||h.date!==d.date||
          h.utc!==model.init+h.lead*HOUR||h.score!==scoreHour(h,model.prefs)))return [];
      if(hours.some(h=>h.score>=comfortCutoff))continue;
      const peak=hours.reduce((best,h)=>h.gust>best.gust?h:best);
      result.push({offset:start+i,date:d.date,label:d.weekday+' '+d.day,peak});
    }
    return result;
  }
  function scoredCamps(sites,model,day,metric,length=1) {
    if(model.stale||model.warning)return {reason:'Top picks paused. '+(model.status==='clock'?
      'Check your device date and time.':model.status==='superseded'?'Use the newer atlas for picks.':
      model.init!=null?'Scores are for saved dates only.':'Browse campsite details until a forecast is available.')};
    if(!day)return {reason:'Choose a full day to compare comfort. Today has hourly scores only.'};
    if(day+length>8)return {reason:'This stay goes past the seven-day outlook. Choose an earlier start or a shorter stay.'};
    const eligible=sites.filter(s=>camping(s)&&s.review==='check_local');
    const periods=new Map();
    for(const s of eligible){
      const grid=model.bySite[s.id],p=period(grid,day,length);
      if(grid?.cell&&Number.isFinite(p?.comfort?.[metric]))periods.set(s,p);
    }
    if(!periods.size&&eligible.length&&length>1)
      return {reason:'No camp in this search has a complete forecast for the full stay. Try different dates or a shorter stay.'};
    if(!periods.size&&eligible.length)
      return {reason:'No camp in this search has a wind score for this day. Try a different date.'};
    const dates=p=>length===1?p.date:p.days.map(d=>d.date).join('|');
    if(new Set([...periods.values()].map(dates)).size>1)
      return {reason:'Local dates differ across states. Choose a single state to compare the same date.'};
    return {periods};
  }
  // Only link visible camps when the actual winds align over the chosen stay.
  // A matching rounded grade alone says nothing about a shared model point.
  function sharedCamps(site,sites,model,day,metric,length=1) {
    const {periods}=scoredCamps(sites,model,day,metric,length);
    if(!periods?.has(site))return [];
    const key=model.bySite[site.id].cell;
    const dates=s=>length===1?[periods.get(s)]:periods.get(s).days;
    const selected=dates(site);
    if(!selected.every(complete))return [];
    const fields=['utc','speed','gust','direction'];
    return [...periods.keys()].filter(s=>{
      if(s.id===site.id||model.bySite[s.id].cell!==key)return false;
      return dates(s).every((d,i)=>complete(d)&&d.hours.length===selected[i].hours.length&&
        d.hours.every((h,j)=>fields.every(k=>Number.isFinite(h[k])&&h[k]===selected[i].hours[j][k])));
    });
  }
  function shortlist(sites,model,day,metric,length=1) {
    const {periods,reason}=scoredCamps(sites,model,day,metric,length);
    if(reason)return {picks:[],reason};
    if(!periods.size)return {picks:[],reason:'No eligible camping spots in these results. Try changing a filter.'};
    const candidates=[...periods.keys()];
    const score=s=>Math.round(periods.get(s).comfort[metric]);
    // The user can change the comparison without automatically choosing a different site.
    candidates.sort((a,b)=>score(b)-score(a)||Number(freeBeach(b))-Number(freeBeach(a))||
      Number(free(b))-Number(free(a))||Number(b.precision==='site')-Number(a.precision==='site')||
      a.id.localeCompare(b.id));
    const cells=new Set(),picks=[];
    for(const s of candidates){
      const grid=model.bySite[s.id].cell;
      if(cells.has(grid))continue;
      cells.add(grid);
      picks.push(s);
      if(picks.length===3)break;
    }
    // The three numbered cards can omit another camp with the same displayed
    // score, either at a shared point or beyond the three-card limit.
    const best=score(picks[0]),groups=new Map();
    let count=0;
    for(const s of candidates){
      if(score(s)!==best)break;
      const cell=model.bySite[s.id].cell;
      if(!groups.has(cell))groups.set(cell,[]);
      groups.get(cell).push(s);
      count++;
    }
    const tie=count>1?{score:best,count,points:[...groups.values()]}:null;
    return {picks,reason:'',tie};
  }

  function scale(hours) {
    const top=Math.max(10,Math.ceil(Math.max(...hours.flatMap(h=>[h.speed,h.gust]))/10)*10);
    const x=i=>30+355*(hours.length===1 ? .5 : i/(hours.length-1));
    const y=v=>117-v*105/top;
    return {top,x,y};
  }
  // The IFS schedule uses elapsed UTC hours from initialization, even across
  // a change of local date, UTC offset, or the time the file was downloaded.
  function modelStep(lead){
    if(!Number.isInteger(lead)||lead<0)return null;
    const hours=lead<=90?1:lead<=144?3:6;
    return {hours,between:lead%hours!==0};
  }
  const coarseDay=hours=>hours.some(h=>modelStep(h.lead)?.hours>1);
  function stepNote(lead){
    const step=modelStep(lead);
    if(!step)return '';
    if(step.hours===1)return 'Hourly model step';
    return step.between?'Interpolated between '+step.hours+'-hour model steps':step.hours+'-hour model step';
  }
  function chart(hours,{top,x,y}) {
    const path=k=>hours.map((h,i)=>(i?'L':'M')+x(i).toFixed(1)+' '+y(h[k]).toFixed(1)).join(' ');
    let content='';
    for(const v of [0,top/2,top]){
      content+='<text x="20" y="'+(y(v)+4)+'" text-anchor="end">'+v+'</text><path d="M30 '+y(v)+' H385" stroke="#d9e1df"/>';
    }
    const day=hours.map((h,i)=>isDay(h)?i:-1).filter(i=>i>=0);
    if(day.length)content+='<rect x="'+(x(day[0])-5)+'" y="8" width="'+(x(day.at(-1))-x(day[0])+10)+'" height="109" fill="#d4e7d9" opacity=".55"/>';
    if(hours.length>1){
      content+='<path d="'+path('speed')+' L385 117 L30 117Z" fill="#08736b" opacity=".12"/>';
      content+='<path d="'+path('gust')+'" stroke="#b4532c" stroke-dasharray="5 3" stroke-width="2.1" fill="none"/>';
      content+='<path d="'+path('speed')+'" stroke="#0c7166" stroke-width="2.5" fill="none"/>';
      if(coarseDay(hours))hours.forEach((h,i)=>{
        if(modelStep(h.lead)?.between!==false)return;
        for(const [k,color] of [['speed','#0c7166'],['gust','#b4532c']])
          content+='<circle class="step-dot" cx="'+x(i)+'" cy="'+y(h[k])+'" r="2.6" stroke="'+color+'" stroke-width="1.6" fill="#fff"/>';
      });
    }
    const ticks=new Set([0,Math.round((hours.length-1)*.25),Math.round((hours.length-1)*.5),
      Math.round((hours.length-1)*.75),hours.length-1]);
    for(const i of ticks)content+='<text text-anchor="middle" x="'+x(i)+'" y="137">'+time(hours[i].hour)+'</text>';
    content+='<g id="cursor"></g>';
    return '<svg class="plot" viewBox="0 0 414 145" role="img" aria-label="Hourly wind and gusts in mph. Daytime highlighted.">'+content+'</svg>';
  }

  // Compare the same UTC hours at a single forecast point. The earlier model
  // is evaluated as of its receipt. Both rows use the current preferences.
  function dayAgreement(model,previous,site,offset){
    const ready=m=>m&&!m.warning&&!m.stale&&['current','due'].includes(m.status)&&
      m.fetched>=m.init+6*HOUR&&m.fetched<m.init+24*HOUR;
    if(!ready(model)||!ready(previous)||model.init-previous.init!==12*HOUR||
       previous.fetched>=model.fetched||!Object.hasOwn(zones,site?.state))return null;
    const grid=model.bySite?.[site.id],prior=previous.bySite?.[site.id];
    const day=grid?.days?.[offset];
    if(!day||!prior||!grid.cell||grid.cell!==prior.cell||!Array.isArray(day.hours)||
       !Array.isArray(prior.days))return null;
    // A local midnight can put the selected seventh date in the previous run's eighth day.
    const old=[...prior.days,prior.extraDate].find(d=>d?.date===day.date);
    if(!Array.isArray(old?.hours)||!day.hours.length||
       (offset===0&&day.hours[0]?.utc!==model.hour*HOUR))return null;
    const first=offset===0?Math.max(9,day.hours[0]?.hour+1):9;
    if(!(first<=15))return null;
    const rows=[];
    for(let hour=first;hour<17;hour++){
      const latest=day.hours.find(h=>h?.hour===hour);
      const earlier=old.hours.find(h=>h?.utc===latest?.utc);
      if(!earlier||!latest||!Number.isInteger(latest.lead)||
         latest.utc!==model.init+latest.lead*HOUR||earlier.lead!==latest.lead+12||
         latest.utc<=model.hour*HOUR||earlier.hour!==hour||latest.date!==day.date||
         earlier.date!==day.date||earlier.offset!==latest.offset||
         (rows.length&&latest.utc!==rows.at(-1).utc+HOUR))return null;
      const before=scoreHour(earlier,model.prefs),now=scoreHour(latest,model.prefs);
      if(before===null||now===null||now!==latest.score||
         ![earlier,latest].every(h=>Number.isFinite(h.direction)&&h.direction>=0&&h.direction<=360))return null;
      rows.push({hour,utc:latest.utc,before,now});
    }
    const stretch=test=>{
      const span=longestStretch(rows.filter(test).map(r=>r.hour));
      return span&&span.end-span.start>=2?span:null;
    };
    const current=stretch(r=>r.now>=comfortCutoff);
    const shared=stretch(r=>Math.min(r.now,r.before)>=comfortCutoff);
    return {rows,current,shared,state:site.state,earlier:previous.init,latest:model.init};
  }

  function comparisonPanel(info,open){
    if(!info)return '';
    const {rows,current,shared,earlier,latest}=info;
    const span=s=>time(s.start)+'–'+time(s.end);
    const title=shared?span(shared)+' in both':'No shared 2h stretch';
    const label=v=>v<comfortCutoff&&num(v)===comfortCutoff?'below 80':num(v);
    const score=v=>'<b class="'+(v>=comfortCutoff?'pass':'low')+'">'+hourLabel(v)+'</b>';
    const stamp=ms=>{
      const h=local(ms,info.state);
      return h.month+' '+h.day+' at '+time(h.hour);
    };
    return '<details class="hour-match"'+(open?' open':'')+'><summary>Compare forecasts'+
      '<small>'+title+'</small></summary><div class="match-grid">'+
      '<div><b>Start</b><b>Earlier</b><b>Latest</b></div>'+
      rows.map(r=>'<button type="button" data-match="'+r.utc+'" aria-label="'+time(r.hour)+
        ', earlier score '+label(r.before)+', latest score '+label(r.now)+'. Show latest wind">'+
        '<b>'+(r.hour%12||12)+'</b>'+score(r.before)+score(r.now)+'</button>').join('')+
      '</div><p>Teal means 80 or higher. '+(shared?'Longest shared stretch shown. ':
        current?'Latest alone offers '+span(current)+'. ':'')+'Tap an hour for the latest wind.</p>'+
      '<small>Runs began '+stamp(earlier)+' and '+stamp(latest)+' local time. Both use your current settings.</small></details>';
  }

  function breakdown(day,partial) {
    const c=day.comfort;
    if(partial)return '<div class="score-note">Partial day · hourly scores only.</div>';
    const meter=(label,key)=>'<div class="measure '+key+'"><div>'+label+' <b>'+num(c[key])+'</b></div>'+
      '<div class="track"><div style="width:'+(c[key]??0)+'%"></div></div></div>';
    let stretch=c.comfortable===null?'Daytime data incomplete':c.comfortable+' of 8 daytime hours score '+comfortCutoff+'+';
    if(c.longest)stretch+='<br>Longest stretch · '+time(c.longest.start)+' – '+time(c.longest.end);
    return '<div class="score-bars" aria-label="Wind comfort out of 100">'+meter('Daytime','daytime')+meter('General','general')+'</div>'+
      '<div class="score-note"><span>'+stretch+'</span></div>';
  }
  // Fixed mph colors let the same speed look the same across sites, days and personal settings.
  const heatColors=['#c1def6','#dbeefa','#e2f4ef','#fcf2d6','#ffdfb1','#f9bb98','#f59e94'];
  function heat(value){
    return Number.isFinite(value)?heatColors[Math.max(0,Math.min(6,Math.floor(value/5)))]:null;
  }
  function hourly(hours){
    const bearing=h=>{
      const d=h.direction;
      if(!Number.isFinite(d))return '—';
      return '<span class="bearing" title="From '+direction(d)+' · '+d+'°">'+
        '<span aria-hidden="true" style="transform:rotate('+d+'deg)">↑</span>'+direction(d)+'</span>';
    };
    const wind=k=>h=>{
      const color=heat(h[k]);
      return '<td'+(color?' style="background:'+color+'"':'')+'>'+decimal(h[k])+'</td>';
    };
    const row=(title,cell)=>'<tr><th scope="row">'+title+'</th>'+hours.map(cell).join('')+'</tr>';
    const repeated=new Set(hours.map(h=>h.hour)).size<hours.length;
    return '<div class="hour-title"><strong>Hourly forecast</strong><small>Local time · mph</small></div>'+
      '<div class="hour-scroll" tabindex="0" role="region" aria-label="Scroll through hourly wind">'+
      '<table aria-label="Hourly forecast"><thead><tr><th scope="col">Local</th>'+
      hours.map((h,i)=>{
        const estimate=modelStep(h.lead)?.between;
        const label=time(h.hour)+(repeated?' '+h.offset:'');
        return '<th scope="col"><button type="button" data-hour="'+i+'"'+
          (estimate?' aria-label="'+label+', interpolated">≈':'>')+time(h.hour)+
          (repeated?'<br>'+h.offset:'')+'</button></th>';
      }).join('')+'</tr></thead><tbody>'+
      row('Score',h=>'<td><b>'+hourLabel(h.score)+'</b></td>')+
      row('From',h=>'<td>'+bearing(h)+'</td>')+row('Wind',wind('speed'))+row('Gust',wind('gust'))+
      '</tbody></table></div><div class="heat-key"><small>'+(coarseDay(hours)?'≈ Interpolated. ':'')+'Arrows point toward the wind source.</small>'+
      '<span>0 '+heatColors.map(c=>'<i style="background:'+c+'"></i>').join('')+' 30+ mph</span></div>';
  }
  function waterSide(a,b){
    return a>=.75&&b<=.25?1:b>=.75&&a<=.25?-1:0;
  }
  function waterContrast(a,b){
    return ['model point','','pin'][waterSide(a,b)+1];
  }
  function upwind(model,site,pair,h,other) {
    const fc=model.bySite[site.id];
    if(!fc||model.stale||model.warning||!pair||pair.pin?.point?.[0]!==site.lat||
       pair.pin?.point?.[1]!==site.lon||pair.cell?.point?.join(',')!==fc.cell||
       !Number.isFinite(h.speed)||h.speed<=0||!Number.isFinite(h.direction)||h.direction<0||h.direction>360)return null;
    const i=sector(h.direction);
    const rays=[pair.pin.rays?.[i],pair.cell.rays?.[i]];
    if(!rays.every(ray=>typeof ray==='string'&&/^[0-3]{40}$/.test(ray)))return null;
    const water=rays.map(ray=>[...ray].reduce((a,n)=>a+Number(n),0)/120);
    const more=waterContrast(...water);
    const counts=[other?.pinCounts?.[i],other?.cellCounts?.[i]];
    const local=counts.every(n=>Number.isInteger(n)&&n>=0&&n<=120)?counts.map(n=>n/120):null;
    return {from:compass[i],rays,water,more,local,changed:!!local&&more!==waterContrast(...local)};
  }
  // Hold both locations fixed. Check the adjacent sector centers on both maps.
  function directionCheck(model,site,pair,h,other) {
    if(pair?.pin?.land!==true||other?.localLand!==true)return null;
    const center=upwind(model,site,pair,h,other);
    if(!center?.local||!center.more||center.changed)return null;
    const index=sector(h.direction);
    const samples=[-1,0,1].map(d=>d===0?center:
      upwind(model,site,pair,{...h,direction:((index+d+16)%16)*22.5},other));
    if(samples.some(s=>!s?.local))return null;
    return {holds:samples.every(s=>!s.changed&&s.more===center.more),
      directions:samples.map(s=>({from:s.from,more:s.changed?null:s.more}))};
  }
  function directionPanel(check){
    if(!check)return '';
    const text=more=>more===null?'Maps differ':!more?'No clear gap':more==='pin'?'Camp pin':'Model point';
    return '<div class="shore-turn"><strong>Where is there more water upwind?</strong>'+
      '<div class="shore-angles">'+check.directions.map(({from,more},i)=>
        '<span><b>'+from+(i===1?' · forecast':'')+'</b>'+text(more)+'</span>').join('')+'</div>'+
      (check.holds?'Both maps show the same contrast in all three directions.':
        'The contrast changes with a one-step turn on the compass.')+
      ' The two sides are examples. Wind can turn farther.</div>';
  }
  // Compare the two pins, never the pin with its model point. Only count a
  // 10 km contrast when both shorelines agree on which side has more water.
  function peerProfile(a,b,model,day,length,layers){
    if(!sharedCamps(a,[a,b],model,day,'daytime',length).includes(b))return null;
    const pins=[a,b],pairs=pins.map(s=>layers.upwind?.[s.id]),local=pins.map(s=>layers.upwindPair?.[s.id]);
    if(pairs.some((p,i)=>p?.pin?.land!==true||local[i]?.localLand!==true))return null;
    const hours=model.bySite[a.id].days.slice(day,day+length).flatMap((d,i)=>
      d.hours.filter(isDay).map(h=>({h,offset:day+i})));
    const cache=new Map(),contrasts=[];
    function look(k,h){
      if(cache.has(k))return cache.get(k);
      const wind={...h,direction:k*22.5};
      const samples=pins.map((s,i)=>upwind(model,s,pairs[i],wind,local[i]));
      if(samples.some(sample=>!sample?.local))return null;
      const near=samples.map(s=>[...s.rays[0].slice(0,4)].reduce((n,x)=>n+Number(x),0)/12);
      const full=samples.map(s=>s.water[0]),other=samples.map(s=>s.local[0]);
      const view={from:compass[k],near,full,other,first:waterSide(...near),
        both:waterSide(...full)===waterSide(...other)?waterSide(...full):null};
      cache.set(k,view);
      return view;
    }
    const stats={total:hours.length,used:0,first:0,both:0,disagree:0,between:0};
    for(const {h,offset} of hours){
      if(h.speed===0)continue;
      if(!Number.isFinite(h.speed)||h.speed<0||!Number.isFinite(h.direction)||h.direction<0||h.direction>360)return null;
      const k=sector(h.direction),view=look(k,h);
      if(!view)return null;
      const between=!!modelStep(h.lead)?.between;
      stats.used++;
      if(between)stats.between++;
      if(view.both===null)stats.disagree++;
      for(const key of ['first','both']){
        if(!view[key])continue;
        stats[key]++;
        const adj=[look((k+15)%16,h),look((k+1)%16,h)];
        const turns=adj.every(Boolean)?adj.map(t=>({from:t.from,side:t[key]})):null;
        contrasts.push({offset,utc:h.utc,hour:h.hour,between,from:view.from,km:key==='first'?1:10,
          side:view[key],water:key==='first'?view.near:view.full,osm:key==='first'?null:view.other,turns});
      }
    }
    return stats.used?{stats,contrasts}:null;
  }
  function peerShore(...args){
    return peerProfile(...args)?.stats??null;
  }
  function showUpwind(box,model,site,pair,h,label,other) {
    if(box.dataset.at===String(h.utc))return;
    box.dataset.at=h.utc;
    const sample=upwind(model,site,pair,h,other);
    const summary=box.querySelector('summary'),body=box.querySelector('div');
    if(!sample){
      summary.textContent='Upwind at '+label+' · '+(h.speed===0?'Calm':'Direction unavailable');
      body.textContent='Select another hour to compare the shoreline along the forecast wind direction.';
      return;
    }
    const {from,rays,water,more,local,changed}=sample;
    const check=directionCheck(model,site,pair,h,other);
    const disagree=local&&pair.pin.land!==other.localLand;
    const hint=disagree?'Shorelines disagree':!pair.pin.land?'Check pin location':
      changed?'Depends on shoreline':check&&!check.holds?'Varies by direction':more?'More water at '+more:'';
    summary.textContent='Upwind at '+label+' · '+from+(hint?' · '+hint:'');
    const strip=(name,i)=>'<span>'+name+'</span><span class="shore-strip" aria-hidden="true">'+
      [...rays[i]].map(n=>'<i class="sea-'+n+'"></i>').join('')+'</span><b>'+Math.round(100*water[i])+'%</b>';
    const note=disagree?'The maps put the pin on opposite sides of the shoreline. Check the parking spot.':
      !pair.pin.land?(local?'Both maps put the pin in water.':'This shoreline puts the pin in water.')+' Check the actual parking spot.':
      site.precision==='area'?'The pin marks an area. Conditions at the parking spot may differ.':'';
    const contrast=changed?(more&&waterContrast(...local)?'The two maps reverse which point has more water upwind.':
      'Only '+(more?'GSHHG':'OpenStreetMap')+' shows a strong contrast.'):'';
    const comparison=local?'<p class="shore-difference">OpenStreetMap gives '+Math.round(100*local[0])+
      '% water at the pin and '+Math.round(100*local[1])+'% at the model point. '+contrast+'</p>':'';
    body.innerHTML='<div class="shore-profile"><small>Looking '+from+'</small><small class="shore-range"><span>0</span><span>5</span><span>10 km</span></small><small>Water</small>'+
      strip('Camp pin',0)+strip('Model point',1)+'</div>'+
      (note?'<p><strong>'+note+'</strong></p>':'')+
      comparison+directionPanel(check)+
      '<p>Tan is land. Deeper blue means more water. Each strip uses the GSHHG shoreline and samples three lines toward '+from+
      ' every 250 m. Percentages count ocean samples.'+(changed||check?' A strong contrast means at least 75% at one point and at most 25% at the other.':'')+'</p>'+
      '<p>The model point is '+model.bySite[site.id].km.toFixed(1)+' km from the pin. These samples cannot tell us how sheltered the camp is. Scores stay the same.</p>'+
      '<small>GSHHG 2.3.7 · Wessel and Smith · LGPL v3'+(local?' · <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">© OpenStreetMap contributors</a>':'')+'</small>';
  }
  function show(panel,model,site,offset,onDay,view='comfort',onView,focusUtc,pair,other,previous) {
    const fc=model.bySite[site.id];
    if(!fc){panel.textContent='No wind forecast saved for this location.';return}
    const days=fc.days, day=days[offset];
    if(!day){panel.textContent='No outlook available for that day.';return}
    const today=days[0], hours=day.hours;
    const axes=hours.every(h=>h.score!==null)?scale(hours):null;
    const coarse=coarseDay(hours);
    const offsets=[...new Set(hours.map(h=>h.offset))].join(' → ');
    const scores=view==='comfort';
    const cards=days.slice(1).map((d,i)=>{
      const first=num(scores?d.comfort.daytime:d.mean),second=num(scores?d.comfort.general:d.peak);
      const description=scores?'daytime '+first+', general '+second+' out of 100':'mean '+first+' mph, gust '+second+' mph';
      return '<button data-day="'+(i+1)+'" aria-pressed="'+(offset===i+1)+'" aria-label="'+d.date+', '+description+'">'+
        '<span>'+d.weekday+'</span><small>'+d.day+'</small><b>'+first+'</b><em>'+second+'</em></button>';
    }).join('');
    const prior=model.stale?'Saved hours':'Rest of today';
    const peak=summary(hours).peak;
    const expanded=panel.querySelector('.upwind')?.open;
    const match=axes&&dayAgreement(model,previous,site,offset);
    const comparing=panel.querySelector('.hour-match')?.open;
    const shoreline=axes&&pair&&!model.stale&&!model.warning&&hours.some(h=>upwind(model,site,pair,h));
    panel.innerHTML='<div class="forecast-title"><strong>Seven-day outlook</strong><div class="switch" role="group" aria-label="Week display">'+
      '<button data-view="comfort" aria-pressed="'+scores+'">Comfort</button><button data-view="wind" aria-pressed="'+!scores+'">Wind</button></div></div>'+
      '<button class="today" data-day="0" aria-pressed="'+(offset===0)+'">'+prior+' · '+today.month+' '+today.day+
      '<b>'+num(today.mean)+' mph &nbsp;·&nbsp; gust '+num(today.peak)+'</b></button>'+
      (scores?'<div class="forecast-key scores"><span>Daytime</span><span>General</span><small>0–100 · higher is calmer</small></div>':
        '<div class="forecast-key"><span>Daytime mean</span><span>Peak gust</span><small>9 AM – 5 PM · mph</small></div>')+
      '<div class="week '+(scores?'scores':'')+'">'+cards+'</div>'+
      '<div class="day-label"><strong>'+day.weekday+', '+(model.stale?day.date:day.month+' '+day.day)+'</strong><small>'+(offset?'Full day':model.stale?'Saved hours':'Remaining hours')+' · peak gust '+num(peak)+' mph</small></div>'+
      ((offset===0&&campLinks(campRemainder(model,site)))||breakdown(day,offset===0))+
      comparisonPanel(match,comparing)+
      '<div class="forecast-key"><span>Wind</span><span>Gust</span>'+
      (coarse&&axes?'<b class="step-key">○ Model step</b>':'')+
      '<small>mph · '+offsets+' · '+hours.length+(hours.length===1?' hour':' hours')+'</small></div>'+
      (axes?chart(hours,axes)+'<div class="readout" aria-live="polite"></div>'+
      '<input class="scrub" type="range" min="0" max="'+(hours.length-1)+'" aria-label="Hourly wind time">':'<p>Incomplete hourly forecast. See available hours below.</p>')+
      (shoreline?'<details class="upwind"'+(expanded?' open':'')+'><summary></summary><div></div></details>':'')+
      hourly(hours)+'<div class="grid-info">Model point '+fc.km.toFixed(1)+' km from pin'+
      (fc.shares.length>1?' · Shared by '+fc.shares.length+' locations':'')+'</div>'+
      '<details class="method"><summary>Forecast source and limits</summary>'+
      '<p>10 m wind from <a href="https://open-meteo.com/en/docs/ecmwf-api" target="_blank" rel="noopener">ECMWF IFS via Open-Meteo</a>. Saved '+new Date(model.fetched).toISOString().slice(0,16).replace('T',' ')+' UTC.</p>'+
      '<p>Daytime uses eight hourly samples from 9 AM through 4 PM. General also includes the other hours of the same date. The first button starts at the '+(model.stale?'hour the forecast was saved':'current local hour')+'. Each gust time identifies a forecast sample. The exact interval is uncertain. Direction is where the wind comes from.</p>'+
      '<p>From the start of the model run, IFS gives hourly steps through hour 90, then 3-hour steps through hour 144 and 6-hour steps after that. Open-Meteo estimates the hours between steps. Treat the start and end of a calm stretch as approximate. Regional guidance may miss local shelter.</p>'+
      '<p>Modified ECMWF data · <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noopener">CC BY 4.0</a></p></details>';
    bindCampLinks(panel,model,site,(d,utc)=>{
      onDay(d,utc);
      panel.querySelector('.scrub')?.focus({preventScroll:true});
      panel.querySelector('.readout')?.scrollIntoView({block:'nearest'});
    });
    for(const b of panel.querySelectorAll('[data-day]'))b.onclick=()=>onDay(Number(b.dataset.day));
    for(const b of panel.querySelectorAll('[data-view]'))b.onclick=()=>onView(b.dataset.view);
    if(!axes){
      for(const b of panel.querySelectorAll('[data-hour]'))b.disabled=true;
      return;
    }
    const slider=panel.querySelector('.scrub'),plot=panel.querySelector('.plot');
    const box=panel.querySelector('.upwind');
    const comparisons=panel.querySelectorAll('[data-match]');
    for(const button of comparisons)button.onclick=()=>{
      const i=hours.findIndex(h=>h.utc===Number(button.dataset.match));
      if(i>=0)pick(i);
    };
    const scroller=panel.querySelector('.hour-scroll'),table=scroller.querySelector('table');
    table.onclick=e=>{
      const cell=e.target.closest('th,td');
      if(cell?.cellIndex>0)pick(cell.cellIndex-1);
    };
    function pick(i){
      const column=table.rows[0].cells[i+1];
      for(const row of table.rows){
        row.querySelector('.chosen')?.classList.remove('chosen');
        row.cells[i+1].classList.add('chosen');
      }
      const left=column.offsetLeft-table.rows[0].cells[0].offsetWidth,right=column.offsetLeft+column.offsetWidth;
      if(left<scroller.scrollLeft||right>scroller.scrollLeft+scroller.clientWidth)
        scroller.scrollLeft=column.offsetLeft-(scroller.clientWidth-column.offsetWidth)/2;
      const h=hours[i], x=axes.x(i), y=axes.y;
      for(const button of comparisons)button.setAttribute('aria-pressed',String(Number(button.dataset.match)===h.utc));
      plot.querySelector('#cursor').innerHTML='<path stroke="#748c87" d="M'+x+' 8V117"/>'+
        '<circle cx="'+x+'" cy="'+y(h.speed)+'" r="4" fill="#08736b"/><circle cx="'+x+'" cy="'+y(h.gust)+'" r="3.5" fill="#b4532c"/>';
      const label=time(h.hour)+(offsets!==h.offset||repeatedHour(h,site.state)?' '+h.offset:'');
      const note=coarse?stepNote(h.lead):'';
      const saved=model.warning?'Reference only · '+h.date+
        (Number.isFinite(model.age)?' · Run '+model.age+' h old':' · '+model.message):'';
      panel.querySelector('.readout').innerHTML=(saved?'<small class="saved-label">'+saved+'</small>':'')+
        '<strong>'+label+'</strong> <span>'+decimal(h.speed)+' mph from '+direction(h.direction)+'</span> <span>Gust '+decimal(h.gust)+'</span> <b>Score '+hourLabel(h.score)+'</b>'+
        (note?'<small class="step-note">'+note+'</small>':'');
      if(box)showUpwind(box,model,site,pair,h,label,other);
      slider.value=i;slider.setAttribute('aria-valuetext',(saved?saved+', ':'')+time(h.hour)+' '+h.offset+(note?', '+note:''));
    }
    slider.disabled=hours.length===1;
    slider.oninput=()=>pick(Number(slider.value));
    plot.onpointermove=plot.onpointerdown=e=>{
      const rect=plot.getBoundingClientRect();
      const f=((e.clientX-rect.left)/rect.width*414-30)/355;
      pick(Math.round(Math.max(0,Math.min(1,f))*(hours.length-1)));
    };
    const target=hours.findIndex(h=>h.utc===focusUtc);
    pick(target>=0?target:offset===0?0:Math.max(0,hours.findIndex(h=>h.hour===12)));
  }
  return {freshness,build,savedHour,show,upwind,directionCheck,num,direction,local,localCutoff,defaults,settings,scoreHour,comfort,comfortCutoff,stretches,longestStretch,twoHourStarts,hourLabel,
    heat,hourly,modelStep,dayAgreement,campWindow,campRemainder,campLinks,bindCampLinks,camping,freeBeach,feeFilters,beachSummary,complete,period,lowDays,scoredCamps,sharedCamps,peerShore,peerProfile,shortlist};
})();
if(typeof module!=='undefined')module.exports=Wind;
