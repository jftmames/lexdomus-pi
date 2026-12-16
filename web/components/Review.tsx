"use client";
import {useReady} from "./useReady";
import React,{useState} from "react";

type Check = {question:string; evidence:string; links?:{label:string;url:string}[]};
export type Dossier = {id:string; field:string; problem:string; title:string; claim:string; objection:string;
  checks:Check[]; control:string; supported:boolean; provenance:string; context?:string};
type First = {dossier:Dossier; author:string; checks:{status:string;note:string}[]; test:string; explanation:string; outcome:string; reason:string; time:string};
type Entry = {first:First;digest:string};
const now=()=>new Date().toISOString();
const normalize=(s:string)=>s.trim().toLocaleLowerCase().replace(/\s+/g," ");
async function digest(value:unknown){
  const bytes=new TextEncoder().encode(JSON.stringify(value));
  const result=await crypto.subtle.digest("SHA-256",bytes);
  return Array.from(new Uint8Array(result),b=>b.toString(16).padStart(2,"0")).join("");
}
function download(file:string,record:unknown){
  const href=URL.createObjectURL(new Blob([JSON.stringify(record,null,2)],{type:"application/json"}));
  const a=document.createElement("a");a.href=href;a.download=file+".json";a.click();
  setTimeout(()=>URL.revokeObjectURL(href),2000);
}
function Reference({item}:{item:Check}){
 return <><strong>{item.question}</strong><p>{item.evidence}</p>
   <div className="refs">{item.links?.filter(l=>/^https:\/\/(www\.boe\.es|boe\.es|eur-lex\.europa\.eu|([a-z0-9.-]+\.)?wipo\.int|www\.law\.cornell\.edu)\//i.test(l.url)).map((l,i)=>
   <a key={i} href={l.url} target="_blank" rel="noopener noreferrer">{l.label} · abrir original</a>)}</div></>
}
function Handoff({entry}:{entry:Entry}){
 const {first,digest:hash}=entry,ready=first.outcome==="remitir";
 const [next,setNext]=useState(false);
 return <section className="handoff">
   <div className={ready?"positive":"warning"} role="status"><strong>{ready?"Comprobación inicial completada. Falta la segunda lectura.":first.outcome==="devolver"?"Devuelta para corregir. No se puede aceptar esta versión.":first.outcome==="rechazar"?"Propuesta rechazada por la persona revisora.":"Proceso suspendido por decisión humana."}</strong>
   {ready?<details><summary>Ver motivo de la primera lectura</summary><p>{first.reason}</p></details>:<p>{first.reason}</p>}</div>
   <div className="row actions"><button className="secondary" onClick={()=>download("LexDomus-revision-"+hash.slice(0,10),entry)}>{ready?"Descargar para el segundo lector":"Descargar acta de revisión"}</button>
   {ready&&!next&&<button className="primary" onClick={()=>setNext(true)}>Pasar al segundo lector</button>}</div>
   {ready&&<p className="small">Otra persona puede abrir el archivo en <a href="/revision">Segunda lectura</a> o continuar aquí. El expediente incluye el texto y las anotaciones. Compártelo solo con quien deba revisarlo.</p>}
   <p className="small">La huella SHA-256 permite comprobar que la primera lectura coincide con la huella incluida. No autentica la autoría ni impide que alguien recalcule la huella.</p>
   {next&&<SecondReading entry={entry}/>}
 </section>
}

