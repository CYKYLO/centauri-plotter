const BED = 256;
const $ = id => document.getElementById(id);
const PEN = [-22.4,-32.8]; // the one place of the tip from the nozzle (CAD model of holder v4b, pencil 8 mm thick; 7 mm: -32.3)
const HOLDER = 'v4';        // settings are saved under this name; the ones of other holders stay next to them untouched
let oldSettings = {};
// what sits in the groove: a refill in its insert (or a pencil), or a felt pen; each keeps its own tip place, height and line width
const TOOL_IDS=['offx','offy','zdraw','pen'];
const TOOLS={napln:{offx:PEN[0],offy:PEN[1],zdraw:2,pen:0.7}, fix:{offx:PEN[0],offy:-33.2,zdraw:2,pen:0.4}}; // felt pen 8.6 mm straight in the groove
let tools={};
const keepTool=()=>{ tools[$('tool').value]=Object.fromEntries(TOOL_IDS.map(id=>[id,$(id).value])); };
function useTool(t){
  keepTool(); $('tool').value=t;
  const v=tools[t]||TOOLS[t]; for(const id of TOOL_IDS) $(id).value=v[id];
}
const NOZZLE = {x0:5,y0:5}; // with the pencil in, the nozzle stays away from the left and front stops; kontrola.py checks the same
const SAVE_IDS = ['txt','font','weight','w','outline','fill','pen','hang','px','py','paper','paperx','papery','paperw','paperh','mode','cup','cdown','wup','wdown','zdraw','zhop','offx','offy','tool','simdoor','colors','maxcol','vdraw','vtravel','minlen','thr','inv','pstyle','pspace','ptones','pbright','pcontrast','pct','pcb','pcl','pcr','lang','addr'];
let srcType='text', imageEl=null, svgDoc=null, photoEl=null, names={};
let result={paths:[],w:0,h:0}, placed=[], problem=null, saving=false;
const num = id => parseFloat(String($(id).value).replace(',','.'));

/* ---------- languages: Czech is the source text ---------- */
const EN = /*EN*/{};
const lang = () => $('lang').value;
const tr = s => lang()==='en' && EN[s] ? EN[s] : s;
const textNodes=[];
function collectTexts(){
  const w=document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for(let n;(n=w.nextNode());){ const p=n.parentElement.closest('script,style,textarea,#msg,#where,#lang,#font,#head,#reach,#papersize,#paperhint,#colorlist'); const t=n.nodeValue.trim(); if(!p && t && /\p{L}/u.test(t)) textNodes.push([n,t]); }
}
function applyLang(){ document.documentElement.lang=lang(); for(const [n,t] of textNodes) n.nodeValue=n.nodeValue.replace(n.nodeValue.trim(), tr(t)); }

/* ---------- settings ---------- */
// the page bridge of Orca offers only postMessage and onMessage; it may appear a moment after the page starts
let host = null;
const findHost = () => window.orca && typeof window.orca.postMessage==='function' && typeof window.orca.onMessage==='function' ? window.orca : null;
function load(all){
  const own=all&&all[HOLDER]; oldSettings=Object.assign({},all); delete oldSettings[HOLDER];
  const s=own||(all&&all.v3)||all; // first start with v4: address, language and the rest come from v3
  for(const id of SAVE_IDS){ if(!s || !(id in s)) continue; const el=$(id); if(el.type==='checkbox') el.checked=!!s[id]; else el.value=s[id]; }
  if(!TOOLS[$('tool').value]) $('tool').value='napln';
  tools=own&&own.tools?Object.assign({},own.tools):{};
  // settings from another holder: its tip position, heights and servo waits are wrong here, start from the defaults
  if(s && !own){ const v=TOOLS[$('tool').value]; for(const id of TOOL_IDS) $(id).value=v[id]; $('zhop').value=5; $('wup').value=200; $('wdown').value=400; if($('paper').value) paperFront(); }
  // the servo is on the head since 0.12.0: switch older settings to it once, later choices stay
  if(s && !(own&&own.servoSet)) $('mode').value='servo';
  if(s && ['text','test'].includes(s.srcType)) setTab(s.srcType);
}
let saveT=null;
function save(){
  clearTimeout(saveT);
  saveT=setTimeout(()=>{
    const s={srcType,servoSet:1}; for(const id of SAVE_IDS){ const el=$(id); s[id]=el.type==='checkbox'?el.checked:el.value; }
    keepTool(); s.tools=tools;
    const all=Object.assign({},oldSettings,{[HOLDER]:s});
    if(host) host.postMessage({command:'config',data:all});
    else try{ localStorage.setItem('plotter',JSON.stringify(all)); }catch(e){}
  },400);
}
function setTab(t){
  srcType=t;
  document.querySelectorAll('.tabs button').forEach(b=>b.setAttribute('aria-selected', b.dataset.src===t));
  document.querySelectorAll('.pane').forEach(p=>p.hidden = p.dataset.pane!==t);
}
function showMode(){
  const servo=$('mode').value==='servo';
  document.querySelectorAll('.servo').forEach(e=>e.hidden=!servo);
  const isFix=$('tool').value==='fix';
  document.querySelectorAll('.fixonly').forEach(e=>e.hidden=!isFix);
  document.querySelectorAll('#toolsel button').forEach(b=>b.setAttribute('aria-pressed',b.dataset.tool===$('tool').value));
  document.querySelectorAll('.zonly').forEach(e=>e.hidden=servo);
  $('ownbox').hidden=$('paper').value!=='own'; renderColors();
}
