"use client";
import {useReady} from "./useReady";
import React,{useState} from "react";
import Draft from "./Draft";
import {recordAct,Receipt} from "./api";

type Check = {question:string; evidence:string; links?:{label:string;url:string}[]};
export type Dossier = {id:string; field:string; problem:string; title:string; claim:string; objection:string;
  checks:Check[]; control:string; supported:boolean; provenance:string; context?:string};
type First = {dossier:Dossier; author:string; checks:{status:string;note:string}[]; test:string; explanation:string; outcome:string; reason:string; time:string};
type Entry = {first:First;digest:string;registro?:Receipt};
type Second = {propuesta:string; lector:string; comprobacion_independiente:string; decision:string; justificacion:string;
  conocimiento_reutilizable:string|null; fecha:string};
type Closing = {segunda_lectura:Second; huella_segunda:string; registro_segunda?:Receipt};
type Accepted = Entry & Closing;
// La firma dice quién responde, de qué y con qué. Si el titular no firma, solo consta el motivo.
type Signature = {titular:string; calidad:string; asume:string; excluye:string; responde_ante:string; se_juega:string;
  declaracion:string; decision:"firmar"|"no_firmar"; motivo:string|null; fecha:string};
type Signed = Accepted & {firma:Signature; huella_firma:string; registro_firma?:Receipt};

