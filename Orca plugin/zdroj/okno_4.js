/* ---------- pipeline ---------- */
function msg(t, kind){ const m=$('msg'); m.textContent=t||''; m.className='msg'+(kind?' '+kind:''); }
function rebuild(){
  save();
  const w=num('w'); let r=null;
  const empty=(t,kind)=>{ result={layers:[],w:0,h:0}; place(); msg(t,kind); };
  if(!(w>0)) return empty(tr('Zadej šířku kresby.'),'err');
  const many=colorsOn();
  if(srcType==='text'){ r=buildText(w); if(r && !r.error && !many) r=rasterToPaths(r); }
  else if(many && srcType==='image') r=buildImageColors(w);
  else if(many && srcType==='svg') r=buildSvgColors(w);
  else if(srcType==='image'){ r=buildImage(w); if(r && !r.error) r=rasterToPaths(r); }
  else if(srcType==='svg') r=buildSvg(w);
  else if(srcType==='photo') r=buildPhoto(w);
  else r=buildTest();
  if(!r) return empty(tr(srcType==='text'?'Napiš text.':'Vyber soubor.'));
  if(r.error) return empty(tr(r.error),'err');
  const minL=num('minlen')||0;
  if(!many) r.layers=[{key:'1',color:INK,paths:r.paths}];
  for(const l of r.layers) l.paths=(l.paths||rasterToPaths({mask:l.mask,W:r.W,H:r.H,at:l.at}).paths).filter(p=>p.length>1 && pathLen(p)>=minL);
  for(const l of r.layers) l.own=l.color;
  // Browsers measure letters slightly differently, so set the exact width here
  if(srcType==='text' && r.w>0){ const k=w/r.w; for(const l of r.layers) l.paths=l.paths.map(p=>p.map(([x,y])=>[x*k,y*k])); r.w*=k; r.h*=k; }
  result=r; place();
}
function place(){
  const ox=num('px'), oy=num('py');
  placed=[]; placedLayer=[];
  const L=result.layers||[];
  if(colorsOn()&&L.length){ for(const l of L) l.color=l.own; arrangeLayers(L); } else for(const l of L) l.on=true;
  for(const l of L) if(l.on) for(const p of order(l.paths.map(p=>p.map(([x,y])=>[x+ox,y+oy])))){ placed.push(p); placedLayer.push(l); }
  renderColors();
  refresh();
}
function refresh(){ validate(); draw(); stats(); head(); paperInfo(); }
function penRange(){
  const ox=num('offx')||0, oy=num('offy')||0;
  return {x0:Math.max(0,NOZZLE.x0+ox), x1:Math.min(BED,BED+ox), y0:Math.max(0,NOZZLE.y0+oy), y1:Math.min(BED,BED+oy)};
}
const EDGE=0; // paper margin (mm) from the bed edge; 0 = the paper may fill the whole reach of the pencil
function safeArea(){
  const R=penRange();
  return {x0:Math.max(R.x0,EDGE), x1:Math.min(R.x1,BED-EDGE), y0:Math.max(R.y0,EDGE), y1:Math.min(R.y1,BED-EDGE)};
}
const dimOk=v=>isFinite(v)&&v>=20&&v<=BED;
// paper size [w,h] in mm, or null when there is no paper or the own size is not valid
function paperSize(){
  const v=$('paper').value;
  if(!v) return null;
  if(v==='max'){ const S=safeArea(), w=Math.floor(S.x1-S.x0+1e-9), h=Math.floor(S.y1-S.y0+1e-9); return w>0&&h>0?[w,h]:null; }
  if(v==='own'){ const w=num('paperw'), h=num('paperh'); return dimOk(w)&&dimOk(h)?[w,h]:null; }
  return v.split('x').map(Number);
}
// paper to the front edge of the safe area, centred in X; the drawing position is not touched
function paperFront(){
  const s=paperSize(); if(!s) return;
  const S=safeArea(), r1=v=>+v.toFixed(1);
  const lo=Math.ceil(S.x0*10-1e-6)/10, hi=Math.floor((S.x1-s[0])*10+1e-6)/10;
  let x=Math.round((S.x0+(S.x1-S.x0-s[0])/2)*10)/10;
  x=lo<=hi?Math.min(hi,Math.max(lo,x)):Math.max(0,Math.min(BED-s[0],x));
  $('paperx').value=r1(x); $('papery').value=r1(Math.ceil(S.y0*10-1e-6)/10);
}
function paperInfo(){
  const s=paperSize(), v=$('paper').value, S=safeArea();
  const el=$('papersize'); el.hidden=!s;
  if(s) el.textContent=tr('Rozměr papíru: {a} × {b} mm').replace('{a}',+s[0].toFixed(1)).replace('{b}',+s[1].toFixed(1));
  const n=Math.floor((S.y1-S.y0+1e-9)/5)*5;
  $('paperhint').textContent=n>=20?tr('Celá A4 se nevejde. Zkrať ji na {n} mm.').replace('{n}',n):'';
}
const buttons=()=>{ $('export').disabled=$('send').disabled=!!problem||saving; };
function validate(){
  problem=null;
  const R=penRange(), servo=$('mode').value==='servo';
  const okNum=(id,a,b)=>num(id)>=a && num(id)<=b;
  const out=placed.some(p=>p.some(([x,y])=>!(x>=R.x0&&x<=R.x1&&y>=R.y0&&y<=R.y1)));
  if(!okNum('zdraw',1,30)) problem='Výška trysky při kreslení musí být 1 až 30 mm.';
  else if(!okNum('offx',-80,80)||!okNum('offy',-80,80)) problem='Vzdálenost hrotu od trysky musí být nejvýš 80 mm.';
  else if(!okNum('vdraw',5,150)||!okNum('vtravel',20,300)) problem='Rychlost kreslení musí být 5 až 150 a přejezdu 20 až 300 mm/s.';
  else if(!okNum('zhop',0.5,20)) problem='Zvednutí mezi čarami musí být 0,5 až 20 mm.';
  else if(servo && (!okNum('wup',0,5000)||!okNum('wdown',0,5000))) problem='Čekání musí být 0 až 5000 ms.';
  else if(servo && (![$('cup').value,$('cdown').value].every(c=>/^[A-Z][A-Z_]{2,39}$/.test(c)) || $('cup').value===$('cdown').value)) problem='Povely pro tužku smí mít jen velká písmena bez diakritiky a podtržítka a musí se lišit.';
  else if(!placed.length) problem='Není co kreslit.';
  else if(out) problem='Část kresby leží tam, kam tužka nedosáhne. Posuň ji nebo zmenši.';
  buttons();
  const ps=paperSize(), ax=num('paperx'), ay=num('papery'), e=1e-6, notes=[];
  if($('paper').value && !ps) notes.push('Rozměr papíru musí být 20 až 256 mm.');
  else if(ps){
    const [pw,ph]=ps;
    if(!isFinite(ax)||!isFinite(ay)) notes.push('Zadej polohu papíru.');
    else{
      if(ax<R.x0-e||ax+pw>R.x1+e||ay<R.y0-e||ay+ph>R.y1+e) notes.push('Na část papíru tužka nedosáhne.');
      if(ax<-e||ay<-e||ax+pw>BED+e||ay+ph>BED+e) notes.push('Papír přesahuje podložku.');
    }
  }
  if(problem) msg(tr(problem), placed.length||result.w?'err':''); else msg([tr('Připraveno k uložení.'),...notes.map(tr)].join(' '));
}
/* top view of the head (front at the bottom) and the reach line */
function head(){
  const W=294, H=110, ox=num('offx')||0, oy=num('offy')||0;
  const s=Math.min(4, (W-110)/Math.max(Math.abs(ox),1), (H-62)/Math.max(Math.abs(oy),1));
  const nx=W/2-ox*s/2, ny=46+oy*s/2, pX=W/2+ox*s/2, pY=46-oy*s/2; // back is up, so a pencil in front (oy<0) is lower
  const dot=(x,y,c)=>`<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="5" style="fill:${c}"/>`;
  const lab=(t,x,y,a)=>`<text x="${x.toFixed(1)}" y="${y.toFixed(1)}" text-anchor="${a}">${tr(t)}</text>`;
  let a=[nx,ny,'tryska'], b=[pX,pY,$('tool').value==='fix'?'fix':'tužka'], out='';
  const side=Math.abs(a[1]-b[1])<16;
  const place1=(d,left,upper)=>side?lab(d[2],d[0]+(left?-9:9),d[1]+4,left?'end':'start'):lab(d[2],d[0],d[1]+(upper?-10:18),'middle');
  const aLeft=a[0]<=b[0], aUpper=a[1]<=b[1];
  out+=`<line x1="${nx.toFixed(1)}" y1="${ny.toFixed(1)}" x2="${pX.toFixed(1)}" y2="${pY.toFixed(1)}" style="stroke:var(--mute);stroke-dasharray:3 3"/>`;
  out+=dot(nx,ny,'var(--ink)')+dot(pX,pY,'var(--accent)');
  out+=place1(a,aLeft,aUpper)+place1(b,!aLeft,!aUpper);
  out+=`<text class="m" x="${W/2}" y="${H-3}" text-anchor="middle">▼ ${tr('vpředu')}</text>`;
  $('head').innerHTML=out;
  const R=penRange();
  const lo=v=>Math.ceil(v-1e-9), hi=v=>Math.floor(v+1e-9);
  $('reach').textContent=tr('Tužka dosáhne: zleva {a} až {b} mm, zepředu {c} až {d} mm').replace('{a}',lo(R.x0)).replace('{b}',hi(R.x1)).replace('{c}',lo(R.y0)).replace('{d}',hi(R.y1));
}

