import React,{useState,useMemo,useEffect,useRef,createElement as h} from "react";
import {api} from "./api.js";

const P={search:"M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM21 21l-4.5-4.5",sort:"M3 6h18M6 12h12M10 18h4",layers:"M12 2l10 5-10 5L2 7zM2 17l10 5 10-5M2 12l10 5 10-5",inbox:"M22 12h-6l-2 3h-4l-2-3H2M5.5 5h13L22 12v6a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2v-6z",
bolt:"M13 2L3 14h9l-1 8 10-12h-9z",cal:"M5 4h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2zM16 2v4M8 2v4M3 10h18",alert:"M10.3 3.9L1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0zM12 9v4M12 17h.01",
shield:"M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10zM9 12l2 2 4-4",x:"M18 6L6 18M6 6l12 12",file:"M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8zM14 2v6h6",user:"M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2M12 3a4 4 0 1 0 0 8 4 4 0 0 0 0-8z",clock:"M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20zM12 6v6l4 2",check:"M20 6L9 17l-5-5",upload:"M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M17 8l-5-5-5 5M12 3v12",download:"M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3"};
const Ic=(n,s=20)=>h("svg",{width:s,height:s,viewBox:"0 0 24 24",fill:"none",stroke:"currentColor",strokeWidth:2,strokeLinecap:"round",strokeLinejoin:"round","aria-hidden":true},h("path",{d:P[n]}));
const sod=d=>{const x=new Date(d);x.setHours(0,0,0,0);return x},TODAY=sod(new Date()),dd=d=>Math.round((sod(d)-TODAY)/864e5);
const fmt=(d,o)=>d.toLocaleDateString("en-GB",o),hm=d=>d.getHours()||d.getMinutes()?" "+d.toLocaleTimeString("en-GB",{hour:"2-digit",minute:"2-digit"}):"";
const prio=i=>{const d=dd(i.due);return d<0?"overdue":d<=2?"urgent":d<=7?"soon":"later"};
function useCount(t){const[v,s]=useState(0);useEffect(()=>{let r,st;const f=ts=>{st=st||ts;const p=Math.min((ts-st)/900,1);s(Math.round(t*(1-Math.pow(1-p,3))));if(p<1)r=requestAnimationFrame(f)};r=requestAnimationFrame(f);return()=>cancelAnimationFrame(r)},[t]);return v}
const Kpi=({icon,val,suf="",label,hot})=>h("div",{className:"kpi"+(hot?" hot":"")},h("div",{className:"ico"+(hot?" r":"")},Ic(icon)),h("div",null,h("div",{className:"num"},useCount(val)+suf),h("div",{className:"lab"},label)));
const Ring=({pct})=>{const[m,setM]=useState(false);useEffect(()=>{const t=setTimeout(()=>setM(true),250);return()=>clearTimeout(t)},[]);const c=2*Math.PI*19;
 return h("div",{className:"ring"},h("svg",{width:46,height:46},h("defs",null,h("linearGradient",{id:"g",x1:0,y1:0,x2:1,y2:1},h("stop",{offset:"0",stopColor:"#2563EB"}),h("stop",{offset:"1",stopColor:"#38BDF8"}))),
 h("circle",{cx:23,cy:23,r:19,fill:"none",stroke:"var(--soft)",strokeWidth:5}),h("circle",{cx:23,cy:23,r:19,fill:"none",stroke:"url(#g)",strokeWidth:5,strokeLinecap:"round",strokeDasharray:c,strokeDashoffset:m?c*(1-pct/100):c,style:{transition:"stroke-dashoffset 1.2s cubic-bezier(.2,.8,.2,1)"}})),h("i",null,pct+"%"))};