const OATH="Firmo y respondo";
const DISCLAIMER="Simulación académica. Los identificadores son declarados y no se autentican. Las huellas permiten comprobar que el contenido no ha cambiado. No prueban quién firmó.";
const now=()=>new Date().toISOString();
const normalize=(s:string)=>s.trim().toLocaleLowerCase().replace(/\s+/g," ");
const when=(iso:string)=>{const t=new Date(iso);return isNaN(t.getTime())?iso:t.toLocaleString("es-ES",{dateStyle:"long",timeStyle:"short"})};
async function digest(value:unknown){
  const bytes=new TextEncoder().encode(JSON.stringify(value));
  const result=await crypto.subtle.digest("SHA-256",bytes);
  return Array.from(new Uint8Array(result),b=>b.toString(16).padStart(2,"0")).join("");
}
function save(file:string,text:string,type:string){
  const href=URL.createObjectURL(new Blob([text],{type}));
  const a=document.createElement("a");a.href=href;a.download=file;a.click();
  setTimeout(()=>URL.revokeObjectURL(href),2000);
}
function download(file:string,record:unknown){save(file+".json",JSON.stringify(record,null,2),"application/json")}
function Reference({item}:{item:Check}){
 return <><strong>{item.question}</strong><p>{item.evidence}</p>
   <div className="refs">{item.links?.filter(l=>/^https:\/\/(www\.boe\.es|boe\.es|eur-lex\.europa\.eu|([a-z0-9.-]+\.)?wipo\.int|www\.law\.cornell\.edu)\//i.test(l.url)).map((l,i)=>
   <a key={i} href={l.url} target="_blank" rel="noopener noreferrer">{l.label} · abrir original</a>)}</div></>
}
// Constancia del acto en el registro encadenado del servidor. Si no la hay, se dice.
function ServerRecord({receipt}:{receipt?:Receipt}){
 if(!receipt) return <p className="small" role="status">Dejando constancia en el registro del servidor…</p>;
 if(receipt.status==="ok") return <p className="small" role="status">Constancia en el registro del servidor{receipt.storage==="instance"?" (temporal)":""} <code>{receipt.hash}</code>
   {receipt.prev_known===false&&" El servidor no conserva el acto anterior y no ha podido comprobar el orden."}</p>;
 if(receipt.status==="refused") return <p className="small amber" role="alert">El registro del servidor no admite este acto. {receipt.reason}</p>;
 return <p className="small" role="status">{receipt.status==="disabled"?"El servicio no lleva registro.":"Sin constancia en el servidor: no se pudo anotar."} El acto queda en tu archivo.</p>;
}
function Handoff({entry}:{entry:Entry}){
 const {first,digest:hash}=entry,ready=first.outcome==="remitir";
 const [next,setNext]=useState(false);
 return <section className="handoff">
   <div className={ready?"positive":"warning"} role="status"><strong>{ready?"Comprobación inicial completada. Faltan la segunda lectura y tu firma.":first.outcome==="devolver"?"Devuelta para corregir. No se puede aceptar esta versión.":first.outcome==="rechazar"?"Propuesta rechazada por la persona revisora.":"Proceso suspendido por decisión humana."}</strong>
   {ready?<details><summary>Ver motivo de la primera lectura</summary><p>{first.reason}</p></details>:<p>{first.reason}</p>}</div>
   <ServerRecord receipt={entry.registro}/>
   <div className="row actions"><button className="secondary" onClick={()=>download("LexDomus-revision-"+hash.slice(0,10),entry)}>{ready?"Descargar para el segundo lector":"Descargar acta de revisión"}</button>
   {ready&&!next&&<button className="primary" onClick={()=>setNext(true)}>Pasar al segundo lector</button>}</div>
   {ready&&<p className="small">Otra persona puede abrir el archivo en <a href="/revision">Segunda lectura y firma</a> o continuar aquí. El expediente incluye el texto y las anotaciones. Compártelo solo con quien deba revisarlo.</p>}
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
   const hash=await digest(first);
   setEntry({first,digest:hash});
   recordAct({dossier:dossier.id,kind:"primera_lectura",decision:outcome,digest:hash})
    .then(registro=>setEntry(e=>e&&e.digest===hash?{...e,registro}:e));
  }catch{setError("No se pudo calcular la huella en este navegador. La propuesta sigue pendiente.")}
  finally{setPending(false)}
 }
 return <section className="review panel">
  <div className="row"><span className="kicker">Validación humana · Primera lectura</span>
   {!entry&&<button className="stop" disabled={pending} onClick={()=>decide("suspender")}>Suspender ahora</button>}</div>
  <h2>¿Qué podría invalidar la propuesta?</h2>
  {entry?<><Handoff entry={entry}/><button className="link" onClick={()=>{setEntry(null);setChecks(dossier.checks.map(()=>({status:"",note:""})));setAuthor("");setTest("");setReason("");setExplain("")}}>Iniciar una revisión nueva</button></>:<>
   <p>Un resultado favorable del sistema deja abierta la decisión. Contrasta cada paso con el original, una prueba propia o un dato del caso.</p>
   <p className="small">Tus respuestas se quedan en este navegador y en los archivos que descargues. Al servidor solo llegan la huella de cada acto y la decisión tomada, sin texto ni identificador. Cambiar de línea, caso o cálculo reinicia la revisión. El sistema verifica que se documenten los pasos. La calidad de la explicación la juzga otra persona.</p>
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
 const [opened,open]=useState(false),[closed,setClosed]=useState<Closing|null>(null);
 const [pending,setPending]=useState(false),[error,setError]=useState(""),[signing,sign]=useState(false);
 const same=normalize(name)===normalize(f.author);
 const valid=!!name.trim()&&!same;
 const verdict=closed?.segunda_lectura.decision||"";
 const accepted:Accepted|null=closed?{...entry,...closed}:null;
 async function end(value:string){
  if(pending||closed)return;
  setPending(true);setError("");
  try{
   const segunda:Second={propuesta:d.title,lector:name.trim(),comprobacion_independiente:work,decision:value,justificacion:why,
    conocimiento_reutilizable:value==="aceptar"?rule:null,fecha:now()};
   // Cada huella incluye la del acto anterior: primera lectura, segunda lectura y firma quedan encadenadas.
   const hash=await digest({previa:entry.digest,segunda_lectura:segunda});
   setClosed({segunda_lectura:segunda,huella_segunda:hash});
   recordAct({dossier:d.id,kind:"segunda_lectura",decision:value,digest:hash,prev:entry.digest})
    .then(registro_segunda=>setClosed(c=>c&&c.huella_segunda===hash?{...c,registro_segunda}:c));
  }catch{setError("No se pudo calcular la huella en este navegador. La segunda lectura sigue abierta.")}
  finally{setPending(false)}
 }
 return <section className="second">
  <div className="kicker">Segunda lectura · Contraste independiente</div>
  <h2>¿Llegas a la misma conclusión?</h2>
  <p>{d.problem}</p><h3>{d.title}</h3><p>{d.claim}</p><p className="objection">{d.objection}</p>
  {d.context&&<Draft>{d.context}</Draft>}
  <p className="small">{d.provenance}</p>
  {d.checks.map((item,i)=><div key={i} className="step"><Reference item={item}/></div>)}
  <label>Identificador del segundo lector<input id="second-reviewer" disabled={opened||!!closed} value={name} onChange={e=>setName(e.target.value)}/></label>
  {same && name.trim()&&<p role="alert" className="amber">Hace falta otra persona. Este identificador coincide con el de la primera revisión.</p>}
  <label>Comprueba el paso crítico por tu cuenta antes de ver la explicación anterior.
   <textarea id="independent" disabled={opened||!!closed} value={work} onChange={e=>setWork(e.target.value)}/></label>
  {!opened&&!closed&&<div className="verdict"><button className="stop" disabled={pending} onClick={()=>end("suspender")}>Suspender revisión</button>
   <button className="primary" disabled={!valid||!work.trim()} onClick={()=>open(true)}>Contrastar las dos lecturas</button></div>}
  {opened&&<>
    <div className="proposal"><strong>Primera revisión · {f.author}</strong><p>{d.control}</p>
      {f.checks.map((c,i)=><p key={i}>{i+1}. {c.note}</p>)}
      <h4>Intento de refutación</h4><p>{f.test}</p><h4>Explicación</h4><p>{f.explanation}</p><h4>Decisión motivada</h4><p>{f.reason}</p></div>
    <label>¿Qué coincidencias o discrepancias cambian tu decisión?
      <textarea id="agreement" disabled={!!closed} value={why} onChange={e=>setWhy(e.target.value)}/></label>
    <label>Si la aceptas, ¿qué conclusión puede reutilizarse, bajo qué condiciones y con qué límite?
      <textarea id="rule" disabled={!!closed} value={rule} onChange={e=>setRule(e.target.value)}/></label>
    {!closed&&<div className="verdict"><button className="stop" disabled={pending} onClick={()=>end("suspender")}>Suspender revisión</button>
      <button className="secondary" disabled={!why.trim()||pending} onClick={()=>end("devolver")}>Devolver</button>
      <button className="secondary" disabled={!why.trim()||pending} onClick={()=>end("rechazar")}>Rechazar propuesta</button>
      <button className="primary" disabled={!valid||!why.trim()||!rule.trim()||!work.trim()||!d.supported||pending} onClick={()=>end("aceptar")}>Aceptar con límites</button></div>}
  </>}
  {error&&<p role="alert" className="warning">{error}</p>}
  {closed&&<div className="closure"><div role="status" className={verdict==="aceptar"?"positive":"warning"}>
   <strong>{verdict==="aceptar"?"Aceptada en segunda lectura. Falta la firma del titular.":verdict==="suspender"?"Segunda lectura suspendida":verdict==="devolver"?"Devolución para revisar":"Rechazo en segunda lectura"}</strong>
   <p>{verdict==="aceptar"?rule:why}</p>
   {verdict==="aceptar"&&<p>Hasta que firme quien hizo la primera lectura ({f.author}), el texto es un borrador.</p>}</div>
   <ServerRecord receipt={closed.registro_segunda}/>
   <div className="row actions"><button className="secondary" onClick={()=>download((verdict==="aceptar"?"LexDomus-para-firma-":"LexDomus-acta-")+closed.huella_segunda.slice(0,10),accepted)}>{verdict==="aceptar"?"Descargar para la firma":"Descargar acta de la segunda lectura"}</button>
   {verdict==="aceptar"&&!signing&&<button className="primary" onClick={()=>sign(true)}>Pasar a la firma del titular</button>}</div>
   {verdict==="aceptar"&&<p className="small">El titular puede abrir el archivo en <a href="/revision">Segunda lectura y firma</a> o firmar aquí.</p>}
  </div>}
  <p className="small">Simulación académica. Los identificadores son declarados y no se autentican. El ejercicio no certifica que las dos personas sean independientes ni sustituye una revisión institucional.</p>
  {signing&&accepted&&<SignatureStep key={accepted.huella_segunda} accepted={accepted}/>}
 </section>
}

