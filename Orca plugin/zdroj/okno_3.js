/* Geometry, tracing and stroke ordering come from the Centauri plotter app, version 1. */
/* ---------- geometry helpers ---------- */
function rdp(pts, eps){
  if(pts.length<3) return pts;
  const keep = new Uint8Array(pts.length); keep[0]=keep[pts.length-1]=1;
  const stack=[[0,pts.length-1]];
  while(stack.length){
    const [a,b]=stack.pop(); const [ax,ay]=pts[a],[bx,by]=pts[b];
    const dx=bx-ax, dy=by-ay, L=Math.hypot(dx,dy);
    let md=-1, mi=-1;
    for(let i=a+1;i<b;i++){
      const d = L>1e-9 ? Math.abs(dy*(pts[i][0]-ax)-dx*(pts[i][1]-ay))/L : Math.hypot(pts[i][0]-ax,pts[i][1]-ay);
      if(d>md){md=d;mi=i;}
    }
    if(md>eps){ keep[mi]=1; stack.push([a,mi],[mi,b]); }
  }
  return pts.filter((_,i)=>keep[i]);
}
function pathLen(p){ let s=0; for(let i=1;i<p.length;i++) s+=Math.hypot(p[i][0]-p[i-1][0],p[i][1]-p[i-1][1]); return s; }

/* marching squares on binary mask -> closed loops (pixel coords)
   grey(x,y): signed darkness, > 0 inside; places the line between two pixels exactly, not just in the middle */
function contours(mask, W, H, grey){
  // padded access
  const at=(x,y)=> (x<0||y<0||x>=W||y>=H)?0:mask[y*W+x];
  const adj = new Map();
  const K=2*H+8;                              // doubled coords (>= -2) -> non-negative integer key
  const key=(x2,y2)=>(x2+2)*K+(y2+2);
  const link=(a,b)=>{ (adj.get(a)||adj.set(a,[]).get(a)).push(b); (adj.get(b)||adj.set(b,[]).get(b)).push(a); };
  // cell (x,y) has corners pixel centers (x,y),(x+1,y),(x+1,y+1),(x,y+1); range -1..W-1
  for(let y=-1;y<H;y++){
    for(let x=-1;x<W;x++){
      const tl=at(x,y),tr=at(x+1,y),br=at(x+1,y+1),bl=at(x,y+1);
      const c=tl<<3|tr<<2|br<<1|bl; if(c===0||c===15) continue;
      // edge midpoints in doubled coords
      const T=key(2*x+1,2*y), R=key(2*x+2,2*y+1), B=key(2*x+1,2*y+2), L=key(2*x,2*y+1);
      switch(c){
        case 1: case 14: link(L,B); break;
        case 2: case 13: link(B,R); break;
        case 3: case 12: link(L,R); break;
        case 4: case 11: link(T,R); break;
        case 6: case 9: link(T,B); break;
        case 7: case 8: link(L,T); break;
        case 5: link(L,T); link(B,R); break;
        case 10: link(T,R); link(L,B); break;
      }
    }
  }
  const point=k=>{
    const x2=Math.floor(k/K)-2, y2=k%K-2;
    if(!grey) return [x2/2+0.5, y2/2+0.5];
    const across=x2&1, ax=across?(x2-1)/2:x2/2, ay=across?y2/2:(y2-1)/2;
    const a=grey(ax,ay), b=across?grey(ax+1,ay):grey(ax,ay+1), t=a===b?0.5:Math.min(1,Math.max(0,a/(a-b)));
    return across?[ax+t+0.5, ay+0.5]:[ax+0.5, ay+t+0.5];
  };
  const seen=new Set(), loops=[];
  for(const start of adj.keys()){
    if(seen.has(start)) continue;
    const loop=[]; let prev=null, cur=start;
    while(cur!==undefined && !seen.has(cur)){
      seen.add(cur);
      loop.push(point(cur));
      const n=adj.get(cur); const nx = n[0]!==prev? n[0] : n[1];
      prev=cur; cur=nx;
    }
    if(loop.length>2){ loop.push(loop[0]); loops.push(loop); }
  }
  return loops;
}

/* A traced curve has small teeth and the head rattles on them.
   Taubin smoothing (does not shrink the shape); no point moves more than shift pixels. */
