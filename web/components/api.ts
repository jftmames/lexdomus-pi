// Dirección del servicio y constancia de los actos humanos en su registro.
export const API = (process.env.NEXT_PUBLIC_API_BASE || (typeof window !== "undefined" && window.location.hostname !== "localhost" ? "https://lexdomus-pi.onrender.com" : "http://localhost:8000")).replace(/\/$/,"");

export type Act = {dossier:string; kind:"primera_lectura"|"segunda_lectura"|"firma"; decision:string; digest:string; prev?:string};
// ok: anotado · disabled: el servicio no lleva registro · refused: el registro no admite el paso ·
// offline y error: no se pudo anotar; el acto queda solo en el archivo de quien lo hace.
export type Receipt = {status:"ok"|"disabled"|"refused"|"offline"|"error"; hash?:string; prev_known?:boolean|null; storage?:string; reason?:string};

// Al servidor solo viajan la huella del acto y la decisión. Ni el texto de la
// revisión ni el identificador de quien la hace.
export async function recordAct(act:Act):Promise<Receipt>{
  const controller=new AbortController();
  // El servicio gratuito puede tardar en despertar.
  const timer=setTimeout(()=>controller.abort(),60000);
  try{
    const r=await fetch(API+"/acts",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(act),signal:controller.signal});
    if(r.status===409){
      const body=await r.json().catch(()=>null);
      return {status:"refused",reason:typeof body?.detail==="string"?body.detail:"El registro no admite este paso."};
    }
    if(!r.ok) return {status:"error",reason:"HTTP "+r.status};
    const body=await r.json();
    if(body?.status==="disabled") return {status:"disabled"};
    if(body?.status!=="ok"||typeof body.hash!=="string") return {status:"error",reason:typeof body?.reason==="string"?body.reason:"respuesta incompleta"};
    return {status:"ok",hash:body.hash,prev_known:body.prev_known??null,storage:typeof body.storage==="string"?body.storage:undefined};
  }catch{return {status:"offline"}}
  finally{clearTimeout(timer)}
}