// Tercer paso: alguien hace suyo el resultado y responde de él. Firma el titular,
// que es quien contrastó el caso en la primera lectura. Sin su firma no hay documento final.
export function SignatureStep({accepted}:{accepted:Accepted}){
 const f=accepted.first,d=f.dossier,s=accepted.segunda_lectura;
 const [who,setWho]=useState(""),[role,setRole]=useState(""),[takes,setTakes]=useState(""),[leaves,setLeaves]=useState("");
 const [before,setBefore]=useState(""),[stake,setStake]=useState(""),[oath,setOath]=useState(""),[motive,setMotive]=useState("");
 const [declining,decline]=useState(false),[pending,setPending]=useState(false),[error,setError]=useState("");
 const [done,setDone]=useState<Signed|null>(null);
 const holder=normalize(who)===normalize(f.author);
 const sworn=normalize(oath).replace(/[.!]+$/,"")===normalize(OATH);
 const complete=holder&&[role,takes,leaves,before,stake].every(t=>t.trim());
 async function close(decision:"firmar"|"no_firmar"){
  const signs=decision==="firmar";
  if(pending||done||!holder||(signs?!(complete&&sworn):!motive.trim()))return;
  setPending(true);setError("");
  try{
   const firma:Signature={titular:who.trim(),calidad:signs?role.trim():"",asume:signs?takes:"",excluye:signs?leaves:"",
    responde_ante:signs?before.trim():"",se_juega:signs?stake.trim():"",declaracion:signs?OATH:"",decision,motivo:signs?null:motive,fecha:now()};
   const hash=await digest({previa:accepted.huella_segunda,firma});
   // La firma espera la respuesta del registro: si este conserva un acto anterior que no la permite, no hay firma.
   const registro_firma=await recordAct({dossier:d.id,kind:"firma",decision,digest:hash,prev:accepted.huella_segunda});
   if(registro_firma.status==="refused"){setError("El registro del servidor no admite esta firma. "+(registro_firma.reason||""));return}
   setDone({...accepted,firma,huella_firma:hash,registro_firma});
  }catch{setError("No se pudo calcular la huella en este navegador. El texto sigue sin firma.")}
  finally{setPending(false)}
 }
 if(done) return done.firma.decision==="firmar"?<SignedDocument record={done}/>:<Unsigned record={done}/>;
 return <section className="signature">
  <div className="kicker">Firma del titular · Compromiso</div>
  <h2>¿Respondes de este resultado?</h2>
  <p>La segunda lectura lo ha aceptado con límites. Falta que alguien lo haga suyo y responda de él. Firma quien contrastó el caso en la primera lectura.</p>
  <Draft>{d.context||d.claim}</Draft>
  {/\[[^\]]+\]/.test(d.context||d.claim)&&<p className="amber">El texto tiene huecos entre corchetes. Tu firma cubre el texto tal como está, con esos huecos sin completar.</p>}
  <div className="proposal"><strong>Límites fijados en la segunda lectura · {s.lector}</strong><p>{s.conocimiento_reutilizable}</p></div>
  <label>Identificador de quien firma<input id="signer" disabled={pending} value={who} onChange={e=>setWho(e.target.value)}/></label>
  {!holder&&who.trim()&&<p role="alert" className="amber">Firma quien hizo la primera lectura ({f.author}). Otra persona tendría que rehacer ese contraste antes de responder del resultado.</p>}
  <label>¿En calidad de qué firmas?<input id="capacity" disabled={pending} value={role} onChange={e=>setRole(e.target.value)} placeholder="Por ejemplo, responsable del contrato o autora del informe"/></label>
  <label>¿Qué asumes y para qué uso?
   <textarea id="assume" disabled={pending} value={takes} onChange={e=>setTakes(e.target.value)}/></label>
  <label>¿Qué dejas fuera de tu firma?
   <textarea id="exclude" disabled={pending} value={leaves} onChange={e=>setLeaves(e.target.value)}/></label>
  <label>¿Ante quién respondes?<input id="answerable" disabled={pending} value={before} onChange={e=>setBefore(e.target.value)} placeholder="Cliente, parte afectada, colegio profesional…"/></label>
  <label>¿Qué te juegas si está mal?<input id="stake" disabled={pending} value={stake} onChange={e=>setStake(e.target.value)} placeholder="Responsabilidad profesional, patrimonio, reputación…"/></label>
  <label>Para firmar, escribe «{OATH}»<input id="oath" disabled={pending} value={oath} onChange={e=>setOath(e.target.value)} autoComplete="off"/></label>
  <div className={complete&&sworn?"positive":"warning"} role="status">{!holder?"Indica tu identificador. Tiene que ser el de la primera lectura.":!complete?"Di en calidad de qué firmas, qué asumes, qué dejas fuera, ante quién respondes y qué te juegas.":!sworn?"Escribe la frase de firma. Hasta entonces el texto es un borrador.":"Al firmar, el resultado pasa a ser tuyo con estos límites."}</div>
  <div className="verdict">
   {!declining&&<button className="secondary" disabled={pending} onClick={()=>decline(true)}>No firmar</button>}
   <button className="primary" disabled={!(complete&&sworn)||pending} onClick={()=>close("firmar")}>{pending?"Registrando…":"Firmar"}</button></div>
  {pending&&<p className="small" role="status">Dejando constancia en el registro del servidor. Puede tardar si el servicio estaba en reposo.</p>}
  {declining&&<>
   <label>¿Por qué no firmas?
    <textarea id="motive" disabled={pending} value={motive} onChange={e=>setMotive(e.target.value)}/></label>
   <div className="verdict"><button className="link" disabled={pending} onClick={()=>decline(false)}>Volver</button>
    <button className="stop" disabled={!holder||!motive.trim()||pending} onClick={()=>close("no_firmar")}>Confirmar que no firmo</button></div></>}
  {error&&<p role="alert" className="warning">{error}</p>}
  <p className="small">{DISCLAIMER}</p>
 </section>
}