function smoothLoop(loop, shift, passes){
  const n=loop.length-1; if(n<8) return loop;          // first point == last point
  let X=Float64Array.from({length:n},(_,i)=>loop[i][0]), Y=Float64Array.from({length:n},(_,i)=>loop[i][1]), U=new Float64Array(n), V=new Float64Array(n);
  for(let k=0;k<passes*2;k++){
    const w=k&1?-0.53:0.5;
    for(let i=0;i<n;i++){
      const a=i?i-1:n-1, b=i+1<n?i+1:0;
      const x=X[i]+w*((X[a]+X[b])/2-X[i])-loop[i][0], y=Y[i]+w*((Y[a]+Y[b])/2-Y[i])-loop[i][1];
      const d=Math.hypot(x,y), c=d>shift?shift/d:1;
      U[i]=loop[i][0]+x*c; V[i]=loop[i][1]+y*c;
    }
    [X,U]=[U,X]; [Y,V]=[V,Y];
  }
  const out=Array.from(X,(x,i)=>[x,Y[i]]); out.push(out[0]);
  return out;
}

/* hatch lines over mask at angle; returns segments in pixel coords */
function hatch(mask, W, H, spacingPx, angDeg){
  const a=angDeg*Math.PI/180, ca=Math.cos(a), sa=Math.sin(a);
  // direction d=(ca,sa), normal n=(-sa,ca)
  const corners=[[0,0],[W,0],[0,H],[W,H]];
  const ns=corners.map(([x,y])=>-sa*x+ca*y), ds=corners.map(([x,y])=>ca*x+sa*y);
  const nMin=Math.min(...ns), nMax=Math.max(...ns), dMin=Math.min(...ds), dMax=Math.max(...ds);
  const segs=[]; const step=0.5;
  for(let n=nMin+spacingPx/2; n<nMax; n+=spacingPx){
    let inRun=false, s0=null, last=null;
    for(let d=dMin; d<=dMax; d+=step){
      const x=ca*d - sa*n, y=sa*d + ca*n;
      const xi=x|0, yi=y|0;
      const v = (x>=0&&y>=0&&xi<W&&yi<H) ? mask[yi*W+xi] : 0;
      if(v && !inRun){ inRun=true; s0=[x,y]; }
      if(!v && inRun){ inRun=false; segs.push([s0,last]); }
      if(v) last=[x,y];
    }
    if(inRun) segs.push([s0,last]);
  }
  return segs;
}

/* ---------- sources -> mask / vectors ---------- */
const RES = 10; // px per mm for raster work
function maskFromCanvas(ctx, W, H, thr, inv, grey){
  const d=ctx.getImageData(0,0,W,H).data; const m=new Uint8Array(W*H);
  for(let i=0;i<W*H;i++){
    const a=d[i*4+3]/255; const g=(0.299*d[i*4]+0.587*d[i*4+1]+0.114*d[i*4+2])*a + 255*(1-a);
    let dark = g<thr; if(inv) dark=!dark; m[i]=dark?1:0; if(grey) grey[i]=inv?g-thr:thr-g;
  }
  return m;
}