/* ---------- preview ---------- */
const cv=$('bed'), g=cv.getContext('2d');
let view={s:1,m:30,d:1};
function fitCanvas(){
  const wrap=cv.parentElement, size=Math.max(260, Math.min(wrap.clientWidth-28, wrap.clientHeight-28)), d=window.devicePixelRatio||1;
  cv.style.width=cv.style.height=size+'px'; cv.width=cv.height=Math.round(size*d);
  cv.style.left=Math.floor((wrap.clientWidth-size)/2)+'px'; cv.style.top=Math.floor((wrap.clientHeight-size)/2)+'px'; // whole pixels keep the lines crisp
  view={s:(size-56)/BED*d, m:28*d, d}; draw();
}
const X=x=>view.m+x*view.s, Y=y=>view.m+(BED-y)*view.s;
// the bed is a light sheet in both themes (pencil on paper is judged on light); only the axis numbers follow the theme
const C={bed:'#fffaf4',grid:'#e9dfd3',grid50:'#cdbdab',ink:'#25201e',travel:'#996300',paper:'#09644f',paperFill:'rgba(9,100,79,.07)',reach:'#a43c27',reachFill:'rgba(164,60,39,.18)',font:'-apple-system,BlinkMacSystemFont,"Helvetica Neue",Arial,sans-serif'};
const axisInk=()=>getComputedStyle(document.documentElement).getPropertyValue('--ink').trim()||'#25201e';
function draw(){
  const d=view.d; g.setTransform(1,0,0,1,0,0); g.clearRect(0,0,cv.width,cv.height); g.setLineDash([]);
  g.fillStyle=C.bed; g.fillRect(X(0),Y(BED),BED*view.s,BED*view.s);
  for(let i=0;i<=BED;i+=10){
    g.strokeStyle=i%50===0?C.grid50:C.grid; g.lineWidth=d;
    g.beginPath(); g.moveTo(X(i),Y(0)); g.lineTo(X(i),Y(BED)); g.moveTo(X(0),Y(i)); g.lineTo(X(BED),Y(i)); g.stroke();
  }
  g.fillStyle=axisInk(); g.font=`${10*d}px ${C.font}`; g.textAlign='center';
  for(let i=0;i<=BED;i+=50) g.fillText(i, X(i), Y(0)+14*d);
  g.textAlign='right'; for(let i=50;i<=BED;i+=50) g.fillText(i, X(0)-5*d, Y(i)+4*d);
  g.strokeStyle=C.ink; g.lineWidth=1.5*d; g.strokeRect(X(0),Y(BED),BED*view.s,BED*view.s);
  const ps=paperSize();
  if(ps && isFinite(num('paperx')) && isFinite(num('papery'))){
    const [pw,ph]=ps; g.fillStyle=C.paperFill; g.fillRect(X(num('paperx')),Y(num('papery')+ph),pw*view.s,ph*view.s);
    g.strokeStyle=C.paper; g.lineWidth=1.5*d; g.strokeRect(X(num('paperx')),Y(num('papery')+ph),pw*view.s,ph*view.s);
    paperLabel(pw,ph);
  }
  g.lineJoin=g.lineCap='round';
  g.setLineDash([4*d,4*d]); g.strokeStyle=C.travel; g.lineWidth=d; g.beginPath();
  let prev=null;
  for(const p of placed){ if(prev){ g.moveTo(X(prev[0]),Y(prev[1])); g.lineTo(X(p[0][0]),Y(p[0][1])); } prev=p[p.length-1]; }
  g.stroke(); g.setLineDash([]);
  g.lineWidth=Math.max(d,(num('pen')||0.5)*view.s); g.beginPath();
  placed.forEach((p,n)=>{
    if(n && placedLayer[n]!==placedLayer[n-1]){ g.strokeStyle=placedLayer[n-1].color; g.stroke(); g.beginPath(); }
    g.moveTo(X(p[0][0]),Y(p[0][1])); for(let i=1;i<p.length;i++) g.lineTo(X(p[i][0]),Y(p[i][1])); });
  if(placed.length){ g.strokeStyle=placedLayer[placed.length-1].color; g.stroke(); }
  // red zones on top of the drawing: bed minus reachable rectangle, filled once so corners do not get darker
  const R=penRange(), rw=(R.x1-R.x0)*view.s, rh=(R.y1-R.y0)*view.s;
  if(R.x0>0||R.y0>0||R.x1<BED||R.y1<BED){
    g.beginPath(); g.rect(X(0),Y(BED),BED*view.s,BED*view.s); g.rect(X(R.x0),Y(R.y1),rw,rh);
    g.fillStyle=C.reachFill; g.fill('evenodd');
    g.strokeStyle=C.reach; g.lineWidth=d; g.strokeRect(X(R.x0),Y(R.y1),rw,rh);
  }
}
// size label inside the paper corner; skipped when the paper is too small or the drawing would be under it
function paperLabel(pw,ph){
  const d=view.d, t=`${+pw.toFixed(1)} × ${+ph.toFixed(1)} mm`, ax=num('paperx'), ay=num('papery');
  g.font=`${10*d}px ${C.font}`; g.textAlign='left'; g.textBaseline='alphabetic';
  const tw=g.measureText(t).width, bw=tw+8*d, bh=15*d;
  if(pw*view.s<bw+8*d || ph*view.s<bh*2.2) return;
  const hits=(x0,y0,x1,y1)=>{ // x0,y0 top-left, canvas px
    const inside=(x,y)=>x>=x0-3*d&&x<=x1+3*d&&y>=y0-3*d&&y<=y1+3*d;
    for(const p of placed) for(let i=0;i<p.length;i++){
      if(inside(X(p[i][0]),Y(p[i][1]))) return true;
      if(i){ const a=p[i-1], n=Math.ceil(Math.hypot(p[i][0]-a[0],p[i][1]-a[1])*view.s/(4*d));
        for(let k=1;k<n;k++) if(inside(X(a[0]+(p[i][0]-a[0])*k/n),Y(a[1]+(p[i][1]-a[1])*k/n))) return true; }
    }
    return false;
  };
  const left=X(ax)+4*d, top=Y(ay+ph)+4*d, bottom=Y(ay)-4*d-bh;
  for(const y of [top,bottom]){
    if(hits(left,y,left+bw,y+bh)) continue;
    g.fillStyle=C.paper; g.fillText(t,left+4*d,y+bh-4*d); return;
  }
}
let dragging=null;
cv.addEventListener('pointerdown',e=>{ if(!result.w) return; const k=view.d; dragging={x:e.clientX*k,y:e.clientY*k,px:num('px')||0,py:num('py')||0,ox:0,oy:0}; cv.setPointerCapture(e.pointerId); cv.classList.add('drag'); });
cv.addEventListener('pointermove',e=>{
  if(!dragging) return; const k=view.d;
  const nx=Math.round(dragging.px+(e.clientX*k-dragging.x)/view.s), ny=Math.round(dragging.py-(e.clientY*k-dragging.y)/view.s);
  const dx=nx-num('px'), dy=ny-num('py'); if(!dx&&!dy) return;
  $('px').value=nx; $('py').value=ny;
  placed=placed.map(p=>p.map(([x,y])=>[x+dx,y+dy])); refresh();
});
const endDrag=()=>{ if(dragging){ dragging=null; cv.classList.remove('drag'); save(); place(); } };
cv.addEventListener('pointerup',endDrag); cv.addEventListener('pointercancel',endDrag);