const rel=i=>{const d=dd(i.due);return d<0?"Overdue":d===0?"Today":d===1?"Tomorrow":fmt(i.due,{weekday:"short",day:"numeric",month:"short"})+hm(i.due)};
const norm=r=>({...r,due:new Date(r.due),conf:r.confidence??0,effort:r.effort_min,done:r.status==="done"});
function Review({data,onClose,onSave,saving}){
 const[rows,setRows]=useState(()=>data.actions.map(a=>({...a,on:!a.review&&!!a.due})));
 const up=(k,p)=>setRows(r=>r.map((x,j)=>j===k?{...x,...p}:x));
 const n=rows.filter(r=>r.on&&r.due).length;
 return h(React.Fragment,null,h("div",{className:"ov",onClick:onClose}),
  h("section",{className:"modal",role:"dialog","aria-label":"Review extracted actions"},
   h("div",{className:"ch"},h("h3",null,"Review before saving"),h("span",{className:"n"},rows.length+" extracted")),
   h("p",{className:"sub",style:{margin:"0 0 12px"}},"Rows with a warning are not pre-selected. Check the quote, fix the date if needed, then save."),
   h("div",{className:"rv"},rows.map((r,k)=>h("div",{key:k,className:"rr"+(r.on?" on":"")},
    h("input",{type:"checkbox",checked:r.on,disabled:!r.due,onChange:e=>up(k,{on:e.target.checked}),"aria-label":"Approve "+r.title}),
    h("div",{style:{minWidth:0}},h("input",{className:"fi",value:r.title,onChange:e=>up(k,{title:e.target.value}),"aria-label":"Title"}),
     h("div",{className:"m"},h("span",null,r.source),r.flags.map(f=>h("span",{key:f,className:"rev"},f.replace(/_/g," ")))),
     h("div",{className:"q sm"},"“"+r.evidence+"”")),
    h("input",{className:"fi dt",type:"datetime-local",value:r.due?r.due.slice(0,16):"",onChange:e=>up(k,{due:e.target.value||null,on:!!e.target.value}),"aria-label":"Due date"})))),
   h("div",{style:{display:"flex",gap:10,justifyContent:"flex-end",marginTop:14}},
    h("button",{className:"btn g",onClick:onClose},"Cancel"),
    h("button",{className:"btn",disabled:!n||saving,onClick:()=>onSave(rows.filter(r=>r.on&&r.due))},saving?"Saving":"Save "+n))))}
