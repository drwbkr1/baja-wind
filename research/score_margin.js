// Compare three counting conventions on one frozen set of dates and setup hours.
const ScoreMargin=((P,W)=>{
  const valid=h=>Number.isInteger(h)&&h>=9&&h<=17;
  const steps=[75,80,85];
  const HOUR=3600000;

  function series(model,camp,dates,offset){
    const grid=model.bySite?.[camp?.id];
    if(!grid?.cell||!Array.isArray(grid.days)||camp.cell&&camp.cell!==grid.cell)return null;
    const calendar=[...grid.days,grid.extraDate];
    const first=calendar.findIndex(d=>d?.date===dates[0]);
    if(first<1)return null;
    const days=[];
    for(const [i,date] of dates.entries()){
      const d=calendar[first+i];
      if(!date||d?.date!==date||!W.complete(d)||
         i&&d.hours[0].utc!==calendar[first+i-1].hours.at(-1).utc+HOUR)return null;
      const daylight=d.hours.filter(h=>h.hour>=9&&h.hour<17);
      if(daylight.some((h,j)=>h.hour!==9+j||h.date!==date||!Number.isInteger(h.lead)||
         h.lead<0||h.lead>=216||h.utc!==model.init+h.lead*HOUR||h.utc<model.fetched||
         h.score!==W.scoreHour(h,model.prefs)))return null;
      const good=daylight.filter(h=>h.score>=80).map(h=>h.hour);
      if(good.length!==d.comfort.comfortable)return null;
      if(offset!==undefined){
        const daily=camp.daily?.[offset+i];
        if(daily?.date!==date||daily.hours!==good.length||daily.slots?.join()!==good.join())return null;
      }
      days.push(daylight.map(h=>h.score));
    }
    return {days,cell:grid.cell};
  }

  function compare({model,source=model,home,away,dates,offset,setup,through,required,stay,low,high}){
    if(W.comfortCutoff!==80||!Array.isArray(dates)||!dates.length||dates.length>7||
       new Set(dates).size!==dates.length||!home?.id||!away?.id||home.id===away.id||
       !Number.isInteger(required)||required<1||required>dates.length||
       (setup!==undefined&&!valid(setup))||(through!=null&&(!valid(through)||setup!==undefined)))return null;
    if([source,model].some(m=>!m||m.warning||m.stale||!['current','due'].includes(m.status)||
       !Number.isFinite(m.init)||!Number.isFinite(m.fetched)||m.fetched<m.init||!m.prefs||
       Object.keys(W.defaults).some(k=>W.settings(m.prefs)[k]!==m.prefs[k]||m.prefs[k]!==model?.prefs?.[k]))||
       source.init!==model.init||source.hour!==model.hour)return null;
    const a=series(source,home,dates,offset),b=series(model,away,dates,offset);
    if(!a||!b||a.cell===b.cell)return null;
    const first=setup??9,last=setup??through??17;
    const rows=steps.map(score=>{
      const count=days=>days.flat().filter(s=>s>=score).length;
      const here=count(a.days),full=count(b.days);
      const net=[];
      for(let h=first;h<=last;h++){
        const lost=b.days[0].slice(0,h-9).filter(s=>s>=score).length;
        net.push(full-lost-here);
      }
      return {score,stay:here,net};
    });
    const standard=rows[1];
    if(standard.stay!==stay||standard.net[0]!==high-stay||standard.net.at(-1)!==low-stay)return null;
    // A drive can work at the earliest setup but lose the margin at a later one.
    // Compare each setup to itself. Keep the first example that drops below the test.
    let miss=null;
    for(const [i,gain] of standard.net.entries()){
      if(gain<required)continue;
      const other=rows.find(r=>r.net[i]<required);
      if(other){miss={hour:first+i,score:other.score,base:gain,gain:other.net[i]};break}
    }
    return {first,last,required,rows,miss};
  }

  // Explain the original comparison before subtracting travel. The setup
  // table below it still uses the destination's first available hour.
  function stay(p,model,check){
    const away=p?.alternatives?.[0],home=p?.home;
    if(!check||p?.kind!=='stay'||p.version!==undefined||!p.options||p.options.arrival||
       p.options.road||p.options.drive||!home||!Array.isArray(p.dates)||!away?.misses?.includes('daytime')||
       !(away.hoursGained>0)||home.hours+away.hoursGained!==away.hours||
       check.gains?.[0]!==away.hoursGained)return null;
    const offset=P.departure(p),dates=p.dates.slice(offset);
    if(check.start!==dates[0]||check.required!==dates.length||dates.length<2)return null;
    const result=compare({model,home,away,dates,offset,required:dates.length,setup:9,
      stay:home.hours,low:away.hours,high:away.hours});
    if(!result)return null;
    return {hours:8*dates.length,averages:[home.daytime,away.daytime],
      counts:result.rows.map(r=>[r.stay,r.stay+r.net[0]]),sensitive:result.miss?.score??null};
  }

  function preview(p,model,balance){
    if(!p?.options||p.version!==undefined||!Array.isArray(p.dates)||!balance||
       p.options.road?.blocked||!p.alternatives?.length)return null;
    const offset=P.departure(p),dates=p.dates.slice(offset);
    return compare({model,home:p.home,away:p.alternatives[0],offset,dates,setup:p.options.arrival?.hour,
      through:balance.cutoff,required:dates.length,stay:balance.stay,low:balance.low,high:balance.high});
  }

  // The outing question is whether moving adds any time, even for a single date.
  function outing(home,away,model,dates,setup,result,source=model){
    if(!result?.early||!result.late||!result.stay)return null;
    return compare({model,source,home,away,dates,setup,required:1,
      stay:result.stay.hours,low:result.late.hours,high:result.early.hours});
  }

  function render(check,compact=false){
    if(!check)return '';
    const {rows,miss,first,last,required}=check;
    const delta=n=>n<0?'−'+(-n):n>0?'+'+n:'0';
    const time=h=>(h%12||12)+(h<12?' AM':' PM');
    const cells=rows.map(({score,net})=>{
      const lo=net.at(-1),hi=net[0];
      const amount=lo===hi?delta(lo):delta(lo)+' to '+delta(hi);
      return '<div'+(score===80?' class="usual"':'')+'><dt>'+score+'+</dt><dd>'+amount+' h</dd></div>';
    }).join('');
    const when=first===last?'Setup at '+time(first):'Setup from '+time(first)+' to '+time(last);
    const topic=compact?'Extra time can disappear':'Gain can fall short';
    const heading=miss?topic+' at '+miss.score+'+':'Gain by score cutoff';
    const example=miss?'<p>With setup at '+time(miss.hour)+', '+
      (miss.score===75?'the looser cutoff adds more hours at your current camp.':
        'the stricter cutoff costs more hours at the destination.')+
      ' The gain drops from '+delta(miss.base)+' h to '+delta(miss.gain)+' h.'+
      (compact?'':' The move needs +'+required+' h.')+'</p>':'';
    const content='<dl>'+cells+'</dl>'+example+
      '<small>'+(miss&&first===last?'':when+'. ')+
      'Move minus stay at the same cutoff for both camps. Only 80+ counts in the atlas.</small>';
    const cls='score-margin'+(miss?' sensitive':'');
    return compact?'<details class="'+cls+'"><summary>'+heading+'</summary>'+content+'</details>':
      '<section class="'+cls+'"><b>'+heading+'</b>'+content+'</section>';
  }
  return {preview,outing,render,stay};
})(typeof module!=='undefined'?require('./planner.js'):Planner,
   typeof module!=='undefined'?require('./wind.js'):Wind);
if(typeof module!=='undefined')module.exports=ScoreMargin;
