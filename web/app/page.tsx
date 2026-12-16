"use client";
import React, { useState } from "react";
import { useReady } from "../components/useReady";
import ResultView, { Analysis, requestJSON } from "../components/ResultView";

const API = (process.env.NEXT_PUBLIC_API_BASE || (typeof window !== "undefined" && window.location.hostname !== "localhost" ? "https://lexdomus-pi.onrender.com" : "http://localhost:8000")).replace(/\/$/,"");
const sample = "El Autor renuncia a todos sus derechos morales sobre la Obra y cede en exclusiva, worldwide, todos los derechos en cualquier soporte conocido o por conocerse.";

export default function Page() {
  const ready = useReady();
  const [clause, setClause] = useState("");
  const [juris, setJuris] = useState("ES");
  const [loading, setLoading] = useState(false);
  const [res, setRes] = useState<Analysis|null>(null);
  const [error, setError] = useState("");
  function clear(){ setRes(null); setError(""); }
  async function analyze() {
    if (!clause.trim() || loading) return;
    clear(); setLoading(true);
    try {
      const data = await requestJSON<Analysis>(API+"/analyze", {clause, jurisdiction: juris});
      if(!data.gate || !Array.isArray(data.per_node)) throw new Error("La respuesta está incompleta. Repite el análisis.");
      setRes(data);
    } catch (e) { setError(e instanceof Error ? e.message : "Error al analizar"); }
    finally { setLoading(false); }
  }
  return <main className="shell">
    <header className="mast"><div className="identity"><span className="seal" aria-hidden="true">L</span>
      <h1>LexDomus<span>–PI</span></h1></div><nav className="refs"><a href="/taller">Taller matemático</a><a href="/revision">Segunda lectura</a></nav></header>
    <div className="intro"><h2>Delibera sobre una cláusula</h2>
      <p>Elige una línea de razonamiento, examina sus fuentes y decide si resiste una segunda lectura.</p></div>
    <section className="entry panel">
      <div className="row"><label htmlFor="clause">Cláusula de cesión o licencia</label>
        {!clause && <button className="link" disabled={!ready || loading} onClick={()=>{clear();setClause(sample);setJuris("ES")}}>Probar un ejemplo</button>}
        {clause && <button className="link" disabled={!ready || loading} onClick={()=>{clear();setClause("")}}>Limpiar</button>}
      </div>
      {!ready&&<p role="status">Preparando el formulario…</p>}
      <textarea id="clause" disabled={!ready || loading} value={clause} onChange={e=>{clear(); setClause(e.target.value)}}
        placeholder="Pega aquí la cláusula o prueba el ejemplo de derechos morales." />
      <div className="row actions"><div className="control"><label htmlFor="country">Jurisdicción</label>
        <select id="country" disabled={!ready || loading} value={juris} onChange={e=>{clear(); setJuris(e.target.value)}}>
          <option value="ES">España · ES</option><option value="EU">Unión Europea · EU</option>
          <option value="US">Estados Unidos · US</option><option value="INT">Internacional · INT</option>
        </select></div>
        <button className="primary" onClick={analyze} disabled={!ready || loading || !clause.trim()}>{loading ? "Analizando…" : "Analizar"}</button></div>
      <p className="small">Demostración con textos ficticios. El servicio puede registrar la cláusula. Evita datos personales o confidenciales.</p>
      {error && <p className="warning" role="alert">{error}</p>}
      {loading && <p role="status" className="small">Consultando el corpus y contrastando las referencias…</p>}
    </section>
    {res && <ResultView data={res} api={API} clause={clause} jurisdiction={juris} />}
    <section className="panel origin"><div className="kicker">Seminario de validación</div>
      <h3>¿Bastan cuarenta aciertos para aceptar una conjetura?</h3>
      <p>Busca un contraejemplo, entrega tu explicación a otra persona y calcula cuántas propuestas puede revisar un equipo.</p>
      <a href="/taller">Abrir el taller matemático</a></section>
    <footer>LexDomus–PI · Herramienta de apoyo a la deliberación. La decisión corresponde a quien revisa el caso.</footer>
  </main>;
}