// Texto del documento final. Solo existe cuando hay firma.
function deed(r:Signed){
 const f=r.first,d=f.dossier,s=r.segunda_lectura,g=r.firma;
 return ["# "+d.title,"",d.field,"","## Caso","",d.problem,"","## Texto firmado","",d.context||d.claim,"",
  "## Firma","","- Firma: "+g.titular+", en calidad de "+g.calidad,"- Asume: "+g.asume,"- Deja fuera: "+g.excluye,
  "- Responde ante: "+g.responde_ante,"- Se juega: "+g.se_juega,"- Declaración: «"+g.declaracion+"»","- Fecha: "+g.fecha,"",
  "## Segunda lectura","","- Lector: "+s.lector,"- Límites: "+(s.conocimiento_reutilizable||""),"- Fecha: "+s.fecha,"",
  "## Huellas SHA-256","","- Primera lectura: "+r.digest,"- Segunda lectura: "+r.huella_segunda,"- Firma: "+r.huella_firma,
  "- Registro del servidor: "+(r.registro_firma?.status==="ok"?r.registro_firma.hash:"sin constancia"),"",DISCLAIMER,""].join("\n");
}
export function SignedDocument({record:r,verified}:{record:Signed;verified?:boolean}){
 const d=r.first.dossier,s=r.segunda_lectura,g=r.firma;
 return <section className="signature">
  <div className="kicker">Documento final · Firmado</div>
  <h2>{d.title}</h2>
  {verified&&<div className="positive" role="status"><strong>Las tres huellas coinciden con el contenido del archivo.</strong></div>}
  <p className="proposal signed">{d.context||d.claim}</p>
  <dl className="deed">
   <dt>Firma</dt><dd>{g.titular}, en calidad de {g.calidad}</dd>
   <dt>Asume</dt><dd>{g.asume}</dd>
   <dt>Deja fuera</dt><dd>{g.excluye}</dd>
   <dt>Responde ante</dt><dd>{g.responde_ante}</dd>
   <dt>Se juega</dt><dd>{g.se_juega}</dd>
   <dt>Segunda lectura</dt><dd>{s.lector} · {s.conocimiento_reutilizable}</dd>
   <dt>Fecha</dt><dd>{when(g.fecha)}</dd>
   <dt>Huella de la firma</dt><dd><code>{r.huella_firma}</code></dd>
  </dl>
  <ServerRecord receipt={r.registro_firma}/>
  <div className="row actions"><button className="primary" onClick={()=>save("LexDomus-firmado-"+r.huella_firma.slice(0,10)+".md",deed(r),"text/markdown")}>Descargar documento firmado</button>
   <button className="secondary" onClick={()=>download("LexDomus-acta-firmada-"+r.huella_firma.slice(0,10),r)}>Descargar acta completa</button></div>
  <p className="small">{DISCLAIMER}</p>
 </section>
}
function Unsigned({record:r}:{record:Signed}){
 return <section className="signature">
  <div className="kicker">Firma del titular · Sin firma</div>
  <div className="warning" role="status"><strong>{r.firma.titular} ha decidido no firmar. El texto queda como borrador y no se genera documento final.</strong>
   <p>{r.firma.motivo}</p></div>
  <ServerRecord receipt={r.registro_firma}/>
  <button className="secondary" onClick={()=>download("LexDomus-acta-sin-firma-"+r.huella_firma.slice(0,10),r)}>Descargar acta</button>
  <p className="small">{DISCLAIMER}</p>
 </section>
}

