/* ---------- simulace pohybu hlavy (okno_5) ---------- */
/* Cista cast (bez DOM): rozbor souboru, jizda domu, mezery mezi obrysy. Zkouší se v node: module.exports. */
const SIMX=(()=>{
/* ==== ROZMERY (z modelu na internetu). Souradnice mm: X doprava, Y dozadu, 0/0 = levy predni roh podlozky. ==== */
/*SIMD:BEGIN*/
/* Rozměry: sim/rozmery.json (CAD OpenCentauri, X=x_cad+309.36, Y=y_cad-30.10); přední sloupky = řez CAD ve výšce hlavy a držáku (z 289..372), jen přední lem Y<-40; rám dvířek z projektu rámu */
const SIMD={"unc":1,"room":{"x0":-67.5,"x1":328.5,"y0":-75,"y1":352.9,"nof":1},"head":[{"n":"hlava","p":[33.2,45.5,34.2,44.7,34.7,31.1,33.7,-34.8,25.6,-37.7,-18.7,-37.7,-26.5,-34.9,-27.0,-34.4,-27.2,-27.9,-27.7,0.1,-27.5,44.7,-26.5,45.5]}],"holders":{"v4":{"tip":[-22.4,-32.8],"parts":[{"n":"kryt a držák v4","p":[2.4,-42.1,25.3,-42.1,25.2,-41.8,26.2,-40.8,31.3,-40.8,34.8,-37.3,34.8,25.5,33.8,26.7,19.7,26.7,19.6,11.5,18.6,10.4,11.7,10.5,7.7,6.5,7.7,-6.2,7.2,-6.8,7.2,-8.3,6.2,-9.3,5.4,-8.5,-2.2,-8.5,-11.4,-8.5,-12.4,-7.5,-12.4,25.4,-12.7,25.8,-12.7,26.7,-26.8,26.7,-26.8,26.5,-27.8,25.5,-27.8,-21.7,-27.2,-22.6,-27.2,-30.9,-26.1,-30.9,-24.2,-28.9,-22.9,-28.9,-21.8,-30.0,-17.7,-35.7,-18.8,-36.8,-23.8,-36.8,-23.8,-39.6,-18.7,-39.6,-17.7,-40.8,-2.7,-40.8,-1.6,-41.9,2.2,-41.9]},{"n":"tužka","p":[-18.4,-32.9,-18.6,-31.5,-19.3,-30.2,-20.4,-29.3,-21.7,-28.9,-23.1,-28.9,-24.5,-29.3,-25.5,-30.2,-26.2,-31.5,-26.5,-32.9,-26.2,-34.2,-25.5,-35.5,-24.5,-36.4,-23.1,-36.9,-21.7,-36.9,-20.4,-36.4,-19.3,-35.5,-18.6,-34.2],"tool":1}]},"fix":{"tip":[-22.4,-33.2],"parts":[{"n":"kryt a držák v4","p":[2.4,-42.1,25.3,-42.1,25.2,-41.8,26.2,-40.8,31.3,-40.8,34.8,-37.3,34.8,25.5,33.8,26.7,19.7,26.7,19.6,11.5,18.6,10.4,11.7,10.5,7.7,6.5,7.7,-6.2,7.2,-6.8,7.2,-8.3,6.2,-9.3,5.4,-8.5,-2.2,-8.5,-11.4,-8.5,-12.4,-7.5,-12.4,25.4,-12.7,25.8,-12.7,26.7,-26.8,26.7,-26.8,26.5,-27.8,25.5,-27.8,-21.7,-27.2,-22.6,-27.2,-30.9,-26.1,-30.9,-24.2,-28.9,-22.9,-28.9,-21.8,-30.0,-17.7,-35.7,-18.8,-36.8,-23.8,-36.8,-23.8,-39.6,-18.7,-39.6,-17.7,-40.8,-2.7,-40.8,-1.6,-41.9,2.2,-41.9]},{"n":"fix","p":[-18.1,-33.2,-18.3,-31.7,-19.1,-30.4,-20.2,-29.4,-21.7,-28.9,-23.2,-28.9,-24.6,-29.4,-25.8,-30.4,-26.5,-31.7,-26.8,-33.2,-26.5,-34.7,-25.8,-36.0,-24.6,-37.0,-23.2,-37.5,-21.7,-37.5,-20.2,-37.0,-19.1,-36.0,-18.3,-34.7],"tool":1}]}},"post":[{"n":"přední sloupek vlevo","p":[-43.5,-40.0,-29.2,-40.1,-28.6,-50.2,-45.0,-50.4,-48.0,-49.6,-48.2,-49.1,-44.5,-50.1,-28.9,-49.8,-29.4,-48.8,-29.8,-40.4,-42.5,-40.4]},{"n":"přední sloupek vpravo","p":[304.2,-40.1,289.4,-40.8,289.8,-46.1,299.2,-46.1,299.8,-50.1,305.2,-50.1,309.0,-49.1,308.8,-49.6,305.8,-50.4,299.5,-50.4,298.8,-46.4,289.5,-46.4,289.1,-46.0,289.1,-40.5,290.5,-40.0]}],"draw":[{"n":"stěrač","p":[167.7,259.9,179.7,259.9,179.7,273.7,167.7,273.7]},{"n":"odpadní zásobník","p":[166,259.9,197.6,259.9,197.6,284.9,166,284.9]}],"blocks":[-29.5,290.5],"doors":{"open":[],"closed":[{"n":"dvířka","p":[-44.6,-53.1,312.4,-53.1,312.4,-47.1,-44.6,-47.1]}],"frame":[{"n":"dvířka s rámem","p":[-44.6,-71.1,312.4,-71.1,312.4,-65.1,-44.6,-65.1]},{"n":"stojka rámu vlevo","p":[-44.6,-51.1,-29.8,-51.1,-29.8,-64.1,-33.8,-68.1,-43.1,-68.1,-44.6,-66.6]},{"n":"závěs rámu vlevo","p":[-29.8,-51.1,-26.1,-51.1,-26.1,-55.4,-29.8,-55.4]},{"n":"stojka rámu vpravo","p":[312.4,-51.1,300.7,-51.1,300.7,-68.1,310.9,-68.1,312.4,-66.6]},{"n":"lišta rámu vpravo","p":[300.7,-51.1,299.1,-51.1,295.3,-47.3,289.8,-47.3,289.8,-63.1,300.7,-63.1]}]}};
/*SIMD:END*/
/* ==== stroj (cc/cfg/machine.cfg + shared-macros.cfg homing_override); zrychleni se nepocita ==== */
const MC={hv:80,retY:30,retX:20,xmin:-2,xmax:256,ymin:-2,ymax:265,maxV:500,zV:20,zlift:5,zhome:6,home:[128,128],ramp:.5,ask:2,sweepX:245,sweepX0:5};
const PH=['Najíždí domů','Přejíždí','Kreslí','Odjíždí','Zvedá tužku','Spouští tužku','Čeká','Čeká na potvrzení'];
/* ---- geometrie: mnohouhelniky jako ploche pole [x0,y0,x1,y1,...] ---- */
const ptSeg=(px,py,ax,ay,bx,by)=>{const dx=bx-ax,dy=by-ay,l=dx*dx+dy*dy;let t=l?((px-ax)*dx+(py-ay)*dy)/l:0;t=t<0?0:t>1?1:t;const x=ax+t*dx-px,y=ay+t*dy-py;return Math.sqrt(x*x+y*y)};
const inside=(P,x,y)=>{let c=false;const n=P.length>>1;for(let i=0,j=n-1;i<n;j=i++){const xi=P[2*i],yi=P[2*i+1],xj=P[2*j],yj=P[2*j+1];if((yi>y)!==(yj>y)&&x<(xj-xi)*(y-yi)/(yj-yi)+xi)c=!c}return c};
const bnd=(P,x,y)=>{let d=1e9;const n=P.length>>1;for(let i=0;i<n;i++){const j=(i+1)%n,q=ptSeg(x,y,P[2*i],P[2*i+1],P[2*j],P[2*j+1]);if(q<d)d=q}return d};
const ori=(ax,ay,bx,by,cx,cy)=>(bx-ax)*(cy-ay)-(by-ay)*(cx-ax);
/* mezera mezi dvema mnohouhelniky; zaporna = prekryv (priblizne: nejhlubsi vrchol uvnitr druheho) */
function gap(A,B){
 const na=A.length>>1,nb=B.length>>1;let d=1e9,cr=false;
 for(let i=0;i<na;i++){const i2=(i+1)%na,ax=A[2*i],ay=A[2*i+1],cx=A[2*i2],cy=A[2*i2+1];
  for(let j=0;j<nb;j++){const j2=(j+1)%nb,bx=B[2*j],by=B[2*j+1],ex=B[2*j2],ey=B[2*j2+1];
   let q=ptSeg(ax,ay,bx,by,ex,ey);if(q<d)d=q;q=ptSeg(bx,by,ax,ay,cx,cy);if(q<d)d=q;
   if(!cr&&ori(ax,ay,cx,cy,bx,by)*ori(ax,ay,cx,cy,ex,ey)<0&&ori(bx,by,ex,ey,ax,ay)*ori(bx,by,ex,ey,cx,cy)<0)cr=true}}
 const inA=inside(B,A[0],A[1]),inB=inside(A,B[0],B[1]);
 if(!cr&&!inA&&!inB)return d;
 return -(depth(A,B)||.001)}
/* hloubka pronikuti: nejmensi posun podel normaly nejake hrany (presne pro vypukle tvary, jinak priblizne) */
function depth(A,B){let best=1e9;
 for(const P of[A,B]){const n=P.length>>1;for(let i=0;i<n;i++){const j=(i+1)%n;let nx=P[2*j+1]-P[2*i+1],ny=P[2*i]-P[2*j],l=Math.hypot(nx,ny);if(!l)continue;nx/=l;ny/=l;
  let a0=1e9,a1=-1e9,b0=1e9,b1=-1e9;
  for(let k=0;k<A.length;k+=2){const v=A[k]*nx+A[k+1]*ny;if(v<a0)a0=v;if(v>a1)a1=v}
  for(let k=0;k<B.length;k+=2){const v=B[k]*nx+B[k+1]*ny;if(v<b0)b0=v;if(v>b1)b1=v}
  const o=Math.min(a1-b0,b1-a0);if(o<best)best=o}}
 return best<1e9?best:0}
const bbox=P=>{let a=1e9,b=1e9,c=-1e9,e=-1e9;for(let i=0;i<P.length;i+=2){if(P[i]<a)a=P[i];if(P[i]>c)c=P[i];if(P[i+1]<b)b=P[i+1];if(P[i+1]>e)e=P[i+1]}return[a,b,c,e]};
const rect=(a,b,c,d)=>new Float64Array([a,b,c,b,c,d,a,d]);
/* ---- prekazky ---- */
function obstacles(M){
 const r=M.room,B=300,part=(n,p)=>({n,p:p instanceof Float64Array?p:new Float64Array(p)}),
  W=[['L','Vlevo','vlevo',part('levá stěna',rect(r.x0-B,-B,r.x0,B))],['R','Vpravo','vpravo',part('pravá stěna',rect(r.x1,-B,r.x1+B,B))],
     ['B','Vzadu','vzadu',part('zadní stěna',rect(-B,r.y1,B,r.y1+B))],['F','Vpředu','vpředu',part('přední hrana',rect(-B,r.y0-B,B,r.y0))]].filter(w=>!(r.nof&&w[0]==='F'));
 const o=W.map(([id,label,where,p])=>({id,label,where,parts:[p]}));
 if(M.post&&M.post.length)o.push({id:'P',label:'Přední sloupek',where:'u předního sloupku',only:'kryt a držák v4',parts:M.post.map(w=>part(w.n,w.p))});
 const D=[['open','Dvířka','u dvířek'],['closed','Dvířka','u dvířek'],['frame','Dvířka s rámem','u rámu dvířek']];
 D.forEach(([k,label,where],i)=>o.push({id:'D'+i,door:i,label,where,parts:(M.doors[k]||[]).map(w=>part(w.n,w.p))}));
 o.forEach(x=>x.parts.forEach(q=>q.bb=bbox(q.p)));
 return o}
/* pohyblive obrysy relativne k tryske: hlava + drzak (posunuty o offx/offy) */
function movers(M,hk,off){
 const H=M.holders[hk]||M.holders.v4,m=[];
 for(const q of M.head)m.push({n:q.n,p:Float64Array.from(q.p)});
 for(const q of H.parts){const p=Float64Array.from(q.p);if(q.tool)for(let i=0;i<p.length;i+=2){p[i]+=off[0]-H.tip[0];p[i+1]+=off[1]-H.tip[1]}m.push({n:q.n,p,tool:q.tool})}
 let bb=[1e9,1e9,-1e9,-1e9];for(const q of m){const b=bbox(q.p);bb=[Math.min(bb[0],b[0]),Math.min(bb[1],b[1]),Math.max(bb[2],b[2]),Math.max(bb[3],b[3])]}
 return{parts:m,bb}}
/* ---- rozbor souboru ---- */
function* parseG(text,o){
 const A={t0:[],d:[],x0:[],y0:[],x1:[],y1:[],z0:[],z1:[],k:[],pen:[]},note={},unk={};
 let x=MC.home[0],y=MC.home[1],z=0,f=3000,t=0,pen=0,stage=0,last='',homeIdx=-1,ins=-1,n=0;
 const push=(k,nx,ny,nz,d,p)=>{A.t0.push(t);A.d.push(d);A.x0.push(x);A.y0.push(y);A.x1.push(nx);A.y1.push(ny);A.z0.push(z);A.z1.push(nz);A.k.push(k);A.pen.push(p);x=nx;y=ny;z=nz;t+=d;n++};
 const move=(nx,ny,nz,v,k)=>{const dx=nx-x,dy=ny-y,dz=nz-z,L=Math.hypot(dx,dy,dz);if(L<1e-9)return;v=Math.min(v,MC.maxV);let d=L/v;if(dz&&Math.abs(dz)/d>MC.zV)d=Math.abs(dz)/MC.zV;
  if(k===undefined)k=stage===0?0:((!o.servo||pen)&&Math.max(z,nz)<=o.zdraw+1e-6?2:1);push(k,nx,ny,nz,d,k===2?1:0)};
 const hom=(ax)=>{ // G28 jedne osy: najet, odjet, znovu pomalu (Klipper)
  const a=ax==='Y'?[1,MC.ymin,MC.retY]:[0,MC.xmax,-MC.retX];const P=(c)=>ax==='Y'?[x,c]:[c,y];
  let p=P(a[1]);move(p[0],p[1],z,MC.hv,0);if(ax==='Y'&&homeIdx<0)homeIdx=n-1;
  p=P(a[1]+a[2]);move(p[0],p[1],z,MC.hv,0);p=P(a[1]);move(p[0],p[1],z,MC.hv/2,0)};
 const g28=(par)=>{const all=!/[XYZ]/.test(par),has=c=>all||par.includes(c);
  move(x,y,z+MC.zlift,MC.zV,0);
  if(has('Y'))hom('Y');if(has('X'))hom('X');if(has('X')&&has('Y'))hom('Y');
  if(has('Z')){move(MC.home[0],MC.home[1],z,100,0);push(0,x,y,0,MC.zhome,0)}};
 const L=text.split('\n');
 for(let li=0;li<L.length;li++){if((li&4095)===4095)yield;let s=L[li];if(!s)continue;
  if(s.charCodeAt(0)===59){if(s.startsWith(';LAYER:0'))stage=1;continue}
  const c=s.indexOf(';');if(c>0)s=s.slice(0,c);s=s.trim();if(!s)continue;
  const w=s.split(' '),cmd=w[0];
  if(cmd==='G1'||cmd==='G0'){let nx=x,ny=y,nz=z;for(let i=1;i<w.length;i++){const v=parseFloat(w[i].slice(1));if(!isFinite(v))continue;const l=w[i][0];if(l==='X')nx=v;else if(l==='Y')ny=v;else if(l==='Z')nz=v;else if(l==='F')f=v}
   move(nx,ny,nz,f/60)}
  else if(cmd==='G4'){const p=parseFloat((w.find(q=>q[0]==='P')||'P0').slice(1))/1000||0;if(p>0)push(6,x,y,z,p,pen&&z<=o.zdraw+1e-6?1:0)}
  else if(cmd==='G28')g28(s.slice(3));
  else if(o.servo&&cmd===o.up&&cmd){pen=0;push(4,x,y,z,MC.ramp,0)}
  else if(o.servo&&cmd===o.down&&cmd){push(5,x,y,z,MC.ramp,0);pen=1}
  else if(cmd==='PAUSE_BASE'){note[n]=last;if(homeIdx>=0&&!stage&&ins<0)ins=n;push(7,x,y,z,MC.ask,pen)}
  else if(cmd==='RESPOND'){const m=/action:prompt_begin (.*?)"?$/.exec(s);if(m)last=m[1]}
  else if(/^(M400|M220|M221|M140|M104|M106|M84|M82|M83|G90|G21|SET_GCODE_VARIABLE|SET_DISPLAY_TEXT|SET_VELOCITY_LIMIT|RESET_VELOCITY_LIMIT)$/.test(cmd));
  else unk[cmd]=(unk[cmd]||0)+1;}
 let lastD=-1;for(let i=0;i<n;i++)if(A.k[i]===2)lastD=i;
 if(lastD>=0)for(let i=lastD+1;i<n;i++)if(A.k[i]===1)A.k[i]=3;
 const F=a=>Float64Array.from(a);
 return{n,t0:F(A.t0),d:F(A.d),x0:F(A.x0),y0:F(A.y0),x1:F(A.x1),y1:F(A.y1),z0:F(A.z0),z1:F(A.z1),k:Uint8Array.from(A.k),pen:Uint8Array.from(A.pen),note,total:t,unknown:unk,homeIdx,ins,lines:L.length}}
const runSync=g=>{let r;while(!(r=g.next()).done);return r.value};
const parse=(t,o)=>runSync(parseG(t,o));
const segAt=(S,t)=>{let a=0,b=S.n-1;while(a<b){const m=(a+b+1)>>1;if(S.t0[m]<=t)a=m;else b=m-1}return a};
function stateAt(S,t){if(!S.n)return{x:MC.home[0],y:MC.home[1],z:0,k:0,pen:0,i:0,f:0};t=Math.max(0,Math.min(S.total,t));const i=segAt(S,t),f=S.d[i]>0?Math.min(1,(t-S.t0[i])/S.d[i]):1;
 return{i,f,x:S.x0[i]+(S.x1[i]-S.x0[i])*f,y:S.y0[i]+(S.y1[i]-S.y0[i])*f,z:S.z0[i]+(S.z1[i]-S.z0[i])*f,k:S.k[i],pen:S.pen[i]}}
/* bez serva se tuzka nasazuje az pri potvrzeni po najeti domu, do te doby na hlave neni; se servem je v drzaku porad (-1) */
const insertAt=S=>S.ins;
/* ---- nejmensi mezera po cele draze (krok <= 1 mm, koncove body presne, hustou drahu retezime po 0,5 mm) ---- */
function* clearance(S,obs,mv,opt){
 opt=opt||{};const res=obs.map(o=>({o,gap:1e9,t:0,x:0,y:0,k:0,part:'',mover:''}));
 const tmp=mv.parts.map(q=>new Float64Array(q.p.length)),bw=mv.bb;let cnt=0,evals=0,lx=-1e9,ly=-1e9;
 const ins=insertAt(S);let now=0;
 const at=(px,py,t,k)=>{
  const x0=px+bw[0],y0=py+bw[1],x1=px+bw[2],y1=py+bw[3];let moved=false;evals++;
  for(const r of res){if(!r.o.parts.length)continue;
   for(const q of r.o.parts){const b=q.bb,gx=Math.max(0,b[0]-x1,x0-b[2]),gy=Math.max(0,b[1]-y1,y0-b[3]);const lb=Math.hypot(gx,gy);if(lb>0&&lb>=r.gap)continue;
    if(!moved){mv.parts.forEach((m,i)=>{const a=m.p,c=tmp[i];for(let j=0;j<a.length;j+=2){c[j]=a[j]+px;c[j+1]=a[j+1]+py}});moved=true}
    for(let i=0;i<tmp.length;i++){if(mv.parts[i].tool&&now<ins)continue;if(r.o.only&&mv.parts[i].n!==r.o.only)continue;const g=gap(tmp[i],q.p);if(g<r.gap){r.gap=g;r.t=t;r.x=px;r.y=py;r.k=k;r.part=q.n;r.mover=mv.parts[i].n}}}}
  lx=px;ly=py};
 if(S.n&&!opt.skipHome&&!opt.onlyHome)at(S.x0[0],S.y0[0],0,0);
 for(let i=0;i<S.n;i++){now=i;const k=S.k[i];if(k>3||(opt.skipHome&&k===0)||(opt.onlyHome&&k!==0))continue;
  const dx=S.x1[i]-S.x0[i],dy=S.y1[i]-S.y0[i],len=Math.hypot(dx,dy);if(len<1e-9)continue;
  const nx=S.k[i+1]!==k||i===S.n-1,steps=Math.max(1,Math.ceil(len));
  for(let j=1;j<=steps;j++){const f=j/steps,px=S.x0[i]+dx*f,py=S.y0[i]+dy*f;
   if(j===steps&&nx||Math.hypot(px-lx,py-ly)>=.5)at(px,py,S.t0[i]+S.d[i]*f,k);
   if((++cnt&2047)===0)yield}}
 if(opt.sweepHome&&!opt.skipHome&&S.homeIdx>=0){ // pred prvnim G28 Y neni znamo X: cela predni caru
  now=0;const hi=S.homeIdx,t=S.t0[hi]+S.d[hi];for(let x=MC.sweepX0;x<=MC.sweepX;x+=1){at(x,MC.ymin,t,0);if((++cnt&2047)===0)yield}}
 res.evals=evals;return res}
/* souhrn: nejmensi mezera pro kazdy stav dvirek (spolecne prekazky + skupina dvirek) */
function summary(res,sel,margin){
 const com=res.filter(r=>r.o.door===undefined),dr=res.filter(r=>r.o.door!==undefined);
 const pick=a=>a.reduce((m,r)=>r.gap<m.gap?r:m,{gap:1e9});
 const out=[0,1,2].map(i=>{const r=pick(com.concat(dr.filter(d=>d.o.door===i)));return{door:i,r,verdict:r.gap<0?'hit':r.gap<margin?'tight':'ok'}});
 return{out,list:com.concat(dr.filter(d=>d.o.door===sel)),worst:out[sel]}}
return{SIMD,MC,PH,parseG,gap,inside,rect,obstacles,movers,parse,segAt,stateAt,insertAt,clearance,summary,runSync,bbox}})();
if(typeof module!=='undefined')module.exports=SIMX;
/* ---------- obrazovka (potrebuje stranku: $, num, tr, lang, gcode, placed ...) ---------- */
(()=>{
if(typeof $==='undefined'||typeof gcode!=='function')return;
const {SIMD,MC,PH}=SIMX;let M=SIMD;
const T=s=>tr(s),F=(s,o)=>{s=T(s);for(const k in o)s=s.replace('{'+k+'}',o[k]);return s};
const nf=v=>{v=v<10?Math.floor(v*10+1e-9)/10:Math.floor(v+1e-9);const s=String(v);return lang()==='cs'?s.replace('.',','):s};
const clk=s=>{s=Math.round(s);return Math.floor(s/60)+':'+String(s%60).padStart(2,'0')};
const DN=['otevřená','zavřená','zavřená s rámem'],PHW=['při najíždění domů','při přejezdu','při kreslení','při odjezdu','při zvedání tužky','při spouštění tužky','při čekání','při čekání na potvrzení'];
const PHK=[0,1,2,3,4,5,6,7];
let view='prev',S=null,res=null,sum=null,mv=null,cfg=null,obs=null,job=null,dirty=true,tmr=null,t=0,play=false,speed=5,raf=0,lastTs=0,busy=false,margin=3,sig='',ZOOM=null,dim=null;
const cv=$('simc'),g=cv.getContext('2d'),mk=()=>document.createElement('canvas'),LB=mk(),LF=mk(),LI=mk(),gb=LB.getContext('2d'),gf=LF.getContext('2d'),gi=LI.getContext('2d');
const V=n=>getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const sel=()=>+$('simdoor').value||0;
/* ---- vypocet ---- */
function runJob(gen,done){let dead=false;const step=()=>{if(dead)return;const t0=performance.now();let r;while(performance.now()-t0<8){r=gen.next();if(r.done){done(r.value);return}}setTimeout(step,0)};setTimeout(step,0);return()=>{dead=true}}
function compute(){
 if(job)job();dirty=false;busy=true;ui();
 const P={};let t0=performance.now(),text='';
 try{text=gcode()}catch(e){text=''}
 P.gcode=performance.now()-t0;const servo=$('mode').value==='servo';
 cfg={servo,up:$('cup').value,down:$('cdown').value,zdraw:num('zdraw')||3,off:[num('offx')||0,num('offy')||0],hk:$('tool').value==='fix'?'fix':'v4'};
 margin=Math.max(3,M.unc||0);let bytes=text.length,hash=2166136261;for(let i=0;i<text.length;i++)hash=Math.imul(hash^text.charCodeAt(i),16777619)>>>0;
 job=runJob((function*(){
  t0=performance.now();const S2=yield*SIMX.parseG(text,cfg);P.parse=performance.now()-t0;t0=performance.now();
  const o2=SIMX.obstacles(M),m2=SIMX.movers(M,cfg.hk,cfg.off);const R=yield*SIMX.clearance(S2,o2,m2,{sweepHome:true});P.clear=performance.now()-t0;
  return{S2,o2,m2,R,P}})(),
  r=>{job=null;busy=false;S=r.S2;obs=r.o2;mv=r.m2;res=r.R;sum=SIMX.summary(res,sel(),margin);t=Math.min(t,S.total);
   window.__sim={ip,placed:()=>placed,paperBox:()=>typeof paperSize==='function'?paperSize():null,LI,LF,view:()=>VW,X:SIMX,obs,mv,margin,S,res,sum,perf:r.P,bytes,hash,cfg,text,get busy(){return busy},get t(){return t},set t(v){seek(v)},setView,setDoor:i=>{$('simdoor').value=i;recalc()},zoom:z=>{ZOOM=z;fit();paint()},unknown:S.unknown,M};
   layers();ui();paint()})}
function sched(){if(view!=='sim'){dirty=true;return}clearTimeout(tmr);tmr=setTimeout(compute,250)}
/* ---- kresleni ---- */
function wbox(){const r=M.room;let a=r.x0-10,b=r.y0-10,c=r.x1+10,d=r.y1+10;
 for(const o of obs||[])if(o.door!==undefined||o.id==='P')for(const q of o.parts){a=Math.min(a,q.bb[0]-6);b=Math.min(b,q.bb[1]-6);c=Math.max(c,q.bb[2]+6);d=Math.max(d,q.bb[3]+6)}
 return[a,b,c,d]}
let VW={s:1,x:0,y:0,d:1,box:[0,0,1,1]};
function fit(){const w=cv.parentElement,d=window.devicePixelRatio||1,cw=Math.max(200,w.clientWidth-28),ch=Math.max(160,w.clientHeight-28);
 cv.style.width=cw+'px';cv.style.height=ch+'px';cv.style.left='14px';cv.style.top='14px';
 for(const c of[cv,LB,LF,LI]){c.width=Math.round(cw*d);c.height=Math.round(ch*d)}
 const b=ZOOM?[ZOOM[0]-ZOOM[2]/2,ZOOM[1]-ZOOM[2]*ch/cw/2,ZOOM[0]+ZOOM[2]/2,ZOOM[1]+ZOOM[2]*ch/cw/2]:wbox(),s=Math.min(cv.width/(b[2]-b[0]),cv.height/(b[3]-b[1]));
 VW={s,d,box:b,x:(cv.width-s*(b[2]-b[0]))/2,y:(cv.height-s*(b[3]-b[1]))/2};layers()}
const X_=x=>VW.x+(x-VW.box[0])*VW.s,Y_=y=>VW.y+(VW.box[3]-y)*VW.s;
function poly(c,P,dx,dy){c.beginPath();for(let i=0;i<P.length;i+=2)i?c.lineTo(X_(P[i]+dx),Y_(P[i+1]+dy)):c.moveTo(X_(P[0]+dx),Y_(P[1]+dy));c.closePath()}
const FONT='-apple-system,BlinkMacSystemFont,"Helvetica Neue",Arial,sans-serif';
function pill(c,txt,x,y,col){const d=VW.d;c.font=`600 ${10.5*d}px ${FONT}`;const w=c.measureText(txt).width+8*d,h=15*d;c.fillStyle='rgba(255,250,244,.9)';c.beginPath();c.roundRect(x-w/2,y-h/2,w,h,4*d);c.fill();c.fillStyle=col||'#25201e';c.textAlign='center';c.textBaseline='middle';c.fillText(txt,x,y+.5*d)}
function layers(){
 if(!obs)return;const d=VW.d,W=LB.width,H=LB.height,ink=V('--ink')||'#25201e',mu=V('--muted')||'#423731',coral=V('--coral'),ochre=V('--ochre'),teal=V('--teal');
 gb.setTransform(1,0,0,1,0,0);gb.clearRect(0,0,W,H);gb.setLineDash([]);gb.lineJoin='round';
 const r=M.room;poly(gb,SIMX.rect(r.x0,r.y0,r.x1,r.y1),0,0);gb.fillStyle=V('--inner')||'rgba(255,250,245,.4)';gb.fill();gb.strokeStyle=mu;gb.lineWidth=2*d;gb.stroke();
 const ds=sel();
 for(const q of M.draw||[]){poly(gb,q.p,0,0);gb.fillStyle='rgba(153,99,0,.22)';gb.fill();gb.strokeStyle=ochre;gb.lineWidth=1.2*d;gb.stroke()}
 for(const o of obs){if(o.id==='P'||(o.door!==undefined&&o.door===ds))for(const q of o.parts){poly(gb,q.p,0,0);gb.fillStyle='rgba(164,60,39,.22)';gb.fill();gb.strokeStyle=coral;gb.lineWidth=1.5*d;gb.stroke()}}
 // bed
 gb.beginPath();gb.rect(X_(0),Y_(256),256*VW.s,256*VW.s);gb.fillStyle='#fffaf4';gb.fill();
 for(let i=0;i<=256;i+=10){gb.strokeStyle=i%50===0?'#cdbdab':'#e9dfd3';gb.lineWidth=d;gb.beginPath();gb.moveTo(X_(i),Y_(0));gb.lineTo(X_(i),Y_(256));gb.moveTo(X_(0),Y_(i));gb.lineTo(X_(256),Y_(i));gb.stroke()}
 gb.strokeStyle=ink;gb.lineWidth=1.5*d;gb.strokeRect(X_(0),Y_(256),256*VW.s,256*VW.s);
 gb.fillStyle=mu;gb.font=`${10*d}px ${FONT}`;gb.textAlign='center';gb.textBaseline='alphabetic';for(let i=0;i<=250;i+=50)gb.fillText(i,X_(i),Y_(0)+12*d);
 if(typeof paperSize==='function'){const ps=paperSize(),ax=num('paperx'),ay=num('papery');if(ps&&isFinite(ax)&&isFinite(ay)){gb.fillStyle='rgba(9,100,79,.08)';gb.fillRect(X_(ax),Y_(ay+ps[1]),ps[0]*VW.s,ps[1]*VW.s);gb.strokeStyle='#09644f';gb.lineWidth=1.5*d;gb.strokeRect(X_(ax),Y_(ay+ps[1]),ps[0]*VW.s,ps[1]*VW.s)}}
 // labels of the fixed parts (only where there is room)
 const lab=(txt,x,y,col)=>{if(VW.s>.55*d)pill(gb,T(txt),X_(x),Y_(y),col)};
 for(const q of M.draw||[])if(q.n==='stěrač')lab('stěrač',173.7,q.p[5]+7,'#996300');
 for(const o of obs){if(o.door===ds&&o.parts[0]){const b=o.parts[0].bb;lab(o.parts.length>1||ds===2?'rám dvířek':'dvířka',(b[0]+b[2])/2,b[1]-7,'#a43c27')}}
 if(VW.s>.7*d)lab('▼ vpředu',128,r.y0+8,'#423731');
 // faint path + (ink is reset)
 gf.setTransform(1,0,0,1,0,0);gf.clearRect(0,0,W,H);gf.lineJoin=gf.lineCap='round';gf.strokeStyle='rgba(37,32,30,.28)';gf.lineWidth=Math.max(d,(num('pen')||.5)*VW.s);gf.beginPath();
 if(S){const ox=cfg.off[0],oy=cfg.off[1];let px=1e9,py=1e9;for(let i=0;i<S.n;i++)if(S.k[i]===2){if(S.x0[i]!==px||S.y0[i]!==py)gf.moveTo(X_(S.x0[i]+ox),Y_(S.y0[i]+oy));gf.lineTo(X_(S.x1[i]+ox),Y_(S.y1[i]+oy));px=S.x1[i];py=S.y1[i]}}
 gf.stroke();inkIdx=0;gi.setTransform(1,0,0,1,0,0);gi.clearRect(0,0,W,H)}
let inkIdx=0;
function inkTo(i,f){ // drawn strokes: whole segments below i, plus the part of segment i
 if(i<inkIdx){inkIdx=0;gi.clearRect(0,0,LI.width,LI.height)}
 gi.lineJoin=gi.lineCap='round';gi.strokeStyle='#25201e';gi.lineWidth=Math.max(VW.d*1.3,(num('pen')||.5)*VW.s);gi.beginPath();let px=1e9,py=1e9,any=false;
 const ox=cfg.off[0],oy=cfg.off[1];for(let j=inkIdx;j<i;j++)if(S.k[j]===2){if(S.x0[j]!==px||S.y0[j]!==py)gi.moveTo(X_(S.x0[j]+ox),Y_(S.y0[j]+oy));gi.lineTo(X_(S.x1[j]+ox),Y_(S.y1[j]+oy));px=S.x1[j];py=S.y1[j];any=true}
 if(any)gi.stroke();inkIdx=i;
 }
function inkPart(i,f){const ox=cfg.off[0],oy=cfg.off[1];
 if(S.k[i]===2&&f>0){g.strokeStyle='#25201e';g.lineWidth=gi.lineWidth;g.lineCap='round';g.beginPath();const e=ip(i,f);g.moveTo(X_(S.x0[i]+ox),Y_(S.y0[i]+oy));g.lineTo(X_(e[0]),Y_(e[1]));g.stroke()}}
const ip=(i,f)=>[S.x0[i]+(S.x1[i]-S.x0[i])*f+cfg.off[0],S.y0[i]+(S.y1[i]-S.y0[i])*f+cfg.off[1]]; // pencil point on segment i
function paint(){
 if(view!=='sim')return;const W=cv.width,H=cv.height,d=VW.d;g.setTransform(1,0,0,1,0,0);g.clearRect(0,0,W,H);
 g.drawImage(LB,0,0);g.drawImage(LF,0,0);if(!S||!mv){return}
 const st=SIMX.stateAt(S,t);inkTo(st.i,st.f);g.drawImage(LI,0,0);inkPart(st.i,st.f);
 const ink=V('--ink')||'#25201e',teal=V('--teal'),ochre=V('--ochre'),coral=V('--coral'),ox=cfg.off[0],oy=cfg.off[1];
 // head (semi transparent), holder, servo
 const hasPen=st.i>=SIMX.insertAt(S);
 mv.parts.forEach((q,i)=>{if(q.tool&&!hasPen)return;const hd=i<M.head.length;poly(g,q.p,st.x,st.y);g.fillStyle=hd?'rgba(120,100,90,.16)':/servo|páčka/.test(q.n)?'rgba(9,100,79,.22)':'rgba(153,99,0,.24)';g.fill();g.strokeStyle=hd?mu_():/servo|páčka/.test(q.n)?teal:ochre;g.lineWidth=1.4*d;g.stroke()});
 // pose with the least room (also when it comes from the home check at an unknown start X): dashed outline of the holder
 const wr=sum&&sum.worst.r;if(wr&&wr.gap<1e8){mv.parts.forEach((q,i)=>{if(i>=M.head.length&&!(q.tool&&wr.k===0)){poly(g,q.p,wr.x,wr.y);g.setLineDash([5*d,4*d]);g.strokeStyle=coral;g.lineWidth=1.6*d;g.stroke();g.setLineDash([])}});
  if(VW.s>.4*d)pill(g,T('nejmenší místo'),X_(wr.x+M.holders.v4.parts[0].p[0]),Y_(wr.y-46),'#a43c27')}
 // nearest obstacle part (chosen state) highlighted when close
 const cur=nearest(st.x,st.y,hasPen);if(cur&&cur.g<margin*2){poly(g,cur.q.p,0,0);g.strokeStyle=coral;g.lineWidth=2.4*d;g.stroke()}
 const nx=X_(st.x),ny=Y_(st.y),px=X_(st.x+ox),py=Y_(st.y+oy);
 if(hasPen){g.setLineDash([3*d,3*d]);g.strokeStyle=mu_();g.lineWidth=d;g.beginPath();g.moveTo(nx,ny);g.lineTo(px,py);g.stroke();g.setLineDash([])}
 g.beginPath();g.arc(nx,ny,4*d,0,7);g.fillStyle=ink;g.fill();g.strokeStyle='#fffaf4';g.lineWidth=1.2*d;g.stroke();
 if(hasPen){g.beginPath();g.arc(px,py,5*d,0,7);if(st.pen){g.fillStyle=teal;g.fill();g.strokeStyle='#fffaf4';g.lineWidth=1.4*d;g.stroke()}else{g.fillStyle='rgba(255,250,244,.85)';g.fill();g.strokeStyle=teal;g.lineWidth=2*d;g.stroke()}}
 if(VW.s>.4*d){const gp=Math.hypot(px-nx,py-ny);pill(g,T('tryska'),nx+(gp>30*d?(px<nx?24:-24)*d:26*d),ny-(gp>30*d?0:13*d));if(hasPen)pill(g,T($('tool').value==='fix'?'fix':'tužka'),px+(gp>30*d?(px<nx?-24:24)*d:-26*d),py+(gp>30*d?0:13*d),'#09644f')}
 info(st,cur)}
const mu_=()=>V('--muted')||'#423731';
function nearest(x,y,hasPen){if(!obs||!mv)return null;const A=mv.parts.filter(q=>hasPen||!q.tool).map(q=>{const p=Float64Array.from(q.p);for(let i=0;i<p.length;i+=2){p[i]+=x;p[i+1]+=y}return p});let b=null;
 for(const o of obs){if(o.door!==undefined&&o.door!==sel())continue;for(const q of o.parts){const bb=q.bb;if(bb[0]>x+80||bb[2]<x-80||bb[1]>y+80||bb[3]<y-80)continue;for(const P of A){const gg=SIMX.gap(P,q.p);if(!b||gg<b.g)b={g:gg,q,o}}}}return b}
/* ---- ovladani a texty ---- */
function info(st,cur){const ph=T(PH[st.k]);let ph2=ph;if(st.k===7)ph2+=S.note[st.i]?': '+S.note[st.i]:'';
 $('simPh').textContent=ph2;$('simPos').textContent=F('Tryska X {a} Y {b} · Tužka X {c} Y {d} mm',{a:st.x.toFixed(1),b:st.y.toFixed(1),c:(st.x+cfg.off[0]).toFixed(1),d:(st.y+cfg.off[1]).toFixed(1)})+(cur?' · '+F('Nejblíž: {a} {b}',{a:T(cur.q.n),b:cur.g<0?T('narazí'):nf(cur.g)+' mm'}):'');
 $('simTm').textContent=clk(t)+' / '+clk(S.total);const s=$('simT');if(document.activeElement!==s||!s.matches(':active'))s.value=S.total?Math.round(t/S.total*1000):0;s.setAttribute('aria-valuetext',clk(t)+' '+T('z')+' '+clk(S.total)+', '+ph)}
function seek(v){t=Math.max(0,Math.min(S?S.total:0,v));paint()}
function stop(){play=false;cancelAnimationFrame(raf);ui()}
function tick(ts){if(!play)return;const dt=Math.min(.1,(ts-lastTs)/1000);lastTs=ts;t+=dt*speed;if(t>=S.total){t=S.total;play=false}paint();ui();if(play)raf=requestAnimationFrame(tick)}
function go(){if(!S)return;if(t>=S.total)t=0;play=true;lastTs=performance.now();raf=requestAnimationFrame(tick);ui()}
function ui(){const b=$('simPlay');b.textContent=play?T('Pozastavit'):T('Přehrát');b.disabled=!S;
 $('vwPrev').setAttribute('aria-pressed',view==='prev');$('vwSim').setAttribute('aria-pressed',view==='sim');$('vwSeg').setAttribute('aria-label',T('Zobrazení'));
 $('simT').setAttribute('aria-label',T('Čas simulace'));$('simSpd').setAttribute('aria-label',T('Rychlost'));$('simdoorL').textContent=T('Dvířka');
 [...$('simdoor').options].forEach((o,i)=>o.textContent=T(DN[i]));
 $('simSpd').querySelectorAll('button').forEach(x=>x.setAttribute('aria-pressed',+x.dataset.v===speed));
 $('simRst').textContent=T('Znovu od začátku');$('simDt').firstElementChild.textContent=T('Odstupy podle modelu');
 if(busy||!sum){$('simVerd').textContent=T('Počítám…');$('simVerd').className='simverd';return}
 const w=sum.worst,r=w.r,wh=T(PHW[PHK[r.k]]);let txt,cl;
 if(w.verdict==='hit'){txt=F('Narazí: {a} {b}, chybí {c} mm',{a:T(r.part),b:wh,c:Math.ceil(-r.gap)});cl='hit'}
 else if(w.verdict==='tight'){txt=F('Těsné: {a} mm {b}, {c}',{a:nf(r.gap),b:T(r.o.where),c:wh});cl='tight'}
 else{txt=F('Celý soubor projde bez nárazu, nejméně místa: {a} mm {b}',{a:nf(r.gap),b:T(r.o.where)});cl='ok'}
 $('simVerd').textContent=txt+' '+T('(podle modelu)')+(M.prov?' '+T('Předběžné rozměry.'):'');$('simVerd').className='simverd '+cl;
 const CL=$('simCl');CL.textContent='';
 for(const r2 of sum.list){if(r2.gap>1e8)continue;const gg=r2.gap,k=gg<0?'hit':gg<margin?'tight':'ok',b=document.createElement('button');b.type='button';b.className='chip '+k;
  b.textContent=gg<0?F('{a}: narazí, chybí {b} mm',{a:T(r2.o.label),b:Math.ceil(-gg)}):F('{a} {b} mm, {c}',{a:T(r2.o.label),b:nf(gg),c:T(k==='ok'?'volno':'těsně')});
  b.title=T(r2.part)+' '+wh_(r2);b.onclick=()=>{stop();seek(r2.t)};CL.appendChild(b)}
 const tb=$('simTb');tb.textContent='';const hr=tb.insertRow(),rr=tb.insertRow();
 sum.out.forEach((o,i)=>{const h=document.createElement('th');h.scope='col';h.textContent=T(DN[i]);hr.appendChild(h);const c=rr.insertCell(),gg=o.r.gap;c.className=o.verdict+(i===sel()?' on':'');
  c.textContent=gg>1e8?T('žádná překážka'):gg<0?F('narazí, chybí {a} mm',{a:Math.ceil(-gg)}):F('{a} mm {b}, {c}',{a:nf(gg),b:T(o.r.o.where),c:T(o.verdict==='ok'?'volno':'těsně')})});
 const tk=$('simTk');tk.textContent='';if(S.total)for(const r2 of sum.list){if(r2.gap>1e8)continue;const m=document.createElement('i'),k=r2.gap<0?'hit':r2.gap<margin?'tight':'ok';m.className=k+(r2===r?' w':'');m.style.setProperty('--p',r2.t/S.total);tk.appendChild(m)}
 $('simMg').textContent=F('Těsně = méně než {a} mm (nejistota rozměrů).',{a:nf(margin)})+' '+F('Najíždění domů se počítá z polohy hlavy X {a} až {b} mm. Před spuštěním posuň hlavu zhruba doprostřed. Horní rám tiskárny simulace nehlídá.',{a:MC.sweepX0,b:MC.sweepX});ui2()}
const wh_=r=>T(PHW[PHK[r.k]]);
function ui2(){}
function recalc(){if(res){sum=SIMX.summary(res,sel(),margin);layers();ui();paint()}}
function setView(v){view=v;const sim=v==='sim';$('bed').hidden=sim;cv.hidden=!sim;document.querySelector('.legend').hidden=sim;$('simbar').hidden=!sim;
 if(sim){fit();if(dirty||!S)compute();else{ui();paint()}}else{stop();ui()}
 window.dispatchEvent(new Event('resize'))}
$('vwPrev').onclick=()=>setView('prev');$('vwSim').onclick=()=>setView('sim');
$('simPlay').onclick=()=>play?stop():go();
$('simRst').onclick=()=>{t=0;go()};
$('simT').oninput=e=>{stop();if(S)seek(e.target.value/1000*S.total)};
$('simSpd').onclick=e=>{const b=e.target.closest('button');if(b){speed=+b.dataset.v;ui()}};
$('simdoor').onchange=()=>{recalc();save()};
$('lang').addEventListener('change',()=>{ui();dirty=true;if(view==='sim')sched()});
window.addEventListener('skinchange',()=>{if(view==='sim'){layers();paint()}});
if(window.ResizeObserver)new ResizeObserver(()=>{if(view==='sim'){fit();paint()}}).observe(cv.parentElement);
$('simDt').open=innerHeight>=820&&innerWidth>=1000;
// the page refreshes after every change of the drawing, paper, holder or mode: recompute from the real file
{const r0=refresh;refresh=function(){r0.apply(this,arguments);sched()}}
ui();
})();
