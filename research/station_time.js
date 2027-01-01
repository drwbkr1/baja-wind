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
  return {read,summary,interval};
})();
if(typeof module!=='undefined')module.exports=StationTime;
