"use client";
import React, {useRef, useState} from "react";
import HumanReview from "./Review";
import Draft from "./Draft";

type Ref = {doc_id:string; ref_label:string; ref_url:string; line_start:number; line_end:number; anchor?:string; title?:string; source?:string; jurisdiction?:string};
type Step = {index:number; question:string; reason:string; action:string; documents:string[]};
type Line = {id:string; argument?:string; title:string; thesis:string; action:string; objection:string; proposal:string; steps:Step[]; references:Ref[]};
type Gate = {status:string; reason?:string};
type Grade = {T:number;J:number;P:number;detail:{
  citas_verificables:number; citas_usadas:number; preguntas_con_su_articulo:number; preguntas:number;
  sin_articulo:string[]; flags_sin_remedio:string[]; riesgos_abordados:string[]; contraste:string}};
type Review = {case_id:string;choice:string;EEE:Grade;gate:Gate;version:string};
export type Analysis = {
  gate:Gate; engine:string; engine_reason?:string; flags:string[]; latency_ms:number; in_scope:boolean;
  per_node:{node:{pregunta:string;motivo:string;encaje_ref:string};used_query?:string;
    retrieval:{citations:{text:string;meta:Ref}[]}}[];
  opinion?:{analysis_md?:string;pros?:string[];cons?:string[]};alternative_clause?:string;
  reasoning?:{case_id:string;lines:Line[];source:string};log?:{status:string;hash?:string;storage?:string};
};

export async function requestJSON<T>(url:string, body:object): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(()=>controller.abort(),90000);
  try{
    const r=await fetch(url,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body),signal:controller.signal});
    if(r.status===409) throw new Error("El caso o las fuentes han cambiado. Analiza de nuevo el texto.");
    if(!r.ok) throw new Error("El servicio no completó la petición (HTTP "+r.status+"). Vuelve a intentarlo.");
    return await r.json();
  } catch(e) {
    if(controller.signal.aborted) throw new Error("El servicio ha tardado demasiado. Vuelve a intentarlo.");
    if(e instanceof TypeError) throw new Error("No se pudo contactar con el servicio. Revisa la conexión y vuelve a intentarlo.");
    throw e;
  } finally {clearTimeout(timer)}
}
function Source({item}:{item:Ref}){
  const label=item.anchor || item.ref_label;
  return /^https:\/\//.test(item.ref_url) ? <a href={item.ref_url} target="_blank" rel="noreferrer" title={"Líneas "+item.line_start+"–"+item.line_end}>{label}</a>:<span>{label}</span>;
}
function Proof({line}:{line:Line}){
  return <details><summary>Ver fundamento y propuesta</summary>
    {line.steps.map(s=><div key={s.index} className="step">
      <strong>{s.question}</strong><p>{s.reason}</p><p>{s.action}</p>
      <div className="refs">{s.documents.length?s.documents.map(id=>{
        const item=line.references.find(r=>r.doc_id===id);
        return item?<Source key={id} item={item}/>:null;
      }):<span className="amber">Falta una norma aplicable en el corpus.</span>}</div>
    </div>)}
    <Draft>{line.proposal}</Draft></details>;
}
function Score({grade,flags}:{grade:Grade;flags:string[]}){
  const d=grade.detail;
  const rows=[
    ["T","Trazabilidad",grade.T,d.citas_verificables+" de "+d.citas_usadas+" citas verificables."],
    ["J","Justificación",grade.J,d.preguntas_con_su_articulo+" de "+d.preguntas+" preguntas con artículo aplicable."],
    ["P","Ponderación",grade.P,flags.length?d.riesgos_abordados.length+" de "+flags.length+" alertas atendidas. Se contrasta otra línea y se propone una respuesta.":"Se contrasta otra línea y se propone una respuesta. Sin alertas detectadas."],
  ] as const;
  return <div className="grid3 metrics">{rows.map(([code,label,value,explanation])=>
    <article key={code} className="panel metric">
      <div className="kicker">EEE.{code}</div><h4>{label}</h4>
      <div className="number">{value.toLocaleString("es-ES",{maximumFractionDigits:2})}<small> / 5</small></div>
      <meter min="0" max="5" value={value} aria-label={label}/><p>{explanation}</p>
    </article>)}</div>;
}