export default function HumanReview({dossier}:{dossier:Dossier}){
 const [author,setAuthor]=useState(""),[test,setTest]=useState(""),[reason,setReason]=useState(""),[explain,setExplain]=useState("");
 const [checks,setChecks]=useState(()=>dossier.checks.map(()=>({status:"",note:""})));
 const [entry,setEntry]=useState<Entry|null>(null);
 const [pending,setPending]=useState(false),[error,setError]=useState("");
 const reviewed=checks.filter(c=>c.status && c.note.trim()).length;
 const passed=checks.length>0&&checks.every(c=>c.status==="apoya"&&c.note.trim());
 const blocked=!dossier.supported||!passed||!test.trim()||!author.trim()||!reason.trim()||!explain.trim();
 function update(i:number,k:"status"|"note",s:string){setChecks(cs=>cs.map((c,j)=>i===j?{...c,[k]:s}:c))}
 async function decide(outcome:string){
  if(pending||(outcome==="remitir"&&blocked))return;
  setPending(true);
  try{
   const first:First={dossier,author:author.trim(),checks,test,explanation:explain,outcome,reason,time:now()};
   setEntry({first,digest:await digest(first)});
  }catch{setError("No se pudo calcular la huella en este navegador. La propuesta sigue pendiente.")}
  finally{setPending(false)}
 }
 return <section className="review panel">
  <div className="row"><span className="kicker">Validación humana · Primera lectura</span>
   {!entry&&<button className="stop" disabled={pending} onClick={()=>decide("suspender")}>Suspender ahora</button>}</div>
  <h2>¿Qué podría invalidar la propuesta?</h2>
  {entry?<><Handoff entry={entry}/><button className="link" onClick={()=>{setEntry(null);setChecks(dossier.checks.map(()=>({status:"",note:""})));setAuthor("");setTest("");setReason("");setExplain("")}}>Iniciar una revisión nueva</button></>:<>
   <p>Un resultado favorable del sistema deja abierta la decisión. Contrasta cada paso con el original, una prueba propia o un dato del caso.</p>
   <p className="small">Tus respuestas se quedan en este navegador y en los archivos que descargues. Cambiar de línea, caso o cálculo reinicia la revisión. El sistema verifica que se documenten los pasos. La calidad de la explicación la juzga otra persona.</p>
   <label>Identificador de quien contrasta<input id="first-reviewer" placeholder="Iniciales o seudónimo" value={author} onChange={e=>setAuthor(e.target.value)}/></label>
   <div className="row"><h3>1. Comprueba los pasos</h3><span className="count">{reviewed} de {checks.length} documentados</span></div>
   {dossier.checks.map((item,i)=><div className="audit-step" key={i}>
    <Reference item={item}/>
    <label>Resultado del contraste
    <select aria-label={"Contraste "+(i+1)} value={checks[i].status} onChange={e=>update(i,"status",e.target.value)}>
      <option value="">Pendiente</option><option value="apoya">Lo respalda</option><option value="contradice">Lo contradice</option><option value="falta">Falta evidencia</option>
    </select></label>
    <label>Constancia de la prueba<input aria-label={"Prueba "+(i+1)} value={checks[i].note} onChange={e=>update(i,"note",e.target.value)} placeholder="Fuente o cálculo y qué demuestra en este paso"/></label>
   </div>)}
   <h3>2. Intenta refutarla</h3><p className="objection">{dossier.objection}</p>
   <label>¿Qué dato cambiaría tu decisión y qué encontraste al buscarlo?
    <textarea id="test" value={test} onChange={e=>setTest(e.target.value)}/></label>
   <h3>3. Explica lo que has entendido</h3>
   <label>Reconstruye el argumento para que otra persona pueda repetir la comprobación.
    <textarea id="explain" value={explain} onChange={e=>setExplain(e.target.value)}/></label>
   <label>Motivo de tu decisión y límites de lo que aceptarías
    <textarea id="reason" value={reason} onChange={e=>setReason(e.target.value)}/></label>
   <div className={blocked?"warning":"positive"} role="status">{!dossier.supported?"El control previo deja cuestiones abiertas. Puedes suspender, devolver o rechazar.":!passed?"Para remitir, justifica el respaldo de cada paso. Una contradicción o una duda sin resolver detiene la aceptación.":blocked?"Completa el identificador, la prueba de contraste, tu exposición y el motivo de la decisión.":"Puedes remitir a otra persona. Aún no se ha aceptado el resultado."}</div>
   <div className="verdict"><button className="stop" disabled={pending} onClick={()=>decide("suspender")}>Suspender</button>
    <button className="secondary" disabled={!reason.trim()||pending} onClick={()=>decide("rechazar")}>Rechazar</button>
    <button className="secondary" disabled={!reason.trim()||pending} onClick={()=>decide("devolver")}>Devolver para corregir</button>
    <button className="primary" disabled={blocked||pending} onClick={()=>decide("remitir")}>Remitir a segunda lectura</button></div>
   {error&&<p role="alert">{error}</p>}
  </>}
 </section>
}

