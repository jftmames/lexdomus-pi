"use client";
import React,{useState} from "react";
import {useReady} from "../../components/useReady";
import HumanReview from "../../components/Review";

const problem="¿Es primo n² + n + 41 para todo entero n ≥ 0?";
const candidates=[
 {title:"Generalizar el patrón",claim:"Para n de 0 a 39 todos los resultados son primos. De ahí se propone que lo serán siempre.",
  objection:"¿Qué justifica pasar de cuarenta observaciones a todos los enteros?",
  questions:["¿Se verifican los cuarenta casos iniciales?","¿Es válida la generalización a todo n?"]},
 {title:"Buscar un contraejemplo",claim:"Para n = 40 se obtiene 40 · 41 + 41. Si encontramos un divisor propio, cae la afirmación universal.",
  objection:"¿Es el divisor distinto de 1 y del propio número? ¿Qué basta para refutar una afirmación universal?",
  questions:["¿Está el valor elegido dentro del dominio y es correcto el cálculo?","¿Por qué un divisor propio basta para refutar la conjetura?"]},
 {title:"Construir una familia",claim:"Si n = 41k, entonces n² + n + 41 = 41(41k² + k + 1). Para k entero positivo, ambos factores son mayores que uno.",
  objection:"¿Qué sucede en k = 0? ¿Qué paso permite hablar de infinitos casos distintos?",
  questions:["¿Se recupera el polinomio al desarrollar el producto?","¿Por qué los dos factores son propios para todo k positivo?","¿Por qué se obtienen infinitos valores de n distintos?"]}
];
function factor(x:number){
 for(let d=2;d*d<=x;d++)if(x%d===0)return d;
 return null;
}
const poly=(n:number)=>n*n+n+41;
const sample=Array.from({length:40},(_,i)=>poly(i));
const format=(v:number)=>v.toLocaleString("es-ES");
function Capacity(){
 const ready=useReady();
 const [arrivals,setArrivals]=useState(120),[people,setPeople]=useState(12),[hours,setHours]=useState(3),[machines,setMachines]=useState(50);
 const [filtered,filter]=useState(0),[dedication,setDedication]=useState(12);
 const units=hours*(100-machines)+5*(100-filtered);
 const effective=units/100;
 const capacity=Math.floor(people*dedication*100/units);
 const need=Math.max(2,Math.ceil(arrivals*units/(100*dedication)));
 const pending=Math.max(0,arrivals-capacity);
 const controls:[string,number,(n:number)=>void,number,number,string][]=[
  ["Propuestas por semana",arrivals,setArrivals,10,500,""],["Personas disponibles",people,setPeople,2,100,""],
  ["Horas de comprobación por propuesta",hours,setHours,1,12," h"],["Ahorro en la comprobación",machines,setMachines,0,100," %"],
  ["Descarte tras la comprobación",filtered,filter,0,90," %"],["Horas semanales por persona",dedication,setDedication,1,40," h"]
 ];
 return <section className="panel capacity" id="capacidad">
   <div className="kicker">Simulación de capacidad académica</div>
   <h2>¿Qué pasa cuando llegan cien soluciones más?</h2>
   <p>Ensayo con cifras hipotéticas. Cada propuesta se comprueba. Las que pasan el filtro requieren además 2 horas de exposición, 2 de segunda lectura y 1 de integración. Prueba a descartar duplicados o errores antes de remitirlos a otros lectores.</p>
   <div className="sliders">{controls.map(([label,v,set,min,max,suffix])=><label key={label}>
    <span className="row">{label}<b>{v}{suffix}</b></span>
    <input type="range" disabled={!ready} min={min} max={max} value={v} onChange={e=>set(Number(e.target.value))}/></label>)}</div>
   <div aria-live="polite" className="grid3 metrics">
    <article className="metric panel"><div className="kicker">Capacidad semanal</div><div className="number">{format(capacity)}</div><p>Propuestas que caben en el tiempo disponible.</p></article>
    <article className="metric panel"><div className="kicker">Cola adicional</div><div className="number">{format(pending)}</div><p>Propuestas nuevas sin atender por semana.</p></article>
    <article className="metric panel"><div className="kicker">Equipo necesario</div><div className="number">{format(need)}</div><p>{need>people?"Harían falta "+(need-people)+" personas adicionales con esta dedicación.":"Hay capacidad agregada suficiente con estos supuestos."}</p></article>
   </div>
   <details><summary>Supuestos y límites del cálculo</summary>
   <p>El ahorro automático reduce el tiempo de comprobación. Las otras cinco horas solo se suman en la proporción de propuestas que siguen adelante. El promedio actual es de {effective.toLocaleString("es-ES")} horas por propuesta. La capacidad se redondea hacia abajo y el tamaño del equipo hacia arriba.</p>
   <p>Se necesitan al menos dos personas para contrastar las lecturas. El cálculo reparte el trabajo sin distinguir especialidades ni segundas rondas. Un filtro estricto también puede descartar resultados valiosos. Explora qué ocurre si la revisión automática ahorra el 100 % del cálculo.</p>
   <p>Los tiempos son supuestos didácticos. El ejercicio permite ensayar en qué condiciones aumenta la necesidad de especialistas. No estima el empleo futuro.</p></details>
 </section>
}