/* ---------- time and G-code ---------- */
const ACCEL=1500; // mm/s2 while drawing; the printer's own 20000 shakes the head. kontrola.py knows this exact command.
const SERVO_MOVE=0.5; // s: one TUZKA_* macro of tuzka.cfg, 82 degrees in 5 steps of 0.1 s
const usedLayers=()=>[...new Set(placedLayer)];
function seconds(){
  let drawL=0, travL=0, prev=null;
  for(const p of placed){ if(prev) travL+=Math.hypot(p[0][0]-prev[0],p[0][1]-prev[1]); drawL+=pathLen(p); prev=p[p.length-1]; }
  const lift=2*num('zhop')/12, layers=Math.max(1,usedLayers().length);
  const servoT=$('mode').value==='servo' ? 2*SERVO_MOVE+(num('wup')+num('wdown'))/1000 : 0; // once per pencil
  return drawL/num('vdraw')+travL/num('vtravel')+(lift+(num('vdraw')+num('vtravel'))/ACCEL)*placed.length+(60+servoT)*layers;
}
function stats(){
  $('sLines').textContent=placed.length;
  $('sSize').textContent=result.w?`${result.w.toFixed(0)} × ${result.h.toFixed(0)}`:'0 × 0';
  $('sTime').textContent=placed.length&&isFinite(seconds())?Math.ceil(seconds()/60):0;
}
const Z_INSERT=100; // mm: the pencil (up to 80 mm) slides into the groove from below, hands need room under it
const Z_START=20; // mm: servo, the pencil is already in; just clear of the bed before the first line
function gcode(){
  const f=v=>(+v.toFixed(3)).toString(), ox=num('offx'), oy=num('offy'), z=num('zdraw');
  const at=p=>`X${f(p[0]-ox)} Y${f(p[1]-oy)}`;
  const fixIn=$('tool').value==='fix', servo=$('mode').value==='servo', zUp=z+num('zhop');
  const up=$('cup').value, down=$('cdown').value, fD=Math.round(num('vdraw')*60), fT=Math.round(num('vtravel')*60);
  const P=m=>`RESPOND TYPE=command MSG="action:${m}"`;
  const ask=(title,text,button,cancel)=>[`SET_DISPLAY_TEXT MSG="${title}"`,P('prompt_begin '+title),P('prompt_text '+text),P(`prompt_footer_button ${button}|RESUME_BASE|primary`),...(cancel?[P(`prompt_footer_button ${cancel}|CANCEL_PRINT|error`)]:[]),P('prompt_show'),'PAUSE_BASE',P('prompt_end')];
  // The servo moves only before and after drawing (and around a colour change). Between lines the Z axis lifts, as in printing.
  const servoUp=servo?[up,`G4 P${Math.round(num('wup'))}`]:[], servoDown=servo?[down,`G4 P${Math.round(num('wdown'))}`]:[];
  const s=Math.round(seconds());
  const L=['; Plotter for Elegoo Centauri Carbon (Klipper / COSMOS)',`; mode: ${servo?'servo':'z'}`,`; strokes: ${placed.length}`,...(fixIn?['; tool: felt pen']:[]),
    `; estimated printing time (normal mode) = ${Math.floor(s/60)}m ${s%60}s`,'M400','M220 S100','M221 S100','M140 S0','M104 S0','M106 S0','G90'];
  if(servo) L.push('; stops here when the printer does not know the pencil commands',
      `SET_GCODE_VARIABLE MACRO=${up} VARIABLE=plotter VALUE=1`,`SET_GCODE_VARIABLE MACRO=${down} VARIABLE=plotter VALUE=1`,
      up,'G4 P2000');
  const pens=usedLayers(), total=pens.length, en=lang()==='en', pen=n=>ascii(layerName(pens[n]));
  const where=servo?['5 mm above the nozzle','5 mm nad tryskou']:['4 mm below the nozzle','4 mm pod tryskou'];
  const how=en?`Slide it into the groove from below, tip about ${where[0]}, and tighten the plate lightly.`:`Zasun do drazky zespodu, hrot asi ${where[1]}, desticku zlehka utahni.`;
  if(servo){
    // The servo holds the pencil above the nozzle, so it stays in the holder while homing. One question, before anything moves:
    // Send also starts the file, the head must wait until somebody at the printer has put the paper in.
    const colour=total>1?(en?`Colour 1 of ${total}: ${pen(0)}. `:`Barva 1 z ${total}: ${pen(0)}. `):'';
    L.push(...(en?ask('Is the paper in?',`${colour}Lay the paper on the bed. The ${fixIn?'felt pen':'pencil'} is in the holder, tip about ${where[0]}. The head must not stand at the far left or right. It will now home and draw.`,'Paper is in - draw','Cancel')
                 :ask('Je vlozeny papir?',`${colour}Poloz papir na podlozku. ${fixIn?'Fix':'Tuzka'} je v drzaku, hrot asi ${where[1]}. Hlava nesmi stat uplne vlevo ani vpravo. Ted najede domu a zacne kreslit.`,'Papir je vlozen - kreslit','Zrusit')));
  }else{
    // Without a servo the pencil hangs below the nozzle: it goes in only after homing, so nothing can touch the bed while Z is probed
    L.push(...(lang()==='en'?ask(fixIn?'Take the felt pen out':'Take the pencil out',`Loosen the 2 screws of the plate and take the ${fixIn?'felt pen':'pencil'} out. The bed must be clear. Move the head by hand roughly to the middle. The head will now home.`,fixIn?'Felt pen is out - continue':'Pencil is out - continue')
                         :ask(fixIn?'Vyndej fix':'Vyndej tuzku',`Povol 2 srouby desticky a vyndej ${fixIn?'fix':'tuzku'}. Podlozka musi byt volna. Hlavu posun rukou zhruba doprostred. Hlava ted najede domu.`,fixIn?'Fix je venku - pokracovat':'Tuzka je venku - pokracovat')));
  }
  // Homing order: the same as in the printer (domu.cfg). Y first, then away from the front, then X, then Z (goes to X128 Y128).
  // Each G28 lifts Z by 5 mm first (homing_override), so Z ends up 15 mm higher than the start before G28 Z probes the bed.
  L.push('; homing: Y first, then away from the front, then X and Z','G28 Y','G1 Y60 F6000','G28 X','G28 Z',`G1 Z${servo?Z_START:Z_INSERT} F1200`,'G1 X128 Y128 F6000','M400');
  if(!servo)
    L.push(...(en?ask(total>1?`Insert colour 1 of ${total}`:fixIn?'Insert the felt pen':'Insert the pencil',`${total>1?`Colour: ${pen(0)}. `:''}${how} Drawing starts after you press the button.`,fixIn?'Felt pen is in - draw':'Pencil is in - draw')
                 :ask(total>1?`Vloz barvu 1 z ${total}`:fixIn?'Vloz fix':'Vloz tuzku',`${total>1?`Barva: ${pen(0)}. `:''}${how} Kresleni zacne po stisku tlacitka.`,fixIn?'Fix je vlozen - kreslit':'Tuzka je vlozena - kreslit')));
  // Calm drawing. Reset below; Cancel resets it too (COSMOS PRINT_END).
  L.push(`SET_VELOCITY_LIMIT ACCEL=${ACCEL} SQUARE_CORNER_VELOCITY=3`,'SET_DISPLAY_TEXT MSG="Plotter"',';LAYER_COUNT:1',';LAYER:0');
  placed.forEach((p,n)=>{
    const swap=n>0 && placedLayer[n]!==placedLayer[n-1], first=!n||swap;
    if(swap){
      // servo up, lift the head, go to the middle and wait there for the next colour
      const k=pens.indexOf(placedLayer[n]);
      L.push(`; colour ${k+1} of ${total}`,...servoUp,'M400',`G1 Z${Z_INSERT} F1200`,'G1 X128 Y128 F6000','M400',
        ...(en?ask(`Change to colour ${k+1} of ${total}`,`Next colour: ${pen(k)}. Loosen the 2 screws of the plate and pull the old one out downwards. ${how}`,'Colour is changed - draw')
              :ask(`Vymen barvu ${k+1} z ${total}`,`Dalsi barva: ${pen(k)}. Povol 2 srouby desticky a vytahni pero dolu. ${how}`,'Barva je vymenena - kreslit')));
    }
    L.push(`G1 ${at(p[0])} F${fT}`);
    if(first) L.push(`G1 Z${f(zUp)} F600`,...servoDown);
    L.push(`G1 Z${f(z)} F720`);
    for(let i=1;i<p.length;i++) L.push(`G1 ${at(p[i])}${i===1?' F'+fD:''}`);
    L.push(`G1 Z${f(zUp)} F720`);
  });
  L.push(...servoUp);
  L.push('M400',`G1 Z${Z_INSERT} F1200`,'G1 X128 Y250 F6000','M104 S0','M140 S0','M106 S0','RESET_VELOCITY_LIMIT','M84',`SET_DISPLAY_TEXT MSG="${servo?(en?'Done':'Hotovo'):en?'Done. Take the '+(fixIn?'felt pen':'pencil')+' out':'Hotovo. Vyndej '+(fixIn?'fix':'tuzku')}"`,'');
  return L.join('\n');
}
function fileName(){
  const n=srcType==='text'?$('txt').value.trim().split('\n')[0]:srcType==='test'?'test':(names[srcType]||'kresba').replace(/\.[^.]+$/,'');
  return 'plotter_'+(n.normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/[^A-Za-z0-9]+/g,'_').replace(/^_+|_+$/g,'').slice(0,30)||'kresba')+'.gcode';
}
$('export').onclick=()=>{
  validate(); if(problem) return;
  if(host){ saving=true; buttons(); msg(tr('Ukládám…')); host.postMessage({command:'save',name:fileName(),gcode:gcode(),lang:lang()}); return; }
  const a=document.createElement('a'); a.href=URL.createObjectURL(new Blob([gcode()],{type:'text/plain'})); a.download=fileName(); a.click();
};

