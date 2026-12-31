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
    const label=hours?hours+' h old':'Under 1 h old';
    return {report,receipt,checked,label,state:hours>=24?'archived':'recent'};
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
  return {read,summary};
})();
if(typeof module!=='undefined')module.exports=StationTime;