function Evidence({data}:{data:Analysis}){
  return <aside>
    <details className="panel fold"><summary>Preguntas y fuentes del expediente · {data.per_node.length}</summary>
      {data.per_node.map((n,i)=><details className="question" key={i}>
        <summary>{n.node.pregunta}</summary><p>{n.node.motivo}</p>
        {n.used_query && <details><summary>Consulta utilizada</summary><p>{n.used_query}</p></details>}
        {n.retrieval.citations.map((c,j)=><div className="step" key={j}>
          <div className="refs"><Source item={c.meta}/><span>{c.meta.source} · {c.meta.jurisdiction} · líneas {c.meta.line_start}–{c.meta.line_end}</span></div>
          <p>{c.text.slice(0,480)}{c.text.length>480?"…":""}</p></div>)}
        {!n.retrieval.citations.length && <p>Sin evidencia.</p>}
      </details>)}
    </details>
    <details className="panel fold"><summary>Lectura inicial y redacción alternativa</summary>
      <div className="prose">{data.opinion?.analysis_md}</div>
      {data.opinion?.pros?.map((t,i)=><p key={i}><strong>A favor. </strong>{t}</p>)}
      {data.opinion?.cons?.map((t,i)=><p key={i}><strong>Objeción. </strong>{t}</p>)}
      {data.alternative_clause && <Draft>{data.alternative_clause}</Draft>}
    </details>
    <div className="small audit">{data.engine==="LLM"?"Borrador por modelo de lenguaje":"Borrador por reglas"} · {Math.round(data.latency_ms)} ms ·
      {data.log?.status==="ok"?<span> Huella del análisis {data.log.storage==="instance"?"(registro temporal)":""} <code>{data.log.hash}</code></span>:" Registro del análisis no disponible"}</div>
  </aside>
}