export function SecondReading({entry}:{entry:Entry}){
 const f=entry.first,d=f.dossier;
 const [name,setName]=useState(""),[work,setWork]=useState(""),[rule,setRule]=useState(""),[why,setWhy]=useState("");
 const [opened,open]=useState(false),[verdict,setVerdict]=useState(""),[time,setTime]=useState("");
 const same=normalize(name)===normalize(f.author);
 const valid=!!name.trim()&&!same;
 function end(value:string){setVerdict(value);setTime(now())}
 const result={propuesta:d.title,lector:name,comprobacion_independiente:work,decision:verdict,justificacion:why,
  conocimiento_reutilizable:verdict==="aceptar"?rule:null,fecha:time};
 return <section className="second">
  <div className="kicker">Segunda lectura · Contraste independiente</div>
  <h2>¿Llegas a la misma conclusión?</h2>
  <p>{d.problem}</p><h3>{d.title}</h3><p>{d.claim}</p><p className="objection">{d.objection}</p>
  {d.context&&<p className="proposal">{d.context}</p>}
  <p className="small">{d.provenance}</p>
  {d.checks.map((item,i)=><div key={i} className="step"><Reference item={item}/></div>)}
  <label>Identificador del segundo lector<input id="second-reviewer" disabled={opened||!!verdict} value={name} onChange={e=>setName(e.target.value)}/></label>
  {same && name.trim()&&<p role="alert" className="amber">Hace falta otra persona. Este identificador coincide con el de la primera revisión.</p>}
  <label>Comprueba el paso crítico por tu cuenta antes de ver la explicación anterior.
   <textarea id="independent" disabled={opened||!!verdict} value={work} onChange={e=>setWork(e.target.value)}/></label>
  {!opened&&!verdict&&<div className="verdict"><button className="stop" onClick={()=>end("suspender")}>Suspender revisión</button>
   <button className="primary" disabled={!valid||!work.trim()} onClick={()=>open(true)}>Contrastar las dos lecturas</button></div>}
  {opened&&<>
    <div className="proposal"><strong>Primera revisión · {f.author}</strong><p>{d.control}</p>
      {f.checks.map((c,i)=><p key={i}>{i+1}. {c.note}</p>)}
      <h4>Intento de refutación</h4><p>{f.test}</p><h4>Explicación</h4><p>{f.explanation}</p><h4>Decisión motivada</h4><p>{f.reason}</p></div>
    <label>¿Qué coincidencias o discrepancias cambian tu decisión?
      <textarea id="agreement" disabled={!!verdict} value={why} onChange={e=>setWhy(e.target.value)}/></label>
    <label>Si la aceptas, ¿qué conclusión puede reutilizarse, bajo qué condiciones y con qué límite?
      <textarea id="rule" disabled={!!verdict} value={rule} onChange={e=>setRule(e.target.value)}/></label>
    {!verdict&&<div className="verdict"><button className="stop" onClick={()=>end("suspender")}>Suspender revisión</button>
      <button className="secondary" disabled={!why.trim()} onClick={()=>end("devolver")}>Devolver</button>
      <button className="secondary" disabled={!why.trim()} onClick={()=>end("rechazar")}>Rechazar propuesta</button>
      <button className="primary" disabled={!valid||!why.trim()||!rule.trim()||!work.trim()||!d.supported} onClick={()=>end("aceptar")}>Aceptar con límites</button></div>}
  </>}
  {verdict&&<div className="closure"><div role="status" className={verdict==="aceptar"?"positive":"warning"}>
   <strong>{verdict==="aceptar"?"Aceptada para el uso delimitado en este ejercicio":verdict==="suspender"?"Segunda lectura suspendida":verdict==="devolver"?"Devolución para revisar":"Rechazo en segunda lectura"}</strong>
   <p>{verdict==="aceptar"?rule:why}</p></div>
   <button className="secondary" onClick={()=>download("LexDomus-acta-"+entry.digest.slice(0,10),{...entry,segunda_lectura:result})}>Descargar acta final</button>
  </div>}
  <p className="small">Simulación académica. Los identificadores son declarados y no se autentican. El ejercicio no certifica que las dos personas sean independientes ni sustituye una revisión institucional.</p>
 </section>
}

function isSafe(f:First){
 const d=f?.dossier;
 const str=(s:unknown)=>typeof s==="string"&&!!s.trim();
 return f?.outcome==="remitir"&&d?.supported===true&&[f.author,f.test,f.explanation,f.reason,f.time,d.title,d.id,d.claim,d.problem,d.control,d.provenance,d.objection,d.field].every(str)
  && (d.context===undefined||typeof d.context==="string")&& Array.isArray(f.checks)&&Array.isArray(d.checks)&&f.checks.length===d.checks.length&&d.checks.length>0&&d.checks.length<=24
  &&f.checks.every(c=>c.status==="apoya"&&str(c.note))
  &&d.checks.every(c=>str(c.question)&&str(c.evidence)&&(!c.links||(Array.isArray(c.links)&&c.links.every(l=>str(l.label)&&str(l.url)))));
}
export function ImportReview(){
 const ready=useReady();
 const [entry,set]=useState<Entry|null>(null),[error,warn]=useState("");
 async function read(file?:File){
  set(null);warn("");if(!file)return;
  try{
    if(file.size>2_000_000)throw Error();
    const obj=JSON.parse(await file.text());
    if(!isSafe(obj.first)||obj.segunda_lectura||await digest(obj.first)!==obj.digest)throw Error();
    set(obj);
  }catch{warn("Este archivo no corresponde a una primera revisión remitida, está cerrado o su contenido ha cambiado.")}
 }
 return <main className="shell">
  <header className="mast"><a href="/">LexDomus–PI</a><a href="/taller">Taller matemático</a></header>
  <div className="intro"><h2>Segunda lectura</h2><p>Abre el expediente recibido de la primera persona revisora. Se procesa localmente. Repite el contraste antes de comparar las explicaciones.</p></div>
  <div className="panel review"><label>Expediente de revisión (.json)<input type="file" disabled={!ready} accept=".json,application/json" onChange={e=>read(e.target.files?.[0])}/></label>
   {error&&<p role="alert" className="warning">{error}</p>}
   {entry&&<SecondReading key={entry.digest} entry={entry}/>}</div>
 </main>
}
