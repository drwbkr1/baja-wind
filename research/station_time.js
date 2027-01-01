// Display only. Station report time, receipt time and the archive check are distinct.
const StationTime=(()=>{
  const HOUR=3600000;
  function utc(value){
    if(typeof value!=='string'||!/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/.test(value))return NaN;
    const t=Date.parse(value);
    return Number.isFinite(t)&&new Date(t).toISOString()===value.slice(0,-1)+'.000Z'?t:NaN;
  }
  function read(station,asof,now){
    const report=utc(station?.report_utc),receipt=utc(station?.receipt_utc),checked=utc(asof+'Z');
    if(!(report<=receipt&&receipt<=checked&&checked-report<=24*HOUR))
      return {label:'Time unavailable',state:'invalid'};
    if(!Number.isFinite(now)||now<checked)return {label:'Check device clock',state:'clock'};
    const hours=Math.floor((now-report)/HOUR);
    const label=hours?hours+' h old':'<1 h old';
    return {report,receipt,checked,label,state:hours>=24?'archived':'recent'};
  }
  // Compare observation times before rounding. Keep seconds around the five-minute
  // research screen and show the nearest minute for longer gaps.
  function interval(reports){
    if(reports.length!==2||reports.some(r=>!Number.isFinite(r?.report)))return '';
    const seconds=Math.abs(reports[0].report-reports[1].report)/1000;
    if(seconds===0)return 'same time';
    if(seconds<360){
      const m=Math.floor(seconds/60),s=seconds%60;
      return [m?m+' min':'',s?s+' s':''].filter(Boolean).join(' ')+' apart';
    }
    const minutes=Math.round(seconds/60),h=Math.floor(minutes/60),m=minutes%60;
    return [h?h+' h':'',m?m+' min':''].filter(Boolean).join(' ')+' apart';
  }
  function summary(stations,asof,now){
    const records=Object.values(stations).map(s=>read(s,asof,now));
    const archived=records.filter(r=>r.state==='archived').length;
    if(!records.length)return '';
    if(records.some(r=>r.state==='clock'))return 'Check device clock';
    if(records.some(r=>r.state==='invalid'))return 'Some report times unavailable';
    if(archived===records.length)return 'All reports archived';
    return archived?archived+' of '+records.length+' reports archived':'Reports under 24 h old';
  }
  // The nearest station remains the meter and map reference. Offer one other
  // coastal location only when it adds coverage on one of the two clocks.
  function alternative(site,stations,asof,now,distance){
    const key=site?.nearest_recent,first=stations?.[key];
    const flags=first?.siting,report=read(first,asof,now);
    if(!Array.isArray(flags)||!flags.length||report.report===undefined)return null;
    const pass=f=>Array.isArray(f)&&f.length===1&&f[0]==='pass';
    const warned=flags.every(f=>['island','offshore','inland','water_edge','elevation','mismatch'].includes(f));
    if(!warned&&!pass(flags))return null;
    const fresh=r=>now-r.report<=6*HOUR;
    if(!warned&&fresh(report))return null;
    const mayUseOlder=warned||report.state==='archived';
    let best=null;
    for(const id of Object.keys(stations).sort()){
      const s=stations[id];
      if(id===key||!pass(s?.siting)||typeof s.name!=='string'||!s.name.trim()||
         !['SMN','SEMAR','IEM'].includes(s.agency))continue;
      const r=read(s,asof,now);
      if(r.state!=='recent'||(!mayUseOlder&&!fresh(r)))continue;
      const km=distance(site,s);
      if(!Number.isFinite(km)||km<0||km>50)continue;
      if(!best||(fresh(r)&&!fresh(best.time))||(fresh(r)===fresh(best.time)&&km<best.km))
        best={id,km,time:r};
    }
    return best;
  }
  return {read,summary,interval,alternative};
})();
if(typeof module!=='undefined')module.exports=StationTime;