const str=(s:unknown):s is string=>typeof s==="string"&&!!s.trim();
function isSafe(f:First){
 const d=f?.dossier;
 return f?.outcome==="remitir"&&d?.supported===true&&[f.author,f.test,f.explanation,f.reason,f.time,d.title,d.id,d.claim,d.problem,d.control,d.provenance,d.objection,d.field].every(str)
  && (d.context===undefined||typeof d.context==="string")&& Array.isArray(f.checks)&&Array.isArray(d.checks)&&f.checks.length===d.checks.length&&d.checks.length>0&&d.checks.length<=24
  &&f.checks.every(c=>c.status==="apoya"&&str(c.note))
  &&d.checks.every(c=>str(c.question)&&str(c.evidence)&&(!c.links||(Array.isArray(c.links)&&c.links.every(l=>str(l.label)&&str(l.url)))));
}
function isSecond(s:Second,f:First){
 return s?.decision==="aceptar"&&[s.propuesta,s.lector,s.comprobacion_independiente,s.justificacion,s.conocimiento_reutilizable,s.fecha].every(str)
  &&normalize(s.lector)!==normalize(f.author);
}
function isSignature(g:Signature,f:First){
 if(!str(g?.titular)||!str(g.fecha)||normalize(g.titular)!==normalize(f.author))return false;
 return g.decision==="firmar"?[g.calidad,g.asume,g.excluye,g.responde_ante,g.se_juega].every(str)&&g.declaracion===OATH&&g.motivo===null
  :g.decision==="no_firmar"&&str(g.motivo);
}
// Las constancias de un archivo ajeno son datos, no instrucciones: se conservan solo si tienen la forma esperada.
function receipt(x:unknown):Receipt|undefined{
 const r=x as Receipt;
 if(!r||typeof r!=="object"||!["ok","disabled","refused","offline","error"].includes(r.status))return undefined;
 return {status:r.status,hash:typeof r.hash==="string"&&/^[0-9a-f]{64}$/.test(r.hash)?r.hash:undefined,
  prev_known:typeof r.prev_known==="boolean"?r.prev_known:null,storage:r.storage==="instance"||r.storage==="file"?r.storage:undefined};
}
type Loaded={step:"segunda";entry:Entry}|{step:"firma";entry:Accepted}|{step:"cerrado";entry:Signed};
// Reconoce en qué punto del circuito está un expediente y comprueba cada huella contra su contenido.
async function load(obj:any):Promise<Loaded>{
 if(!isSafe(obj?.first)||await digest(obj.first)!==obj.digest)throw Error();
 const entry:Entry={first:obj.first,digest:obj.digest,registro:receipt(obj.registro)};
 if(obj.segunda_lectura===undefined&&obj.firma===undefined)return {step:"segunda",entry};
 if(!isSecond(obj.segunda_lectura,obj.first)||await digest({previa:obj.digest,segunda_lectura:obj.segunda_lectura})!==obj.huella_segunda)throw Error();
 const accepted:Accepted={...entry,segunda_lectura:obj.segunda_lectura,huella_segunda:obj.huella_segunda,registro_segunda:receipt(obj.registro_segunda)};
 if(obj.firma===undefined)return {step:"firma",entry:accepted};
 if(!isSignature(obj.firma,obj.first)||await digest({previa:obj.huella_segunda,firma:obj.firma})!==obj.huella_firma)throw Error();
 return {step:"cerrado",entry:{...accepted,firma:obj.firma,huella_firma:obj.huella_firma,registro_firma:receipt(obj.registro_firma)}};
}
export function ImportReview(){
 const ready=useReady();
 const [loaded,set]=useState<Loaded|null>(null),[error,warn]=useState("");
 async function read(file?:File){
  set(null);warn("");if(!file)return;
  try{
    if(file.size>2_000_000)throw Error();
    set(await load(JSON.parse(await file.text())));
  }catch{warn("Este archivo no es una primera lectura remitida ni una segunda lectura aceptada, está cerrado sin aceptación o su contenido ha cambiado.")}
 }
 return <main className="shell">
  <header className="mast"><a href="/">LexDomus–PI</a><a href="/taller">Taller matemático</a></header>
  <div className="intro"><h2>Segunda lectura y firma</h2><p>Abre el expediente recibido. Se procesa en este navegador. Si trae una primera lectura, repite el contraste antes de comparar las explicaciones. Si la segunda lectura ya lo aceptó, firma el titular.</p></div>
  <div className="panel review"><label>Expediente de revisión (.json)<input type="file" disabled={!ready} accept=".json,application/json" onChange={e=>read(e.target.files?.[0])}/></label>
   {error&&<p role="alert" className="warning">{error}</p>}
   {loaded?.step==="segunda"&&<SecondReading key={loaded.entry.digest} entry={loaded.entry}/>}
   {loaded?.step==="firma"&&<SignatureStep key={loaded.entry.huella_segunda} accepted={loaded.entry}/>}
   {loaded?.step==="cerrado"&&(loaded.entry.firma.decision==="firmar"?<SignedDocument record={loaded.entry} verified/>:<Unsigned record={loaded.entry}/>)}</div>
 </main>
}