const needAddress=()=>{ $('addrbox').open=true; $('addr').focus(); };
$('send').onclick=()=>{
  validate(); if(problem) return;
  if(!$('addr').value.trim()){ needAddress(); return msg(tr('Nejdřív zadej adresu tiskárny.'),'err'); }
  if(!host) return msg(tr('Odeslat jde jen z Orcy.'),'err');
  saving=true; buttons(); msg(tr('Odesílám do tiskárny…'));
  // the plugin works in Orca's main thread: let the message show first
  setTimeout(()=>host.postMessage({command:'send',name:fileName(),gcode:gcode(),lang:lang(),address:$('addr').value}),60);
};
$('addr').addEventListener('input',save);

/* ---------- events ---------- */
let tmr=null; const later=()=>{ clearTimeout(tmr); tmr=setTimeout(rebuild,180); };
function readFile(f, how){ return new Promise((ok,no)=>{ const r=new FileReader(); r.onload=()=>ok(r.result); r.onerror=no; r[how](f); }); }
async function openFile(kind, f){
  if(!f) return; names[kind]=f.name;
  try{
    if(kind==='svg') svgDoc=parseSvg(await readFile(f,'readAsText'));
    else { const im=new Image(); im.src=await readFile(f,'readAsDataURL'); await im.decode(); if(kind==='image') imageEl=im; else photoEl=im; }
    rebuild();
  }catch(e){ msg(tr('Soubor se nepodařilo otevřít. Fotky HEIC nejdřív ulož jako JPG.'),'err'); }
}
$('imgfile').onchange=e=>openFile('image',e.target.files[0]);
$('photofile').onchange=e=>openFile('photo',e.target.files[0]);
$('svgfile').onchange=e=>openFile('svg',e.target.files[0]);
document.querySelectorAll('.tabs button').forEach(b=>b.onclick=()=>{ setTab(b.dataset.src); rebuild(); });
['txt','font','weight','w','outline','fill','pen','hang','thr','inv','minlen','pstyle','pspace','ptones','pbright','pcontrast','pct','pcb','pcl','pcr'].forEach(id=>$(id).addEventListener('input',later));
['px','py'].forEach(id=>$(id).addEventListener('input',()=>{ save(); place(); }));
['colors','maxcol'].forEach(id=>$(id).addEventListener('input',later));
['mode','cup','cdown','wup','wdown','paper','paperx','papery','paperw','paperh','zdraw','zhop','offx','offy','vdraw','vtravel'].forEach(id=>$(id).addEventListener('input',()=>{
  if(id==='paper' && ['max','own'].includes($('paper').value) || (id==='offx'||id==='offy') && $('paper').value==='max') paperFront();
  save(); showMode(); refresh(); }));