function App(){
 const[items,setItems]=useState([]),[q,setQ]=useState(""),[sort,setSort]=useState("urgency"),[flt,setFlt]=useState("all"),[sel,setSel]=useState(null),inp=useRef(),[srv,setSrv]=useState({mode:"demo",blocks:[],unplaced:[],alerts:[]}),[pend,setPend]=useState(null),[busy,setBusy]=useState(false),[toast,setToast]=useState(null),fileRef=useRef();
 const load=async()=>{try{const s=await api.state();setItems(s.items.filter(r=>r.due).map(norm));setSrv({mode:s.mode,blocks:s.blocks.map(b=>({...b,start:new Date(b.start)})),unplaced:s.unplaced.map(u=>({...u,missing:u.missing_blocks})),alerts:s.alerts.map(a=>({t:a.type,when:new Date(a.when),items:a.items}))})}catch(e){setToast("Cannot reach the API. Start it with: uv run uvicorn api:app --reload --port 8000")}};
 useEffect(()=>{load()},[]);
 const run=async fn=>{setBusy(true);try{const d=await fn();const er=(d.errors||[]).map(e=>e.source+": "+e.message).join(" | ");if(!d.actions.length)setToast(er||"No new file to process (already processed or empty).");else{setPend(d);setToast(er||null)}}catch(e){setToast(e.message)}finally{setBusy(false)}};
 const onFiles=e=>{const fd=new FormData();[...e.target.files].forEach(f=>fd.append("files",f));e.target.value="";run(()=>api.extract(fd))};
 const save=async list=>{setBusy(true);try{await api.approve({actions:list.map(r=>({title:r.title,course:r.course,kind:r.kind,due:r.due,confidence:r.confidence,evidence:r.evidence,source:r.source,flags:r.flags})),hashes:pend.hashes});setPend(null);await load()}catch(e){setToast(e.message)}finally{setBusy(false)}};
 useEffect(()=>{const k=e=>{if(e.key==="/"&&document.activeElement!==inp.current){e.preventDefault();inp.current.focus()}if(e.key==="Escape")setSel(null)};window.addEventListener("keydown",k);return()=>window.removeEventListener("keydown",k)},[]);
 const pl=srv,al=srv.alerts;
 const open=items.filter(i=>!i.done),wk=open.filter(i=>dd(i.due)<=7&&i.effort),bad=new Set(pl.unplaced.map(u=>u.id));
 const score=wk.length?Math.round(100*wk.filter(i=>!bad.has(i.id)).length/wk.length):100;
 const view=useMemo(()=>{const n=q.trim().toLowerCase();let L=items.filter(i=>!n||[i.title,i.course,i.source,i.evidence,i.kind].join(" ").toLowerCase().includes(n));
  if(flt==="urgent")L=L.filter(i=>!i.done&&prio(i)==="urgent");if(flt==="review")L=L.filter(i=>!i.done&&i.flags.length);if(flt==="done")L=L.filter(i=>i.done);if(flt==="all")L=L.filter(i=>!i.done);
  const k={urgency:(a,b)=>a.due-b.due,course:(a,b)=>a.course.localeCompare(b.course)||a.due-b.due,source:(a,b)=>a.source.localeCompare(b.source)||a.due-b.due,confidence:(a,b)=>a.conf-b.conf};return[...L].sort(k[sort])},[items,q,sort,flt]);
 const ids=new Set(view.map(i=>i.id)),toggle=async id=>{const it=items.find(i=>i.id===id);try{await api.patch(id,it.done?"todo":"done");await load()}catch(e){setToast(e.message)}};
 const days=[...Array(7)].map((_,k)=>{const d=new Date(TODAY);d.setDate(d.getDate()+k);return d});
 const chip=(k,l,c)=>h("button",{className:"chip "+(c||"")+(flt===k?" on":""),onClick:()=>setFlt(k)},l);
 const cur=sel&&items.find(i=>i.id===sel);
 const TopBtns=h(React.Fragment,null,h("input",{ref:fileRef,type:"file",multiple:true,hidden:true,accept:".txt,.pdf,.docx,.png,.jpg,.jpeg,.webp",onChange:onFiles}),h("button",{className:"tb",onClick:()=>fileRef.current.click(),disabled:busy},Ic("upload",18),busy?"Working":"Add files"),h("a",{className:"tb g",href:"/api/export.ics",download:"lifeos.ics"},Ic("download",18),"Export .ics"));
 const Modal=h(React.Fragment,null,pend&&h(Review,{data:pend,onClose:()=>setPend(null),onSave:save,saving:busy}),toast&&h("div",{className:"toast",role:"status"},h("span",null,toast),h("button",{onClick:()=>setToast(null),"aria-label":"Dismiss"},Ic("x",14))));
 return h("div",{className:"app"},
  h("div",{className:"top"},h("div",{className:"brand"},h("div",{className:"logo"},Ic("layers",22)),h("div",null,h("div",{className:"hi"},"Good morning, Malak"),h("div",{className:"sub"},fmt(TODAY,{weekday:"long",day:"numeric",month:"long"}),h("span",{className:"tag"},srv.mode==="demo"?"Demo mode":"Gemini")))),
   h("div",{className:"search"},Ic("search",18),h("input",{ref:inp,value:q,onChange:e=>setQ(e.target.value),placeholder:"Search actions, courses, sources, quotes","aria-label":"Search"}),h("span",{className:"kbd"},"/")),
   h("div",{className:"sort"},Ic("sort",18),h("select",{value:sort,onChange:e=>setSort(e.target.value),"aria-label":"Sort"},h("option",{value:"urgency"},"Sort: urgency"),h("option",{value:"course"},"Sort: course"),h("option",{value:"source"},"Sort: source"),h("option",{value:"confidence"},"Sort: lowest confidence"))),TopBtns),
  h("div",{className:"kpis"},h(Kpi,{icon:"inbox",val:open.length,label:"Open actions"}),h(Kpi,{icon:"alert",val:open.filter(i=>prio(i)==="urgent").length,label:"Due within 48 hours",hot:1}),h(Kpi,{icon:"clock",val:Math.round(pl.blocks.length*1.5),suf:" h",label:"Work planned before deadlines"}),
   h("div",{className:"kpi"},h(Ring,{pct:score}),h("div",null,h("div",{className:"num"},useCount(score)+"%"),h("div",{className:"lab"},"On track, next 7 days")))),
  h("div",{className:"body"},
   h("div",{className:"card"},h("div",{className:"ch"},h("h3",null,"Actions"),h("span",{className:"n"},view.length+" shown")),
    h("div",{className:"chips"},chip("all","Open"),chip("urgent","Urgent","red"),chip("review","Needs review"),chip("done","Done")),
    h("div",{className:"list"},view.length?view.map((i,k)=>h("button",{key:i.id,className:"row "+prio(i)+(i.done?" done":""),style:{animationDelay:k*45+"ms"},onClick:()=>setSel(i.id)},
     h("div",{className:"t"},prio(i)==="urgent"&&!i.done&&h("span",{className:"pulse"}),i.title,h("span",{className:"pill "+(prio(i)==="urgent"&&!i.done?"urgent":"")},rel(i))),
     h("div",{className:"m"},h("span",null,i.course),h("span",null,i.source),i.flags.length>0&&!i.done&&h("span",{className:"rev"},Ic("alert",12),"Review date")))):items.length?h("div",{className:"empty"},"No action matches. Clear the search or change the filter."):h("div",{className:"empty"},"Nothing here yet.",h("br"),h("button",{className:"btn",style:{marginTop:12},disabled:busy,onClick:()=>run(api.samples)},"Try with the sample files")))),
   h("div",{className:"card"},h("div",{className:"ch"},h("h3",null,"Week runway"),h("span",{className:"n"},"deadlines and planned work blocks")),
    h("div",{className:"week"},days.map((d,k)=>{const ev=[...open.filter(i=>sod(i.due)-d===0&&ids.has(i.id)).map(i=>({s:i.due,c:i.kind==="meeting"?"mt":prio(i)==="urgent"?"u":"d",t:(hm(i.due).trim()+" "+i.title).trim()})),
      ...pl.blocks.filter(b=>sod(b.start)-d===0&&ids.has(b.id)).map(b=>({s:b.start,c:"b",t:"Work: "+b.title}))].sort((a,b)=>a.s-b.s);
      return h("div",{key:k,className:"day"+(d.getDay()%6?"":" we")+(k===0?" today":"")},h("div",{className:"dh"},h("span",null,fmt(d,{weekday:"short"})),h("b",null,d.getDate())),
       h("div",{className:"dl"},ev.slice(0,5).map((e,j)=>h("div",{key:e.t+j,className:"ev "+e.c,style:{animationDelay:300+k*70+j*90+"ms"}},e.t)),ev.length>5&&h("div",{className:"sub"},"+"+(ev.length-5)+" more")))}))),
   h("div",{className:"col"},
    h("div",{className:"card"},h("div",{className:"ch"},h("h3",null,"Alerts"),h("span",{className:"n"},al.length+pl.unplaced.length||"None")),
     h("div",{className:"list"},al.map((a,k)=>h("div",{key:k,className:"al"},Ic("alert",18),h("div",null,h("b",null,(a.t==="clash"?"Time clash, ":"Heavy day, ")+fmt(a.when,{weekday:"short",day:"numeric",month:"short"})),h("span",null,a.items.map(i=>i.title).join(", "))))),
      pl.unplaced.map(u=>h("div",{key:u.id,className:"al"},Ic("clock",18),h("div",null,h("b",null,"Not enough time"),h("span",null,u.title+": "+u.missing+" work block(s) cannot fit before the deadline")))),
      !al.length&&!pl.unplaced.length&&h("div",{className:"ok"},Ic("check",18),"No conflicts detected"))),
    h("div",{className:"card"},h("div",{className:"ch"},h("h3",null,"How it works")),h("div",{className:"pipe"},
     [["inbox","Ingest","Text, PDF, Word, image"],["bolt","Extract","The only generative step","ai"],["shield","Verify","Quotes, dates, duplicates"],["cal","Plan","Free slots, human approval"]].map((s,k)=>h("div",{key:k,className:"st "+(s[3]||"")},h("div",{className:"ico"},Ic(s[0],17)),h("div",null,h("b",null,s[1]),h("span",null,s[2])))))))),
  cur&&h(React.Fragment,null,h("div",{className:"ov",onClick:()=>setSel(null)}),h("aside",{className:"dr",role:"dialog","aria-label":"Action details"},h("button",{className:"x",onClick:()=>setSel(null),"aria-label":"Close"},Ic("x",18)),
   h("span",{className:"pill "+(prio(cur)==="urgent"&&!cur.done?"urgent":""),style:{marginLeft:0}},rel(cur)),h("h2",null,cur.title),h("div",{className:"sub"},cur.course+" · "+cur.kind),
   h("div",{className:"q"},"“"+cur.evidence+"”"),
   h("div",{className:"kv"},h("span",null,"Source"),h("b",null,cur.source),h("span",null,"Due"),h("b",null,fmt(cur.due,{weekday:"long",day:"numeric",month:"long"})+hm(cur.due)),h("span",null,"Confidence"),h("b",null,Math.round(cur.conf*100)+"%"),h("span",null,"Warnings"),h("b",null,cur.flags.length?cur.flags.join(", ").replace(/_/g," "):"None")),
   h("div",{style:{display:"flex",gap:10,marginTop:18}},h("button",{className:"btn",onClick:()=>{toggle(cur.id);setSel(null)}},cur.done?"Reopen":"Mark as done"),h("button",{className:"btn g",onClick:()=>setSel(null)},"Close")))),Modal)}
export default App;