export default function Workshop(){
 const ready=useReady();
 const [choice,choose]=useState(-1),[input,edit]=useState(""),[n,run]=useState<number|null>(null);
 const c=candidates[choice], value=n===null?0:poly(n),divisor=n===null?null:factor(value);
 const testOK=Number.isInteger(Number(input))&&Number(input)>=0&&Number(input)<=10000&&/^\d+$/.test(input);
 const eligible=n!==null && !!divisor && (choice===1?n===40:choice===2&&n>0&&n%41===0);
 const calculation=n===null?"":"P("+n+") = "+n+"² + "+n+" + 41 = "+value+(divisor?" = "+divisor+" × "+value/divisor:" es primo por división de prueba");
 return <main className="shell">
  <header className="mast"><a className="identity" href="/"><span className="seal">L</span>LexDomus–PI</a>
    <div className="refs"><a href="#capacidad">Simular la abundancia</a><a href="/revision">Segunda lectura y firma</a></div></header>
  <div className="intro"><div className="kicker">Laboratorio académico · Matemáticas</div>
   <h1 className="large">De una respuesta a un resultado compartido</h1>
   <p>Simulamos tres respuestas de una IA. Una confunde un patrón con una demostración. Tu tarea es comprobar, explicar y decidir qué merece pasar a otro lector.</p></div>
  <section className="panel theorem"><div className="kicker">Conjetura para contrastar</div><h2>{problem}</h2>
   <p>Llamemos P(n) a este polinomio. Para n = 0, 1, 2 y 3 aparecen 41, 43, 47 y 53.</p>
   <details><summary>Comprobar los primeros 40 casos</summary><p>{sample.map((x,i)=>i+" → "+x).join(" · ")}</p>
   <p>{sample.filter(x=>factor(x)===null).length} primos entre 40 valores. El cálculo ensaya divisores hasta la raíz cuadrada de cada resultado.</p></details></section>
  <div className="grid3 choices">{candidates.map((x,i)=><article key={x.title} className={"panel option"+(choice===i?" selected":"")}>
    <div className="letter">{"ABC"[i]}</div><h3>{x.title}</h3><p>{x.claim}</p>
    <div className="counter"><strong>Qué conviene comprobar</strong><p>{x.objection}</p></div>
    <button className="secondary" disabled={!ready} aria-pressed={choice===i} onClick={()=>{if(choice!==i){choose(i);edit("");run(null)}requestAnimationFrame(()=>document.querySelector(".bench")?.scrollIntoView({block:"start"}))}}>Examinar línea {"ABC"[i]}</button>
  </article>)}</div>
  {c&&<section className="bench panel">
   <div className="kicker">Comprobación independiente</div><h2>{c.title}</h2>
   <p>{choice===0?"Busca un caso que derribe la generalización. Prueba más allá del último valor de la tabla.":choice===1?"Reproduce el caso n = 40 e identifica sus factores.":"Elige un múltiplo positivo de 41 y contrasta la factorización. Explica después el paso general."}</p>
   <form onSubmit={e=>{e.preventDefault();if(testOK)run(Number(input))}} className="actions row"><label>Valor de n entre 0 y 10 000<input id="value" type="number" min="0" max="10000" value={input} onChange={e=>{edit(e.target.value);run(null)}}/></label>
    <button className="primary" disabled={!testOK}>Comprobar valor</button></form>
   {n!==null&&<div role="status" className={eligible?"positive":"warning"}><strong>{calculation}</strong>
    <p>{divisor?"El número es compuesto. Este caso refuta la afirmación universal.":"Este valor es primo. Queda abierta la afirmación sobre los demás valores."}</p>
    {choice===2&&<p>Comprobar un ejemplo deja pendiente la demostración general. Reconstruye la identidad para cualquier k positivo.</p>}
    {choice===0&&<p>Una lista finita no permite validar la conclusión universal. Puedes rechazar este argumento aunque todos los ejemplos de la lista pasen la prueba.</p>}
    {!eligible&&choice!==0&&<p>Este dato no reproduce todavía el caso de la línea elegida.</p>}</div>}
   <details><summary>Cómo se comprueba</summary><p>El navegador calcula n² + n + 41 y ensaya cada entero desde 2 hasta la raíz cuadrada del resultado. Si uno lo divide sin resto, muestra los dos factores. Se puede repetir a mano. Es una comprobación aritmética para ese valor, no una prueba formal del argumento general.</p></details>
  </section>}
  {c&&<HumanReview key={choice+"-"+n} dossier={{field:"Matemáticas",id:"polinomio-41-"+choice+"-"+n,problem,title:c.title,claim:c.claim,objection:c.objection,
    checks:c.questions.map(question=>({question,evidence:calculation||"Sin cálculo registrado. Comprueba un caso en el panel anterior."})),
    supported:eligible,control:calculation||"Sin cálculo.",provenance:"Propuesta didáctica simulada. Cálculo local por división de prueba."}}/>}
  <Capacity/>
  <section className="panel origin"><h3>Del seminario al conocimiento común</h3>
   <p>Terence Tao distingue la producción de resultados, la verificación, la exposición, la aceptación por la comunidad y la integración en el saber de una disciplina. Amit Sahai plantea ampliar las comunidades capaces de comprender lo que se descubre. Este taller adapta esas ideas. Sus reglas de decisión y tiempos son elecciones didácticas propias.</p>
   <div className="refs"><a href="https://teorth.github.io/tao-web/slides/age-of-ai-icm-2026.pdf#page=43" target="_blank" rel="noreferrer">Tao · ICM 2026, diapositivas 43–48</a>
    <a href="https://terrytao.wordpress.com/2026/09/24/were-gonna-need-a-lot-more-mathematicians/" target="_blank" rel="noreferrer">Sahai · 24 de septiembre de 2026</a></div>
   <p><strong>Para debatir en el seminario</strong> · Si la primera conjetura cae y otra persona explica una familia infinita de contraejemplos, ¿qué mérito reconocemos a quien detectó el fallo, a quien generalizó la idea y a quien consiguió enseñarla?</p>
   <p>En el caso jurídico se contrasta una interpretación con normas y hechos. La concordancia documental no demuestra la interpretación con la fuerza de una identidad algebraica.</p>
  </section>
 </main>
}