function buildText(wmm){
  const text=$('txt').value.replace(/\s+$/,''); if(!text) return null;
  const lines=text.split('\n'); const font=`${$('weight').value} 200px "${$('font').value}"`;
  const c=document.createElement('canvas'), x=c.getContext('2d'); x.font=font;
  let maxW=0, asc=0, desc=0;
  for(const l of lines){ const m=x.measureText(l||' '); maxW=Math.max(maxW, m.actualBoundingBoxLeft+m.actualBoundingBoxRight); asc=Math.max(asc,m.actualBoundingBoxAscent); desc=Math.max(desc,m.actualBoundingBoxDescent); }
  const lh=200*1.15; const pad=20;
  const srcW=maxW+pad*2, srcH=asc+desc+lh*(lines.length-1)+pad*2;
  const scale = (wmm*RES)/maxW; const W=Math.round(srcW*scale), H=Math.round(srcH*scale);
  if(W*H>9e6) return {error:'Kresba je příliš velká na zpracování. Zmenši šířku.'};
  c.width=W; c.height=H; x.fillStyle='#fff'; x.fillRect(0,0,W,H); x.scale(scale,scale);
  x.font=font; x.fillStyle='#000'; x.textBaseline='alphabetic';
  lines.forEach((l,i)=>{ const m=x.measureText(l||' '); x.fillText(l, pad+m.actualBoundingBoxLeft, pad+asc+i*lh); });
  const whole=trimmedRaster(c, W, H, 128, false); if(whole.error||!colorsOn()) return whole;
  const layers=[];
  lines.forEach((l,i)=>{ if(!l.trim()) return;
    x.setTransform(1,0,0,1,0,0); x.fillStyle='#fff'; x.fillRect(0,0,W,H); x.scale(scale,scale); x.fillStyle='#000';
    x.fillText(l, pad+x.measureText(l).actualBoundingBoxLeft, pad+asc+i*lh);
    const r=trimmedRaster(c, W, H, 128, false, whole.box); if(r.error) return;
    const n=layers.length; layers.push({key:'radek'+n,color:LINE_COLORS[n%LINE_COLORS.length],line:i+1,mask:r.mask,at:r.at}); });
  return {layers, W:whole.W, H:whole.H, w:whole.W/RES, h:whole.H/RES};
}
function buildImage(wmm){
  if(!imageEl) return null;
  const W=Math.round(wmm*RES), H=Math.round(W*imageEl.naturalHeight/imageEl.naturalWidth);
  if(W*H>9e6) return {error:'Kresba je příliš velká na zpracování. Zmenši šířku.'};
  const c=document.createElement('canvas'); c.width=W; c.height=H; const x=c.getContext('2d');
  x.fillStyle='#fff'; x.fillRect(0,0,W,H); x.drawImage(imageEl,0,0,W,H);
  return trimmedRaster(c, W, H, num('thr'), $('inv').checked);
}
function trimmedRaster(c, W, H, thr, inv, box){
  const grey=new Float32Array(W*H), m=maskFromCanvas(c.getContext('2d'), W, H, thr, inv, grey);
  let x0=W,y0=H,x1=-1,y1=-1;
  for(let y=0;y<H;y++) for(let x=0;x<W;x++) if(m[y*W+x]){ if(x<x0)x0=x; if(x>x1)x1=x; if(y<y0)y0=y; if(y>y1)y1=y; }
  if(x1<0) return {error:'V obrázku nic tmavého není. Zkus posunout práh.'};
  if(box) [x0,y0,x1,y1]=box;
  const tw=x1-x0+1, th=y1-y0+1, t=new Uint8Array(tw*th);
  for(let y=0;y<th;y++) t.set(m.subarray((y+y0)*W+x0,(y+y0)*W+x0+tw), y*tw);
  // the trimmed-off neighbours are still needed at the edges
  const at=(x,y)=>{ x+=x0; y+=y0; return x<0||y<0||x>=W||y>=H ? -128 : grey[y*W+x]; };
  return {mask:t, W:tw, H:th, at, box:[x0,y0,x1,y1]};
}
/* Grey edge averaged with its neighbours: a soft edge gives the exact place of the line. Thin lines keep their own value. */
const softEdge=at=>(x,y)=>{
  const own=at(x,y); let s=0;
  for(let i=-1;i<=1;i++) for(let j=-1;j<=1;j++) s+=at(x+i,y+j)*(2-Math.abs(i))*(2-Math.abs(j));
  s/=16; return (s>0)===(own>0) ? s : own;
};
function rasterToPaths(r){
  const paths=[]; const toMm=([x,y])=>[x/RES, (r.H-y)/RES];
  if($('outline').checked){
    for(const loop of contours(r.mask, r.W, r.H, r.at&&softEdge(r.at))) paths.push(rdp((r.at?smoothLoop(loop,0.3,40):smoothLoop(loop,0.7,20)).map(toMm), 0.01));
  }
  if($('fill').checked){
    const sp=Math.max(0.1,num('pen'))*RES;
    for(const [a,b] of hatch(r.mask, r.W, r.H, sp, -num('hang'))) paths.push([toMm(a),toMm(b)]);
  }
  return {paths, w:r.W/RES, h:r.H/RES};
}

