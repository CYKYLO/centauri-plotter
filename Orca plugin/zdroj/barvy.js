
/* ---------- colours: one layer per pen, the file stops between them ---------- */
const INK='#25201e', MAXC=8;
const LINE_COLORS=['#1c1c1c','#1f4fbf','#c62828','#2e7d32','#7b3fa0','#d9730d','#00838f','#8d5524'];
let edits={}, ranks=null, editsFor='', placedLayer=[];
const colorsOn=()=>$('colors').checked && ['text','image','svg'].includes(srcType);
const hex=c=>'#'+c.map(v=>Math.max(0,Math.min(255,Math.round(v))).toString(16).padStart(2,'0')).join('');
const rgbOf=h=>[1,3,5].map(i=>parseInt(h.slice(i,i+2),16));
const lumOf=h=>{ const [r,g,b]=rgbOf(h); return .299*r+.587*g+.114*b; };
// "rgb(r, g, b)" of a computed style -> [r,g,b]; null when nothing is painted; gradients and patterns count as black
function cssColor(s, opacity){
  if(!s || s==='none' || parseFloat(opacity)===0) return null;
  const m=/^rgba?\(([^)]+)\)/.exec(s); if(!m) return [0,0,0];
  const v=m[1].split(/[\s,\/]+/).filter(Boolean).map(parseFloat); return v.length>3&&v[3]===0?null:v.slice(0,3);
}
function colorName(h){
  const [r,g,b]=rgbOf(h).map(v=>v/255), mx=Math.max(r,g,b), mn=Math.min(r,g,b), l=(mx+mn)/2, d=mx-mn, s=d?d/(1-Math.abs(2*l-1)):0;
  if(l>.93) return 'bílá'; if(l<.12) return 'černá'; if(d<.1||s<.15) return l<.25?'černá':'šedá';
  let H=(mx===r?((g-b)/d+6)%6:mx===g?(b-r)/d+2:(r-g)/d+4)*60;
  if(H<15||H>=345) return l>.7?'růžová':l<.2?'hnědá':'červená';
  if(H<42) return l<.42?'hnědá':'oranžová'; if(H<70) return l<.3?'hnědá':'žlutá';
  if(H<165) return 'zelená'; if(H<195) return 'tyrkysová'; if(H<255) return 'modrá'; if(H<290) return 'fialová'; return 'růžová';
}
/* joins the nearest colours (Ward) until at most max are left and none is a mere speck; items {c:[r,g,b], n:weight, ids:[]} */
function mergeColors(items, max, speck){
  const a=items.map(o=>({c:o.c.slice(),n:o.n,ids:o.ids.slice()})), all=a.reduce((s,o)=>s+o.n,0);
  const dist=(p,q)=>(p.c[0]-q.c[0])**2+(p.c[1]-q.c[1])**2+(p.c[2]-q.c[2])**2;
  const join=(i,j)=>{ const p=a[i], q=a[j], n=p.n+q.n; p.c=p.c.map((v,k)=>(v*p.n+q.c[k]*q.n)/n); p.n=n; p.ids.push(...q.ids); a.splice(j,1); };
  while(a.length>1){
    const small=a.findIndex(o=>o.n<all*speck);
    let bi=-1,bj=-1,bd=Infinity;
    for(let i=0;i<a.length;i++) for(let j=i+1;j<a.length;j++){
      if(small>=0){ if(i!==small&&j!==small) continue; const d=dist(a[i],a[j]); if(d<bd){bd=d;bi=i;bj=j;} }
      else { const d=dist(a[i],a[j])*a[i].n*a[j].n/(a[i].n+a[j].n); if(d<bd){bd=d;bi=i;bj=j;} }
    }
    if(small<0 && a.length<=max) break;
    join(bi,bj);
  }
  return a;
}
const maxColors=()=>Math.min(MAXC,Math.max(2,Math.round(num('maxcol'))||4));
/* picture -> one mask per colour */
function buildImageColors(wmm){
  if(!imageEl) return null;
  const W=Math.round(wmm*RES), H=Math.round(W*imageEl.naturalHeight/imageEl.naturalWidth), N=W*H;
  if(N>9e6) return {error:'Kresba je příliš velká na zpracování. Zmenši šířku.'};
  const c=document.createElement('canvas'); c.width=W; c.height=H; const x=c.getContext('2d');
  x.fillStyle='#fff'; x.fillRect(0,0,W,H); x.drawImage(imageEl,0,0,W,H);
  const d=x.getImageData(0,0,W,H).data, thr=num('thr'), inv=$('inv').checked, ink=new Uint8Array(N);
  let x0=W,y0=H,x1=-1,y1=-1;
  for(let i=0;i<N;i++){
    const r=d[i*4],g=d[i*4+1],b=d[i*4+2],mx=Math.max(r,g,b),mn=Math.min(r,g,b);
    if(mx-mn>60 || (inv?mx>=thr:mn<thr)){ ink[i]=1; const px=i%W, py=(i-px)/W; if(px<x0)x0=px; if(px>x1)x1=px; if(py<y0)y0=py; if(py>y1)y1=py; }
  }
  if(x1<0) return {error:'V obrázku nic tmavého není. Zkus posunout práh.'};
  // the colour is read inside the shapes; blurred edges only take it over from there
  const near=(i,j)=>Math.abs(d[i*4]-d[j*4])<24&&Math.abs(d[i*4+1]-d[j*4+1])<24&&Math.abs(d[i*4+2]-d[j*4+2])<24;
  const inside=new Uint8Array(N); let nInk=0,nIn=0;
  for(let y=0;y<H;y++) for(let q=0;q<W;q++){ const i=y*W+q; if(!ink[i]) continue; nInk++;
    if(q&&y&&q<W-1&&y<H-1&&ink[i-1]&&ink[i+1]&&ink[i-W]&&ink[i+W]&&near(i,i-1)&&near(i,i+1)&&near(i,i-W)&&near(i,i+W)){ inside[i]=1; nIn++; } }
  const src=nIn>nInk*0.05?inside:ink, bins=new Map();
  for(let i=0;i<N;i++) if(src[i]){ const k=(d[i*4]>>4)<<8|(d[i*4+1]>>4)<<4|d[i*4+2]>>4; let o=bins.get(k); if(!o) bins.set(k,o=[0,0,0,0]); o[0]+=d[i*4]; o[1]+=d[i*4+1]; o[2]+=d[i*4+2]; o[3]++; }
  const B=[...bins.values()].map(o=>({c:[o[0]/o[3],o[1]/o[3],o[2]/o[3]],n:o[3]})).sort((a,b)=>b.n-a.n);
  const D=(p,q)=>(p[0]-q[0])**2+(p[1]-q[1])**2+(p[2]-q[2])**2;
  const nearest=(C,p)=>{ let bi=0,bd=Infinity; for(let i=0;i<C.length;i++){ const v=D(C[i],p); if(v<bd){bd=v;bi=i;} } return [bi,bd]; };
  let C=[]; for(const b of B) if(!C.length || C.length<24&&nearest(C,b.c)[1]>55*55) C.push(b.c);
  let cnt=[];
  for(let it=0;it<4;it++){ const S=C.map(()=>[0,0,0,0]); for(const b of B){ const s=S[nearest(C,b.c)[0]]; for(let k=0;k<3;k++) s[k]+=b.c[k]*b.n; s[3]+=b.n; } cnt=S.map(s=>s[3]); C=C.map((q,i)=>S[i][3]?[S[i][0]/S[i][3],S[i][1]/S[i][3],S[i][2]/S[i][3]]:q); }
  const G=mergeColors(C.map((q,i)=>({c:q,n:cnt[i],ids:[i]})).filter(o=>o.n), maxColors(), 0.003), pal=G.map(o=>o.c);
  const lab=new Uint8Array(N); let front=[];
  const groupOf=new Uint8Array(C.length); G.forEach((o,g)=>o.ids.forEach(i=>groupOf[i]=g+1));
  const pick=i=>groupOf[nearest(C,[d[i*4],d[i*4+1],d[i*4+2]])[0]]||nearest(pal,[d[i*4],d[i*4+1],d[i*4+2]])[0]+1;
  for(let i=0;i<N;i++) if(src[i]){ lab[i]=pick(i); front.push(i); }
  while(front.length){ const next=[]; for(const i of front){ const q=i%W;
    for(const j of [q?i-1:-1,q<W-1?i+1:-1,i-W,i+W]) if(j>=0&&j<N&&ink[j]&&!lab[j]){ lab[j]=lab[i]; next.push(j); } } front=next; }
  for(let i=0;i<N;i++) if(ink[i]&&!lab[i]) lab[i]=pick(i);
  const tw=x1-x0+1, th=y1-y0+1;
  const layers=pal.map((p,g)=>{ const m=new Uint8Array(tw*th); for(let y=0;y<th;y++) for(let q=0;q<tw;q++) if(lab[(y+y0)*W+q+x0]===g+1) m[y*tw+q]=1; return {key:hex(p),color:hex(p),mask:m}; });
  return {layers, W:tw, H:th, w:tw/RES, h:th/RES};
}
/* SVG -> one layer per painted colour */
function buildSvgColors(wmm){
  if(!svgDoc) return null; if(svgDoc.error) return svgDoc;
  const {x0,y0,x1,y1}=svgDoc.bbox, s=wmm/((x1-x0)||1), hmm=((y1-y0)||1)*s, by=new Map();
  const add=(c,n)=>{ const k=hex(c), o=by.get(k); if(o) o.n+=n; else by.set(k,{c,n,ids:[k]}); };
  svgDoc.strokes.forEach((p,i)=>{ const c=svgDoc.colors[i]; if(c) add(c,pathLen(p)); });
  if(!by.size) return {error:'V SVG jsem nenašel žádné čáry ani tvary.'};
  // white stands for the paper, so it is kept apart from the other colours
  const isWhite=o=>Math.min(...o.c)>235, all=[...by.values()], white=all.filter(isWhite);
  const G=mergeColors(all.filter(o=>!isWhite(o)),maxColors(),0); if(white.length) G.push(mergeColors(white,1,0)[0]);
  const group={}; G.forEach((o,g)=>o.ids.forEach(k=>group[k]=g));
  const layers=G.map(o=>({key:hex(o.c),color:hex(o.c),paths:[]}));
  if($('outline').checked) svgDoc.strokes.forEach((p,i)=>{ const c=svgDoc.colors[i]; if(c) layers[group[hex(c)]].paths.push(rdp(p.map(([x,y])=>[(x-x0)*s,(y1-y)*s]),0.01)); });
  if($('fill').checked && svgDoc.fills.length){
    const W=Math.max(1,Math.round(wmm*RES)), H=Math.max(1,Math.round(hmm*RES));
    if(W*H>9e6) return {error:'Kresba je příliš velká na zpracování. Zmenši šířku.'};
    const c=document.createElement('canvas'); c.width=W; c.height=H; const x=c.getContext('2d');
    x.fillStyle='#fff'; x.fillRect(0,0,W,H);
    // every group has a code colour, a shape on top hides the ones below
    for(const f of svgDoc.fills){
      if(!f.color) continue;
      const v=((group[hex(f.color)]??0)+1)*20, P=new Path2D(); x.fillStyle=`rgb(${v},${255-v},${v})`;
      for(const poly of f.polys){ poly.forEach(([px,py],i)=>{ const X=(px-x0)*s*RES, Y=(py-y0)*s*RES; i?P.lineTo(X,Y):P.moveTo(X,Y); }); P.closePath(); }
      x.fill(P,f.rule);
    }
    const d=x.getImageData(0,0,W,H).data, code=i=>{ const r=d[i*4]; return r===d[i*4+2]&&d[i*4+1]===255-r&&r%20===0?r/20:0; };
    const masks=layers.map(()=>new Uint8Array(W*H));
    for(let i=0;i<W*H;i++){ const g=code(i); if(g>0&&g<=layers.length) masks[g-1][i]=1; }
    const sp=Math.max(0.1,num('pen'))*RES;
    layers.forEach((l,g)=>{ for(const [a,b] of hatch(masks[g],W,H,sp,-num('hang'))) l.paths.push([[a[0]/RES,(H-a[1])/RES],[b[0]/RES,(H-b[1])/RES]]); });
  }
  return {layers, w:wmm, h:hmm};
}
/* order, switched-off colours and own colours chosen in the list */
function arrangeLayers(layers){
  const now=srcType+'|'+layers.map(l=>l.key).sort().join();
  if(now!==editsFor){ editsFor=now; edits={}; ranks=null; }
  if(!ranks){ const a=layers.slice(); if(srcType!=='text') a.sort((p,q)=>lumOf(q.color)-lumOf(p.color)); ranks=a.map(l=>l.key); } // light first, dark ink does not get into a light pen
  for(const l of layers){ const e=edits[l.key]||{}; l.on=e.on??!(srcType!=='text'&&Math.min(...rgbOf(l.color))>235); l.color=e.color||l.color; }
  layers.sort((p,q)=>ranks.indexOf(p.key)-ranks.indexOf(q.key));
  const seen={}; for(const l of layers){ const n=colorName(l.color); seen[n]=(seen[n]||0)+1; l.name=n; l.no=seen[n]; }
  for(const l of layers) if(seen[l.name]<2) l.no=0;
}
const layerName=l=>tr(l.name)+(l.no?' '+l.no:'');
const ascii=s=>s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/[^\x20-\x7e]/g,'').replace(/["|:;]/g,'');
function renderColors(){
  const on=$('colors').checked, can=['text','image','svg'].includes(srcType), box=$('colorlist'); box.textContent='';
  $('colorbox').hidden=!on; $('maxbox').hidden=!(on&&['image','svg'].includes(srcType)); $('nocolor').hidden=!on||can;
  if(!on||!can) return;
  const L=(result.layers||[]).filter(l=>l.paths.length);
  L.forEach((l,i)=>{
    const row=document.createElement('div'); row.className='colrow';
    const chk=Object.assign(document.createElement('input'),{type:'checkbox',checked:l.on}); chk.setAttribute('aria-label',tr('Kreslit')+' '+layerName(l));
    const col=Object.assign(document.createElement('input'),{type:'color',value:l.color}); col.setAttribute('aria-label',tr('Barva náplně')+' '+(i+1));
    const nm=document.createElement('span'); nm.textContent=(srcType==='text'?tr('Řádek')+' '+l.line+': ':'')+layerName(l);
    const up=Object.assign(document.createElement('button'),{type:'button',className:'secondary',textContent:'↑',disabled:!i}); up.setAttribute('aria-label',tr('Kreslit dřív')+' '+layerName(l));
    chk.onchange=()=>{ edits[l.key]={...edits[l.key],on:chk.checked}; place(); };
    col.onchange=()=>{ edits[l.key]={...edits[l.key],color:col.value}; place(); };
    up.onclick=()=>{ const a=ranks.indexOf(l.key), b=ranks.indexOf(L[i-1].key); [ranks[a],ranks[b]]=[ranks[b],ranks[a]]; place(); };
    row.append(chk,col,nm,up); box.append(row);
  });
}
