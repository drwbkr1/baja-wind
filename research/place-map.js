// Optional offline map overlays, independent of campsite selection, ranking and routing.
const Places=(()=>{
  const towns=layers.resupply?.items||[],centers=layers.diving?.items||[];
  const coordsOf=(item,layer)=>item.point.map(v=>v/layer.scale);
  const townPoints=towns.map(t=>coordsOf(t,layers.resupply));
  const divePoints=centers.map(c=>coordsOf(c,layers.diving));
  const outlines=towns.map(t=>{
    const bounds=[Infinity,Infinity,-Infinity,-Infinity];
    const rings=t.polygons.flat().map(ring=>ring.map(([a,b])=>{
      const x=a/layers.resupply.scale,y=b/layers.resupply.scale;
      bounds[0]=Math.min(bounds[0],x);bounds[1]=Math.min(bounds[1],y);
      bounds[2]=Math.max(bounds[2],x);bounds[3]=Math.max(bounds[3],y);
      return [x,y];
    }));
    return {bounds,rings};
  });
  const enabled={resupply:!!towns.length,diving:false};
  const mask='<path d="M-8 -3Q-8 -5 -6 -5H6Q8 -5 8 -3L7 2Q6 5 3 4L1 2Q0 1 -1 2L-3 4Q-6 5 -7 2Z" stroke="white" stroke-width="1.8" fill="none" stroke-linejoin="round"/>';
  const symbol='<span class="dive-key"><svg viewBox="-10 -9 20 18" aria-hidden="true">'+mask+'</svg></span>';
  let focus=null;
  const overview=()=>svg.closest('.place-frame');
  const target=e=>e.target.closest('[data-town],[data-dives]');
  function options(main=false){
    const option=(id,label,icon,count)=>count?'<label><input type="checkbox" data-overlay="'+id+'" '+
      (enabled[id]?'checked':'')+'>'+icon+label+(main?'<small>'+count+'</small>':'')+'</label>':'';
    return option('resupply','Resupply towns','<span class="supply-key"></span>',towns.length)+
      option('diving','Dive centers',symbol,centers.length);
  }
  function sync(){
    document.querySelectorAll('[data-overlay]').forEach(input=>input.checked=enabled[input.dataset.overlay]);
    document.querySelectorAll('.pin-map').forEach(el=>LocalMap.redraw(el));
  }
  function reset(){
    enabled.resupply=!!towns.length;enabled.diving=false;
    sync();
  }
  function setup(){
    $('mapLayers').hidden=!layers.roads&&!towns.length&&!centers.length;
    document.addEventListener('click',e=>{
      if(!e.target.closest('#mapLayers'))$('mapLayers').open=false;
    });
    $('mapLayers').addEventListener('keydown',e=>{
      if(e.key==='Escape'){$('mapLayers').open=false;$('mapLayers').querySelector('summary').focus()}
    });
    if(!towns.length&&!centers.length)return;
    const finder=$('placeFinder');
    $('placeOptions').innerHTML=options(true);
    const group=(title,kind,items)=>items.length?'<optgroup label="'+title+'">'+items
      .map((s,i)=>[i,s.area?s.area+' · '+s.name:s.name]).sort((a,b)=>a[1].localeCompare(b[1],'es'))
      .map(([i,name])=>'<option value="'+kind+'-'+i+'">'+esc(name)+'</option>').join('')+'</optgroup>':'';
    finder.innerHTML='<option value="">Find a place…</option>'+group('Resupply towns','resupply',towns)+
      group('Dive centers','diving',centers);
    finder.hidden=$('placeHint').hidden=$('placeSource').hidden=false;
    $('placeHint').textContent=[towns.length?'Hover or tap a town for its name.':'',
      centers.length?'Tap a blue marker for dive centers. Pins are approximate.':''].join(' ').trim();
    $('placeSource').innerHTML=(towns.length?'Selected resupply stops use simplified locality outlines. '+
      'Check supplies locally. Fuente: '+link('https://www.inegi.org.mx/servicios/descargas/Consulta_info_vectorial.pdf',layers.resupply.edition)+
      ' · Marco Geoestadístico. ':'')+
      (centers.length?'Dive centers and operators · '+esc(layers.diving.edition)+'. Coverage is partial. Verify the meeting point and opening hours. '+
      link('https://docs.overturemaps.org/attribution/','Overture Maps Foundation · Places')+' and operator websites. ':'')+
      'Fuente: '+link('https://www.inegi.org.mx/app/descarga/','INEGI, DENUE, November 2026')+'.';
    finder.onchange=()=>{
      if(!finder.value)return;
      const [kind,id]=finder.value.split('-');
      finder.value='';$('mapLayers').open=false;
      if(!enabled[kind]){enabled[kind]=true;sync()}
      locate(kind,Number(id));
    };
    $('resupplyAreas').innerHTML=areas(pt);
    // Give very small towns a usable hover target at peninsula scale.
    Array.from($('resupplyAreas').children).forEach((g,i)=>{
      const [x,y]=pt(townPoints[i]);
      g.insertAdjacentHTML('beforeend','<circle cx="'+x+'" cy="'+y+'" fill="transparent"/>');
    });
    document.addEventListener('change',e=>{
      if(!e.target.matches('[data-overlay]'))return;
      enabled[e.target.dataset.overlay]=e.target.checked;
      clear();sync();draw();
    });
    document.addEventListener('pointermove',hover);
    document.addEventListener('pointerout',e=>{
      if(target(e))e.target.closest('.place-frame').querySelector('.place-tip').hidden=true;
    });
    document.addEventListener('click',e=>{
      const frame=e.target.closest('.place-frame');
      if(!frame)return;
      if(e.target.closest('[data-dismiss]')){clear(frame);return}
      const btn=e.target.closest('button[data-center]');
      if(btn){
        const i=Number(btn.dataset.center);
        if(frame===overview())locate('diving',i);
        else show(frame,'diving',[i]);
      }else if(e.target.closest('.pin-view'))select(frame,target(e));
    });
    document.addEventListener('keydown',e=>{
      if(e.key==='Escape'&&!e.target.closest('dialog')&&!$('mapLayers').open)clear(overview());
    });
  }
  function areas(project,inView=()=>true){
    return outlines.map(({bounds,rings},i)=>{
      if(!inView(bounds))return '';
      const d=rings.map(ring=>'M'+ring.map(p=>project(p).map(n=>n.toFixed(4)).join(',')).join('L')+'Z').join('');
      return '<g data-town="'+i+'" aria-label="'+esc(towns[i].name)+'"><path class="supply-shape" d="'+d+'"/></g>';
    }).join('');
  }
  // Group in screen space. Keep the exact anchor and use a leader if a camp occupies it.
  function markers(points,boxes,halfW,halfH,unit,selectedId){
    if(!enabled.diving)return '';
    const groups=[],pins=[];
    for(const [i,[x,y]] of points.entries()){
      if(Math.abs(x)>halfW||Math.abs(y)>halfH)continue;
      if(i===selectedId){groups.unshift({x,y,ids:[i]});continue}
      const group=groups.find(g=>g.ids[0]!==selectedId&&Math.hypot(x-g.x,y-g.y)<36*unit);
      if(group)group.ids.push(i);
      else groups.push({x,y,ids:[i]});
    }
    for(const {x,y,ids} of groups){
      const count=ids.length,w=count>1?21:13,h=12;
      const fits=([a,b])=>Math.abs(a)+w*unit<halfW&&Math.abs(b)+h*unit<halfH&&
        boxes.every(([u,v,p,q])=>Math.abs(a-u)>p+(w+3)*unit||Math.abs(b-v)>q+(h+3)*unit);
      const offsets=[[x,y]];
      for(const r of [33,54,78])for(let j=0;j<8;j++){
        const angle=(j*3-1)*Math.PI/4;
        offsets.push([x+unit*r*Math.cos(angle),y+unit*r*Math.sin(angle)]);
      }
      const [a,b]=offsets.find(fits)||[x,y];
      boxes.push([a,b,w*unit,h*unit]);
      if(a!==x||b!==y)pins.push('<path d="M'+x+' '+y+'L'+a+' '+b+'" stroke="#134d90" stroke-width="'+1.4*unit+
        '" pointer-events="none"/><circle cx="'+x+'" cy="'+y+'" r="'+2.6*unit+'" fill="#134d90" pointer-events="none"/>');
      const title=count===1?centers[ids[0]].name:count+' dive centers';
      pins.push('<g data-dives="'+ids.join(',')+'" aria-label="'+esc(title)+'" transform="translate('+a+' '+b+') scale('+unit+')">'+
        '<rect class="dive-pin" x="'+(-w)+'" y="-12" width="'+2*w+'" height="24" rx="8" stroke="#fffefa" stroke-width="1.8" fill="#134d90"/>'+
        '<g pointer-events="none" transform="translate('+(count===1?0:-9)+' 0)">'+mask+'</g>'+
        (count===1?'':'<text x="9" y="4" text-anchor="middle" font-weight="700" font-size="12" fill="white" pointer-events="none">'+count+'</text>')+'</g>');
    }
    return pins.join('');
  }
  function drawOverview(boxes,halfW,halfH,scale){
    $('resupplyAreas').style.display=enabled.resupply?'':'none';
    if(enabled.resupply&&scale>0){
      const radius=zoom<10?5/(scale*zoom):0;
      for(const hit of $('resupplyAreas').querySelectorAll('circle'))hit.setAttribute('r',radius);
    }
    if(!enabled.diving||!(scale>0)){$('diveCenters').replaceChildren();return}
    const points=divePoints.map(p=>{const [a,b]=pt(p);return [(a-cx)*zoom,(b-cy)*zoom]});
    const unit=Math.min(2.15,1/scale);
    $('diveCenters').setAttribute('transform','translate('+cx+' '+cy+') scale('+1/zoom+')');
    const single=focus?.kind==='diving'&&focus.ids.length===1?focus.ids[0]:undefined;
    $('diveCenters').innerHTML=markers(points,boxes,halfW,halfH,unit,single);
    if(focus?.kind==='diving')highlight(overview(),focus.kind,focus.ids);
  }
  function local(s,scale,selectedId){
    // Match the metre projection used for the local roads in approach.py.
    const vertical=6371000*Math.PI/180*scale,horizontal=vertical*Math.cos(s.lat*Math.PI/180);
    const project=([x,y])=>[(x-s.lon)*horizontal,(s.lat-y)*vertical];
    const inView=([w,b,e,t])=>w<=s.lon+200/horizontal&&e>=s.lon-200/horizontal&&
      b<=s.lat+136/vertical&&t>=s.lat-136/vertical;
    const shapes=enabled.resupply?areas(project,inView):'';
    const boxes=[[0,-10,13,22],[-135,116,59,15],[177,-112,13,20]];
    const pins=markers(divePoints.map(project),boxes,200,136,1.1,selectedId);
    return {shapes,pins,boxes:boxes.slice(3)};
  }
  function hover(e){
    const node=target(e);
    if(!node||e.buttons||e.pointerType==='touch')return;
    const frame=node.closest('.place-frame'),tip=frame.querySelector('.place-tip');
    const ids=node.dataset.dives?.split(',');
    tip.textContent=!ids?towns[node.dataset.town].name:ids.length===1?centers[ids[0]].name:
      ids.length+' dive centers · Select to view';
    tip.hidden=false;
    const rect=frame.getBoundingClientRect(),x=e.clientX-rect.left,y=e.clientY-rect.top;
    tip.style.left=Math.max(3,Math.min(x+10,rect.width-tip.offsetWidth-4))+'px';
    tip.style.top=(y>tip.offsetHeight+14?y-tip.offsetHeight-10:y+12)+'px';
  }
  function highlight(frame,kind,ids){
    frame.querySelectorAll('.highlight[data-town],.highlight[data-dives]').forEach(el=>el.classList.remove('highlight'));
    const sel=kind==='resupply'?'[data-town]':'[data-dives]';
    frame.querySelectorAll(sel).forEach(el=>{
      if((el.dataset.town??el.dataset.dives).split(',').some(id=>ids.includes(Number(id))))el.classList.add('highlight');
    });
  }
  function clear(frame){
    for(const el of frame?[frame]:document.querySelectorAll('.place-frame')){
      el.querySelector('.place-tip').hidden=true;
      const info=el.querySelector('.place-info');
      info.hidden=true;info.replaceChildren();
      el.querySelectorAll('.highlight[data-town],.highlight[data-dives]').forEach(n=>n.classList.remove('highlight'));
      if(el===overview())focus=null;
    }
  }
  function show(frame,kind,ids){
    clear(frame);
    const main=frame===overview(),town=kind==='resupply',id=ids[0];
    if(main)focus={kind,ids};
    if(!town&&ids.length===1){
      if(main)draw();
      else{
        const root=frame.closest('.pin-map');
        LocalMap.redraw(root,id);
        frame=root.querySelector('.place-frame');
      }
    }
    highlight(frame,kind,ids);
    const info=frame.querySelector('.place-info');
    const close='<button type="button" data-dismiss aria-label="Close map details">×</button>';
    let content='';
    if(ids.length===1){
      const item=(town?towns:centers)[id];
      const [lon,lat]=(town?townPoints:divePoints)[id];
      content='<div><span><b>'+esc(item.name)+'</b><small>'+(town?'Resupply town · INEGI outline':
        esc(item.area)+' · Approximate location')+'</small>'+
        (town?'':link('https://www.google.com/maps/search/?api=1&query='+lat+','+lon,'View pin'))+'</span>'+close+'</div>';
    }else{
      content='<div><b>'+ids.length+' dive centers</b>'+close+'</div>'+ids.slice().sort((a,b)=>
        centers[a].area.localeCompare(centers[b].area)||centers[a].name.localeCompare(centers[b].name))
        .map(i=>'<button type="button" data-center="'+i+'">'+esc(centers[i].name)+'<small>'+esc(centers[i].area)+'</small></button>').join('');
    }
    info.innerHTML=content;info.hidden=false;info.scrollTop=0;
  }
  function locate(kind,id){
    stationFocus=null;
    const town=kind==='resupply';
    [cx,cy]=pt((town?townPoints:divePoints)[id]);
    if(town){
      const [w,b,e,t]=outlines[id].bounds;
      zoom=Math.min(420,335/((e-w)*54),420/((t-b)*61));
    }else zoom=480;
    if(town)draw();
    show(overview(),kind,[id]);
  }
  function select(node,feature){
    const frame=node.closest('.place-frame');
    if(!feature){clear(frame);return}
    if(feature.dataset.town!==undefined)show(frame,'resupply',[Number(feature.dataset.town)]);
    else show(frame,'diving',feature.dataset.dives.split(',').map(Number));
  }
  return {setup,options,reset,draw:drawOverview,local,clear,target,select,focused:()=>!!focus};
})();
