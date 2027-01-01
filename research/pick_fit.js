// The score cards and the home preview answer different questions.
// Read the preview's decision for the exact same dates. Never compute a new ranking.
const PickFit=(P=>{
  const skips={
    access:'Check overnight access',coast:'Outside preview coast',
    'shared-grid':'Same model point as camp',dates:'Dates don’t match',forecast:'Missing forecast'
  };
  const misses={
    'already-comfortable':'Already calm at camp',destination:'Low Daytime score',
    daytime:'Too little gain for the drive',general:'Too little General gain',
    hours:'Too few extra calm hours',consistency:'Too few better days',
    'worse-day':'A worse day away'
  };
  // Only the motor tests (columns 0 and 2) establish a missing endpoint.
  // A surface restriction or a disconnected graph cannot identify an entrance.
  function ends(p,a,layers,sites){
    if(p?.kind!=='move'||p.options?.road||!a||a.misses?.length!==0||!layers?.roadEnds||
       !P.samePins(sites,p.home,a)||p.version&&a.id!==p.target)return null;
    const limit=P.roadLimit(a),test=P.roadGaps(layers,p.home,a,limit);
    if(test?.states[0]!=='endpoint')return null;
    const bands=['near','wide','outside'],missing=[];
    for(const [role,site] of [['start',p.home],['destination',a]]){
      const point=layers.roadEnds[site.id];
      if(!point||!bands.includes(point.vertex)||!bands.includes(point.line)||
         bands.indexOf(point.line)>bands.indexOf(point.vertex)||
         sites.find(s=>s.id===site.id)?.precision!==site.precision)return null;
      if(point.vertex!=='near')missing.push({role,id:site.id,...point});
    }
    const outside=missing.some(s=>s.vertex==='outside');
    if(!missing.length||outside!==(test.states[2]==='endpoint'))return null;
    const side=missing.length===2?'both':missing[0].role;
    const prompt=side==='both'?'Check both entrances':'Check '+side+' entrance';
    const wide=test.km.slice(2);
    const count=wide.filter(n=>Number.isInteger(n)&&n>0);
    const outcome=outside?'unmatched':count.length<2?'incomplete':
      count.every(k=>k<=limit)?'within':count.every(k=>k>limit)?'over':'mixed';
    const summary={unmatched:'No match within 3 km',incomplete:'Wider check incomplete',
      within:'Both wider estimates fit',over:'Both wider estimates over limit',mixed:'Wider estimates disagree'}[outcome];
    return {side,prompt,summary,outcome,missing};
  }
  // Use each qualifying camp's own pin, route and unrounded gain. Two camps
  // can share wind data without sharing an approach or a distance limit.
  function road(p,id,layers,sites){
    if(p?.kind!=='move'||p.options?.road)return null;
    const a=p.alternatives.find(s=>s.id===id);
    if(!a||a.misses?.length!==0||!P.samePins(sites,p.home,a))return null;
    if(p.version&&id!==p.target)return null;
    const limit=P.roadLimit(a),test=P.roadGaps(layers,p.home,a,limit);
    if(test?.result==='missing')return {kind:'missing',limit,ends:ends(p,a,layers,sites)};
    if(id===p.target)return P.roadWarning(layers,sites,p);
    if(test?.result==='over')return {kind:'over',limit,shortest:Math.min(...test.km)};
    const kind=P.roadFactor(test);
    return kind?{kind,limit,km:test.km}:null;
  }
  function status(p,id,dates,{otherCenter=false,caution=false,warning=null}={}){
    if(!p||p.version||!['stay','watch','move'].includes(p.kind)||!p.home||!p.options||
       !Array.isArray(p.dates)||!Array.isArray(dates)||dates.length<2||
       !Array.isArray(p.excluded)||!Array.isArray(p.alternatives))return null;
    const start=Number(p.options.wait||0);
    if(p.dates.length!==start+dates.length||dates.some((v,i)=>v!==p.dates[start+i]))return null;
    if(id===p.home.id)return {code:'home',label:otherCenter?'Current camp':''};
    const skip=p.excluded.find(x=>x.id===id)?.reason;
    if(skip){
      if(skip==='radius')return {code:skip,label:otherCenter?'Over '+p.options.radius+' km from camp':
        'Beyond '+p.options.radius+' km'};
      if(skip==='scope')return {code:skip,label:p.options.scope==='free'?'Outside free preview':'Outside preview filter'};
      return skips[skip]?{code:skip,label:skips[skip]}:null;
    }
    const alt=p.alternatives.find(s=>s.id===id);
    if(!Array.isArray(alt?.misses))return null;
    const miss=alt.misses[0];
    if(miss)return misses[miss]?{code:miss,label:misses[miss]}:null;
    if(p.kind!=='move')return null;
    const target=id===p.target,code=target?'target':'alternative';
    const shared=!target&&alt.cell&&alt.cell===p.alternatives.find(a=>a.id===p.target)?.cell;
    const labels={over:'All 4 estimates over limit',missing:warning?.ends?.prompt||'Incomplete road data',surface:'Check unpaved roads',
      radius:'Check entrances',both:'Check roads and entrances'};
    if(warning&&labels[warning.kind])return {code,road:warning.kind,
      label:(shared?'Same forecast · ':target?'':'Other drive · ')+labels[warning.kind]};
    if(target)return {code,label:caution?'Wind favors this · Check roads':'Drive to check'};
    return {code,label:shared?'Shares the drive’s forecast':'Also passes wind tests'};
  }
  // A fee exclusion can mask the same geographic limit as the other two cards.
  // The map search center is independent of the preview's starting camp.
  function allFar(p,items){
    return !!p?.options&&items.length>1&&items.every(({fit,km})=>['radius','scope'].includes(fit?.code)&&
      Number.isFinite(km)&&km>p.options.radius);
  }
  return {status,allFar,road,ends};
})(typeof module!=='undefined'?require('./planner.js'):Planner);
if(typeof module!=='undefined')module.exports=PickFit;
