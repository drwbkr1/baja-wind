// The viewBox is letterboxed in wide windows. Transform through the outer SVG
// so the same geographic point stays under a click, trackpad pinch or two fingers.
(()=>{
  const frame=svg.closest('.place-frame');
  const pointers=new Map();
  let motion,tap,gesture,paint=0;
  // Select immediately, but don't scroll the page away under a second mouse click.
  let scrollTimer;
  const deferScroll=align=>{scrollTimer=setTimeout(align,400)};
  const cancelScroll=()=>clearTimeout(scrollTimer);
  for(const event of ['pointerdown','wheel','keydown','gesturestart','blur','scroll']){
    window.addEventListener(event,cancelScroll,{passive:true});
  }
  // The view belongs to the user after panning. Only Fit restores the search extent.
  $('plus').onclick=()=>{zoom=boundedZoom(zoom*2);draw()};
  $('minus').onclick=()=>{zoom=boundedZoom(zoom/2);draw()};
  const local=e=>e.target.closest?.('.pin-view')?.closest('.pin-map');
  function offset(x,y){
    const m=svg.getScreenCTM();
    if(!m||!m.a||!m.d)return null;
    const p=new DOMPoint(x,y).matrixTransform(m.inverse());
    return [p.x-270,p.y-345];
  }
  function anchor(x,y){
    const d=offset(x,y);
    return d&&{x:cx+d[0]/zoom,y:cy+d[1]/zoom,zoom};
  }
  function move(point,x,y,scale){
    const d=offset(x,y);
    if(!point||!d||!Number.isFinite(scale)||scale<=0)return;
    const z=boundedZoom(point.zoom*scale);
    cx=point.x-d[0]/z;cy=point.y-d[1]/z;
    zoom=z;
    if(!paint)paint=requestAnimationFrame(()=>{paint=0;draw()});
  }
  function zoomAt(e,scale){
    if(pointers.size)return;
    Places.clear(frame);
    move(anchor(e.clientX,e.clientY),e.clientX,e.clientY,scale);
  }
  function center(){
    const [a,b]=pointers.values();
    return b?{x:(a.x+b.x)/2,y:(a.y+b.y)/2,span:Math.max(1,Math.hypot(b.x-a.x,b.y-a.y))}:
      {...a,span:1};
  }
  function begin(moved){
    const p=center();
    motion={...p,point:anchor(p.x,p.y),moved};
  }
  function stop(e){
    if(!pointers.delete(e.pointerId))return;
    motion=null;tap=null;
    // One finger can keep panning after a pinch, but lifting it cannot open a pin.
    if(pointers.size)begin(true);
  }
  svg.addEventListener('mousedown',e=>{if(e.button===0)e.preventDefault()});
  svg.onpointerdown=e=>{
    if(e.button!==0||pointers.size>=2)return;
    tap=null;
    pointers.set(e.pointerId,{x:e.clientX,y:e.clientY});
    begin(pointers.size>1);
    if(motion.moved)Places.clear(frame);
    else{
      motion.mouse=e.pointerType==='mouse';
      motion.camp=e.target.closest('[data-id]')?.dataset.id;
      motion.feature=Places.target(e);
    }
    svg.setPointerCapture(e.pointerId);
  };
  const shifted=(x,y)=>Math.hypot(x-motion.x,y-motion.y)>=6;
  svg.onpointermove=e=>{
    if(!pointers.has(e.pointerId))return;
    pointers.set(e.pointerId,{x:e.clientX,y:e.clientY});
    const p=center();
    if(!motion.moved){
      if(!shifted(p.x,p.y))return;
      Places.clear(frame);motion.moved=true;
    }
    move(motion.point,p.x,p.y,p.span/motion.span);
  };
  svg.onpointerup=e=>{
    if(!pointers.has(e.pointerId))return;
    const click=!motion.moved&&!shifted(e.clientX,e.clientY)?motion:null;
    stop(e);
    tap=click;
  };
  svg.onpointercancel=svg.onlostpointercapture=stop;
  window.addEventListener('blur',()=>{pointers.clear();motion=tap=gesture=null});
  // Wait for click so a touch cannot activate a newly opened panel's buttons.
  svg.onclick=e=>{
    const click=tap;
    tap=null;
    if(!click||e.detail>1)return;
    if(Pins.placing()){
      const point=anchor(e.clientX,e.clientY);
      if(point){cx=point.x;cy=point.y;draw()}
      return;
    }
    if(click.camp){
      const s=visible.find(s=>s.id===click.camp);
      if(s){choose(s);reveal(s,click.mouse?deferScroll:null)}
    }else Places.select(svg,click.feature);
  };

  // Close-ups have two fixed widths and remain centered on the campsite.
  function width(root,inward){
    const km=inward?'1':'4';
    if(root.dataset.width!==km)root.querySelector('.pin-controls [data-width="'+km+'"]').click();
  }
  function step(e,scale){
    const root=local(e);
    if(!root&&!svg.contains(e.target))return;
    e.preventDefault();
    if(gesture)return;
    if(root)width(root,scale>1);
    else zoomAt(e,scale);
  }
  document.addEventListener('dblclick',e=>{
    if(e.button===0)step(e,e.shiftKey ? .5 : 2);
  });
  // Chromium and Firefox expose trackpad pinching as Ctrl+wheel. Leave
  // unmodified wheel and two-finger page scrolling alone.
  document.addEventListener('wheel',e=>{
    if(!e.ctrlKey||!e.deltaY)return;
    const unit=e.deltaMode===1?16:e.deltaMode===2?100:1;
    step(e,Math.exp(Math.max(-1,Math.min(1,-e.deltaY*unit/100))));
  },{passive:false});

  // Safari reports cumulative gesture scale. Ignore a duplicate touch gesture
  // when the map is already following the two pointer positions.
  document.addEventListener('gesturestart',e=>{
    const root=local(e);
    if(!root&&!svg.contains(e.target))return;
    e.preventDefault();
    if(pointers.size)return;
    const box=svg.getBoundingClientRect();
    const x=e.clientX??(box.x+box.width/2),y=e.clientY??(box.y+box.height/2);
    gesture={root,x,y,point:anchor(x,y)};
    if(!root)Places.clear(frame);
  },{passive:false});
  document.addEventListener('gesturechange',e=>{
    if(!gesture)return;
    e.preventDefault();
    if(pointers.size)return;
    const {root,x,y,point}=gesture;
    if(!root)move(point,x,y,e.scale);
    else if(Math.abs(e.scale-1)>.04)width(root,e.scale>1);
  },{passive:false});
  document.addEventListener('gestureend',e=>{
    if(gesture)e.preventDefault();
    gesture=null;
  },{passive:false});
})();