export default function ResultView({data,clause,jurisdiction,api}:{data:Analysis;clause:string;jurisdiction:string;api:string}) {
  const [choice,choose]=useState("");
  const [note,setNote]=useState("");
  const [review,setReview]=useState<Review|null>(null);
  const [busy,setBusy]=useState(false);
  const [problem,setProblem]=useState("");
  const [deferred,defer]=useState(false);
  const panel=useRef<HTMLDivElement>(null);
  const lines=data.reasoning?.lines||[];
  const line=lines.find(l=>l.id===choice);
  const allowed=data.gate.status==="OK";
  function select(id:string){
    if(id===choice && id) return;
    choose(id);setReview(null);setNote("");defer(false);setProblem("");
    if(id) requestAnimationFrame(()=>document.querySelector(".decision")?.scrollIntoView({block:"nearest"}));
  }
  async function evaluate(){
    if(!line || busy || !data.reasoning) return;
    setBusy(true);setProblem("");
    try {
      const r=await requestJSON<Review>(api+"/evaluate",{case_id:data.reasoning.case_id,choice,clause,jurisdiction});
      if(r.choice!==choice||r.case_id!==data.reasoning.case_id||!r.EEE?.detail||![r.EEE.T,r.EEE.J,r.EEE.P].every(n=>Number.isFinite(n)&&n>=0&&n<=5)) throw new Error("La evaluación no corresponde a este análisis.");
      setReview(r);
      requestAnimationFrame(()=>{panel.current?.focus({preventScroll:true});panel.current?.scrollIntoView({block:"start"});});
    } catch(e){setProblem(e instanceof Error?e.message:"No se pudo evaluar.")}
    finally{setBusy(false)}
  }
  function save(){
    const report={estado:deferred?"aplazada":"selección provisional sin validar",fecha:new Date().toISOString(),jurisdiction,clause,case_id:data.reasoning?.case_id,huella_analisis:data.log?.hash,
      motor:data.engine,fuente_lineas:data.reasoning?.source,alternativas:lines,eleccion:deferred?"aplazada":choice,motivo_personal:note,
      suficiencia_inicial:data.gate,evaluacion_de_la_linea:review};
    const url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:"application/json"}));
    const a=document.createElement("a");a.href=url;a.download="LexDomus-"+data.reasoning?.case_id.slice(0,10)+".json";a.click();
    setTimeout(()=>URL.revokeObjectURL(url),2000);
  }
  return <div className="result">
    <div className="engine" role="status">
      {data.reasoning?.source==="llm"?"El modelo ha propuesto un argumento para cada línea. Comprueba su correspondencia con los artículos enlazados.":"Modo de demostración. Las líneas se construyen con reglas y fuentes del corpus. No interviene un modelo generativo en su redacción."}
    </div>
    {!allowed && <div className="warning"><strong>NO_CONCLUYENTE</strong><p>{data.gate.reason}</p>
      {lines.length>0 && <p>Puedes comparar las líneas como hipótesis. La elección no suprime esta reserva.</p>}</div>}
    {!data.in_scope?<div className="panel fold"><h3>Fuera del ámbito de la herramienta</h3><p>Introduce una cesión o licencia de propiedad intelectual. No hay un razonamiento que puntuar.</p></div>:
    !lines.length?<div className="warning">No hay líneas con soporte disponible. Revisa las fuentes y vuelve a analizar.</div>:<>
    <div className="intro"><div className="kicker">01 · Deliberación</div><h2>¿Qué línea defenderías?</h2>
      <p>Contrasta las objeciones y consulta las fuentes antes de elegir.</p>
      {!!data.flags.length && <div className="flags">{data.flags.map(f=><span key={f}>{f}</span>)}</div>}
    </div>
    <div className="grid3 choices">{lines.map((l,i)=>
      <article className={"panel option"+(choice===l.id?" selected":"")} key={l.id}>
        <div className="row"><div className="letter">{String.fromCharCode(65+i)}</div><span className="small">{l.references.length} {l.references.length===1?"fuente":"referencias"}</span></div>
        <h3>{l.title}</h3><p>{l.thesis}</p>{l.argument&&<div className="step"><strong>Argumento de la IA</strong><p>{l.argument}</p></div>}
        <div className="counter"><strong>Objeción</strong><p>{l.objection}</p></div>
        <div className="refs">{l.references.slice(0,2).map(ref=><Source key={ref.doc_id} item={ref}/>)}
          {!l.references.length && <span className="amber">Sin artículo aplicable</span>}</div>
        <Proof line={l}/>
        <button disabled={busy} className="secondary" aria-pressed={choice===l.id} onClick={()=>select(l.id)}>{choice===l.id?"Línea elegida":"Elegir línea "+String.fromCharCode(65+i)}</button>
      </article>)}</div>
    <div className="decision panel">
      <div className="kicker">02 · Selección humana</div>
      <h3>{line?.title || (deferred?"Decisión aplazada":"Aún no has elegido una línea")}</h3>
      {(line||deferred) && <><label htmlFor="why">Motivo de tu elección provisional (opcional)</label>
        <textarea id="why" disabled={busy} value={note} onChange={e=>setNote(e.target.value)} placeholder="Qué argumento te convence y qué objeción mantienes…" />
        <p className="small">La nota se conserva en esta pantalla y en la descarga. No se envía al servidor ni se puntúa.</p></>}
      {line&&!review && <p>La evaluación se aplica a los argumentos y las pruebas de esta línea.</p>}
      <div className="row actions">
        <button className="link" disabled={busy} onClick={()=>{select("");defer(!deferred)}}>{deferred?"Volver a elegir":"Ninguna · aplazar decisión"}</button>
        {!deferred&&!review && <button className="primary" disabled={!line||busy} onClick={evaluate}>{busy?"Evaluando…":"Evaluar razonamiento"}</button>}
        {(deferred||review) && <button className="secondary" onClick={save}>Descargar selección</button>}
      </div>
      {problem && <p role="alert" className="warning">{problem}</p>}
    </div>
    {review&&line && <div ref={panel} tabIndex={-1} className="evaluation">
      <div className="kicker">03 · Calidad del razonamiento</div><h2>{line.title}</h2>
      <p><a href="#human">Pasar al contraste humano</a></p><p>Se mide el respaldo de la línea elegida dentro del expediente. Las cifras no certifican la validez jurídica ni califican a la persona.</p>
      <Score grade={review.EEE} flags={data.flags}/>
      <div className={"finding "+(!allowed||review.gate.status!=="OK"?"warning":"positive")}>
        <strong>{allowed&&review.gate.status==="OK"?"Supera el control automático. Pendiente de validación humana y de firma":"NO_CONCLUYENTE"}</strong>
        <p>{review.gate.reason?.split("; sin norma aplicable")[0]||(!allowed?data.gate.reason:"Comprueba que cada artículo respalda la aplicación al caso antes de decidir.")}</p>
        {!!review.EEE.detail.sin_articulo.length && <><h4>Preguntas sin respaldo en esta línea</h4>
          <ul>{review.EEE.detail.sin_articulo.map(q=><li key={q}>{q}</li>)}</ul></>}
        {!!review.EEE.detail.flags_sin_remedio.length && <p>Alertas sin resolver · {review.EEE.detail.flags_sin_remedio.join(" · ")}</p>}
      </div>
      <details className="panel fold"><summary>Cómo se calcula cada nota</summary>
        <p>La trazabilidad mide la proporción de citas identificables. La justificación divide las preguntas respaldadas entre todas las del caso, incluidas las que esta línea omite.</p>
        <p>La ponderación promedia tres componentes con el mismo peso. Se comprueba que exista otra lectura, que se proponga una respuesta y qué parte de las alertas se atiende. Si no hay alertas, el último componente se considera cubierto.</p>
        <p>El contraste se hace con «{review.EEE.detail.contraste}». Cada proporción se multiplica por cinco.</p>
      </details>
      <h3>Propuesta que has valorado</h3><Draft>{line.proposal}</Draft>
      <div className="row"><button className="link" onClick={()=>{document.querySelector(".choices")?.scrollIntoView()}}>Comparar otra línea</button><button className="secondary" onClick={save}>Descargar selección</button></div>
      <div id="human"><HumanReview key={review.case_id+choice} dossier={{
        id:review.case_id+"-"+choice,field:"Propiedad intelectual · "+jurisdiction, problem:clause, title:line.title,
        claim:line.thesis+(line.argument?" "+line.argument:""), context:line.proposal, objection:line.objection,
        checks:line.steps.map(s=>({question:s.question,evidence:s.action,
          links:line.references.filter(r=>s.documents.includes(r.doc_id)).map(r=>({label:r.ref_label,url:r.ref_url}))})),
        control:"EEE · T "+review.EEE.T+" · J "+review.EEE.J+" · P "+review.EEE.P+" · "+review.gate.status,
        supported:allowed&&review.gate.status==="OK"&&line.steps.every(s=>s.documents.length>0)&&review.EEE.detail.sin_articulo.length===0,
        provenance:(data.reasoning?.source==="llm"?"Argumento asistido por modelo":"Líneas elaboradas con reglas")+" · "+jurisdiction+" · "+(data.log?.hash||"sin huella de servidor")
      }}/></div>
    </div>}
    <Evidence data={data}/></>}
  </div>
}