/* SVG: sample geometry in root user space */
function parseSvg(text){
  // The file is untrusted: keep only plain shapes, no scripts, handlers, links or styles that load anything
  const parsed=new DOMParser().parseFromString(text,'image/svg+xml').documentElement;
  if(!parsed||parsed.localName!=='svg') return {error:'Soubor neobsahuje SVG.'};
  const KEEP=new Set(['svg','g','path','line','polyline','polygon','rect','circle','ellipse','defs','clipPath','mask','symbol','marker','pattern','use','style']);
  for(const el of [...parsed.querySelectorAll('*')]) if(!KEEP.has(el.localName)) el.remove();
  for(const el of [parsed,...parsed.querySelectorAll('*')]) for(const at of [...el.attributes])
    if(/^on/i.test(at.localName) || (at.localName==='href' && !at.value.startsWith('#')) || /url\(\s*['"]?(?!#)/i.test(at.value)) el.removeAttributeNode(at);
  for(const st of parsed.querySelectorAll('style')) if(/@import|url\(/i.test(st.textContent)) st.remove();
  const box=document.createElement('div');
  box.style.cssText='position:absolute;left:-10000px;top:0;width:1000px;height:1000px;opacity:0;pointer-events:none';
  const root=box.appendChild(document.importNode(parsed,true)); document.body.appendChild(box);
  if(!root.getScreenCTM()){ box.remove(); return {error:'Soubor neobsahuje SVG.'}; }
  let bb; try{ bb=root.getBBox(); }catch(e){ bb={width:100,height:100}; }
  const rootInv=root.getScreenCTM().inverse();
  const span=Math.max(bb.width,bb.height)||100; const step=span/800;
  const strokes=[], fills=[], colors=[];
  for(const el of root.querySelectorAll('path,line,polyline,polygon,rect,circle,ellipse')){
    if(el.closest('defs,clipPath,mask,symbol,marker,pattern')) continue;
    const cs=getComputedStyle(el); if(cs.display==='none'||cs.visibility==='hidden') continue;
    let L; try{ L=el.getTotalLength(); }catch(e){ continue; }
    if(!(L>0)) continue;
    const m=rootInv.multiply(el.getScreenCTM());
    const n=Math.min(20000, Math.ceil(L/step)+1);
    const pts=[]; let prevRaw=null; let cur=[];
    const st=L/(n-1);
    for(let i=0;i<n;i++){
      const p=el.getPointAtLength(Math.min(L,i*st));
      if(prevRaw && Math.hypot(p.x-prevRaw.x,p.y-prevRaw.y)>st*1.6){ if(cur.length>1) pts.push(cur); cur=[]; }
      prevRaw=p;
      cur.push([m.a*p.x+m.c*p.y+m.e, m.b*p.x+m.d*p.y+m.f]);
    }
    if(cur.length>1) pts.push(cur);
    strokes.push(...pts);
    const fillC=['line','polyline'].includes(el.localName)?null:cssColor(cs.fill,cs.fillOpacity), lineC=parseFloat(cs.strokeWidth)===0?null:cssColor(cs.stroke,cs.strokeOpacity);
    for(let i=0;i<pts.length;i++) colors.push(lineC||fillC);
    const hasFill = cs.fill!=='none' && cs.fillOpacity!=='0' && !['line','polyline'].includes(el.tagName.toLowerCase());
    if(hasFill) fills.push({polys:pts, rule:cs.fillRule==='evenodd'?'evenodd':'nonzero', color:fillC});
  }
  box.remove();
  if(!strokes.length) return {error:'V SVG jsem nenašel žádné čáry ani tvary.'};
  let x0=Infinity,y0=Infinity,x1=-Infinity,y1=-Infinity;
  for(const p of strokes) for(const [x,y] of p){ if(x<x0)x0=x; if(x>x1)x1=x; if(y<y0)y0=y; if(y>y1)y1=y; }
  return {strokes, fills, colors, bbox:{x0,y0,x1,y1}};
}
function buildSvg(wmm){
  if(!svgDoc) return null; if(svgDoc.error) return svgDoc;
  const {x0,y0,x1,y1}=svgDoc.bbox; const bw=(x1-x0)||1, bh=(y1-y0)||1;
  const s=wmm/bw, hmm=bh*s; const tr=([x,y])=>[(x-x0)*s, (y1-y)*s];
  const paths=[];
  if($('outline').checked) for(const p of svgDoc.strokes) paths.push(rdp(p.map(tr),0.01));
  if($('fill').checked && svgDoc.fills.length){
    const W=Math.max(1,Math.round(wmm*RES)), H=Math.max(1,Math.round(hmm*RES));
    if(W*H>9e6) return {error:'Kresba je příliš velká na zpracování. Zmenši šířku.'};
    const c=document.createElement('canvas'); c.width=W; c.height=H; const x=c.getContext('2d');
    x.fillStyle='#fff'; x.fillRect(0,0,W,H); x.fillStyle='#000';
    for(const f of svgDoc.fills){
      const P=new Path2D();
      for(const poly of f.polys){ poly.forEach(([px,py],i)=>{ const X=(px-x0)*s*RES, Y=(py-y0)*s*RES; i?P.lineTo(X,Y):P.moveTo(X,Y); }); P.closePath(); }
      x.fill(P, f.rule);
    }
    const m=maskFromCanvas(x,W,H,128,false);
    // shrink fill by half a pen width so hatch ends sit inside the outline
    const sp=Math.max(0.1,num('pen'))*RES;
    for(const [a,b] of hatch(m,W,H,sp,-num('hang'))) paths.push([[a[0]/RES,(H-a[1])/RES],[b[0]/RES,(H-b[1])/RES]]);
  }
  return {paths, w:wmm, h:hmm};
}
/* ---------- photo ---------- */
const PRES=5; // px per mm for photo work
function boxBlur(a,W,H,r){
  if(r<1) return a;
  const t=new Float32Array(W*H), o=new Float32Array(W*H), n=2*r+1;
  for(let y=0;y<H;y++){ let acc=0; const row=y*W;
    for(let x=-r;x<=r;x++) acc+=a[row+Math.min(W-1,Math.max(0,x))];
    for(let x=0;x<W;x++){ t[row+x]=acc/n; acc+=a[row+Math.min(W-1,x+r+1)]-a[row+Math.max(0,x-r)]; } }
  for(let x=0;x<W;x++){ let acc=0;
    for(let y=-r;y<=r;y++) acc+=t[Math.min(H-1,Math.max(0,y))*W+x];
    for(let y=0;y<H;y++){ o[y*W+x]=acc/n; acc+=t[Math.min(H-1,y+r+1)*W+x]-t[Math.max(0,y-r)*W+x]; } }
  return o;
}
function photoDarkness(wmm, spacing){
  if(!photoEl) return null;
  const iw=photoEl.naturalWidth, ih=photoEl.naturalHeight;
  const cl=(num('pcl')||0)/100, cr=(num('pcr')||0)/100, ct=(num('pct')||0)/100, cb=(num('pcb')||0)/100;
  const sx=iw*cl, sy=ih*ct, sw=iw*(1-cl-cr), sh=ih*(1-ct-cb);
  if(sw<10||sh<10) return {error:'Ořez je příliš velký, z fotky nic nezbylo.'};
  const W=Math.max(2,Math.round(wmm*PRES)), H=Math.max(2,Math.round(W*sh/sw));
  if(W*H>6e6) return {error:'Kresba je příliš velká na zpracování. Zmenši šířku.'};
  const c=document.createElement('canvas'); c.width=W; c.height=H; const x=c.getContext('2d');
  x.fillStyle='#fff'; x.fillRect(0,0,W,H); x.drawImage(photoEl,sx,sy,sw,sh,0,0,W,H);
  const px=x.getImageData(0,0,W,H).data, d=new Float32Array(W*H);
  const k=(num('pcontrast')||100)/100, b=(num('pbright')||0)/100;
  for(let i=0;i<W*H;i++){
    let v=(0.299*px[i*4]+0.587*px[i*4+1]+0.114*px[i*4+2])/255;
    v=(v-0.5)*k+0.5+b; d[i]=1-Math.min(1,Math.max(0,v));
  }
  return {d:boxBlur(d,W,H,Math.max(1,Math.round(spacing*PRES/3))),W,H};
}
function buildPhoto(wmm){
  const sp=Math.max(0.3,num('pspace')||1.2);
  const g=photoDarkness(wmm,sp); if(!g||g.error) return g;
  const {d,W,H}=g, toMm=([x,y])=>[x/PRES,(H-y)/PRES], paths=[];
  if($('pstyle').value==='hatch'){
    const n=Math.min(5,Math.max(1,Math.round(num('ptones')||4))), angs=[45,-45,0,90,22.5];
    for(let k=1;k<=n;k++){
      const t=k/(n+1), m=new Uint8Array(W*H);
      for(let i=0;i<W*H;i++) m[i]=d[i]>t?1:0;
      for(const [a,b] of hatch(m,W,H,sp*PRES,-angs[k-1])) paths.push([toMm(a),toMm(b)]);
    }
  }else{
    const stepPx=0.15*PRES, rowPx=sp*PRES;
    for(let y0=rowPx/2; y0<H; y0+=rowPx){
      let cur=null, phase=0; const yi=Math.min(H-1,Math.round(y0));
      for(let x=0;x<=W-1;x+=stepPx){
        const dk=d[yi*W+Math.min(W-1,Math.round(x))];
        if(dk<0.06){ if(cur&&cur.length>1) paths.push(rdp(cur,0.03)); cur=null; continue; }
        const lambda=(3-2.3*dk)*PRES;            // wavelength: 3 mm light -> 0.7 mm dark
        phase+=2*Math.PI*stepPx/lambda;
        const amp=dk*rowPx*0.48;
        (cur||(cur=[])).push(toMm([x, y0+amp*Math.sin(phase)]));
      }
      if(cur&&cur.length>1) paths.push(rdp(cur,0.03));
    }
  }
  if(!paths.length) return {error:'Z fotky nevyšly žádné čáry. Sniž jas nebo zvyš kontrast.'};
  return {paths, w:W/PRES, h:H/PRES};
}

function buildTest(){
  const s=30; return {paths:[[[0,0],[s,0],[s,s],[0,s],[0,0]], [[s/2-5,s/2],[s/2+5,s/2]], [[s/2,s/2-5],[s/2,s/2+5]]], w:s, h:s};
}

/* ---------- ordering ---------- */
function order(paths){
  if(paths.length>400) return orderGrid(paths);
  const left=paths.slice(); const out=[]; let px=0, py=0;
  while(left.length){
    let bi=0, bd=Infinity, rev=false;
    for(let i=0;i<left.length;i++){
      const p=left[i], a=p[0], b=p[p.length-1];
      const da=(a[0]-px)**2+(a[1]-py)**2; if(da<bd){bd=da;bi=i;rev=false;}
      const db=(b[0]-px)**2+(b[1]-py)**2; if(db<bd){bd=db;bi=i;rev=true;}
    }
    let p=left.splice(bi,1)[0]; if(rev) p=p.slice().reverse();
    out.push(p); const e=p[p.length-1]; px=e[0]; py=e[1];
  }
  return out;
}

function orderGrid(paths){
  // greedy nearest-endpoint ordering using a spatial grid (fast for thousands of strokes)
  const C=4, n=paths.length, used=new Uint8Array(n), grid=new Map();
  const key=(gx,gy)=>gx*65536+gy;
  const add=(i,pt,end)=>{ const k=key(Math.floor(pt[0]/C),Math.floor(pt[1]/C)); (grid.get(k)||grid.set(k,[]).get(k)).push(i*2+end); };
  paths.forEach((p,i)=>{ add(i,p[0],0); add(i,p[p.length-1],1); });
  let minX=Infinity,minY=Infinity,maxX=-Infinity,maxY=-Infinity;
  for(const p of paths) for(const q of [p[0],p[p.length-1]]){ if(q[0]<minX)minX=q[0]; if(q[0]>maxX)maxX=q[0]; if(q[1]<minY)minY=q[1]; if(q[1]>maxY)maxY=q[1]; }
  const maxR=Math.ceil(Math.max(maxX-minX,maxY-minY)/C)+2;
  const out=[]; let px=minX, py=minY;
  for(let done=0; done<n; done++){
    const gx=Math.floor(px/C), gy=Math.floor(py/C); let best=-1, bd=Infinity;
    for(let r=0;r<=maxR;r++){
      for(let dx=-r;dx<=r;dx++) for(let dy=-r;dy<=r;dy++){
        if(Math.max(Math.abs(dx),Math.abs(dy))!==r) continue;
        const cell=grid.get(key(gx+dx,gy+dy)); if(!cell) continue;
        for(const e of cell){ const i=e>>1; if(used[i]) continue;
          const p=paths[i], q=(e&1)?p[p.length-1]:p[0]; const dd=(q[0]-px)**2+(q[1]-py)**2;
          if(dd<bd){bd=dd;best=e;} }
      }
      if(best>=0 && Math.sqrt(bd)<=r*C) break;
    }
    const i=best>>1; used[i]=1; let p=paths[i]; if(best&1) p=p.slice().reverse();
    out.push(p); const e=p[p.length-1]; px=e[0]; py=e[1];
  }
  return out;
}