document.querySelectorAll('#toolsel button').forEach(b=>b.onclick=()=>{
  if(b.dataset.tool===$('tool').value) return;
  useTool(b.dataset.tool); if($('paper').value==='max') paperFront(); save(); showMode(); rebuild();
});
$('front').onclick=()=>{ paperFront(); save(); refresh(); };
$('corbtn').onclick=()=>{
  const r=parseFloat(String($('corx').value).replace(',','.')), b=parseFloat(String($('cory').value).replace(',','.'));
  if(!isFinite(r)&&!isFinite(b)) return;
  const fix=(id,d)=>{ if(isFinite(d)) $(id).value=Math.round(((num(id)||0)+d)*100)/100; };
  fix('offx',r); fix('offy',b); if($('paper').value==='max') paperFront(); $('corx').value=$('cory').value=0; save(); showMode(); refresh();
  if(!problem) msg(tr('Poloha tužky opravena.'),'done');
};
$('center').onclick=()=>{
  const ps=paperSize(); if(!ps||!result.w) return; const [pw,ph]=ps, R=penRange();
  // centre on the whole paper; when that is out of reach, centre on the reachable part of the paper, then keep inside the reach
  const one=(p0,len,w,lo,hi)=>{
    let v=p0+(len-w)/2;
    if(v<lo||v+w>hi){ const a=Math.max(p0,lo), b=Math.min(p0+len,hi); if(b>a) v=a+(b-a-w)/2; }
    if(hi-lo<w) return Math.round(v);
    const a=Math.ceil(lo-1e-9), b=Math.floor(hi-w+1e-9);
    return a<=b?Math.min(b,Math.max(a,Math.round(v))):(lo+hi-w)/2;
  };
  $('px').value=one(num('paperx'),pw,result.w,R.x0,R.x1); $('py').value=one(num('papery'),ph,result.h,R.y0,R.y1); save(); place();
};
let folder='';
const showFolder=()=>{ $('where').textContent=folder?tr('Ukládá se do:')+' '+folder:''; };
$('lang').onchange=()=>{ applyLang(); showFolder(); save(); place(); };
window.addEventListener('resize',fitCanvas);
window.addEventListener('skinchange',draw);
// the preview must follow its box when the message bar or the legend change height
if(window.ResizeObserver){ let last=''; new ResizeObserver(()=>{ const w=cv.parentElement, k=w.clientWidth+'x'+w.clientHeight; if(k!==last){ last=k; fitCanvas(); } }).observe(cv.parentElement); }

let started=false;
function start(config){
  if(started) return; started=true;
  if(!config||!(config[HOLDER]||config).lang) $('lang').value=/^(cs|sk)/.test(navigator.language||'')?'cs':'en';
  load(config); collectTexts(); applyLang(); showMode(); showFolder(); fitCanvas(); rebuild();
}
function boot(n){
  host=findHost();
  if(!host){ if(n<40) return void setTimeout(()=>boot(n+1),50); let s=null; try{ s=JSON.parse(localStorage.getItem('plotter')); }catch(e){} return start(s); }
  host.onMessage(m=>{
    if(!m) return;
    if(m.type==='init'){ folder=m.folder||''; start(m.config); }
    if(m.type==='saved'){ saving=false; buttons(); msg(tr('Uloženo:')+' '+m.path,'done'); }
    if(m.type==='sent'){ saving=false; buttons(); if(m.started) msg(tr('Odesláno. Na displeji tiskárny potvrď, že můžeš kreslit.'),'done'); else msg(tr('Soubor je v tiskárně, ale spuštění nepotvrdila. Podívej se na displej, soubor:')+' '+m.name,'err'); }
    if(m.type==='error'){ saving=false; buttons(); msg(m.text,'err'); if(m.field==='address') needAddress(); }
  });
  host.postMessage({command:'ready'});
  setTimeout(()=>start(null),4000); // no answer from the plugin: start with the defaults, saving still works
}
boot(0);
})();
</script>
</body>
</html>
