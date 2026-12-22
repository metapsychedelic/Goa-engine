// Prueba de la lógica de los controles del compositor con DOM y API simulados.
// node pruebas/presets_estudio_web.js
const assert=require("node:assert/strict"),fs=require("node:fs"),vm=require("node:vm");
class Node {
  constructor(tag,props={},children=[]){this.tagName=tag.toUpperCase();this.children=[];this.listeners={};this.style={};
    Object.assign(this,props);this.append(...children);}
  get firstElementChild(){return this.children.find(x=>x instanceof Node);}
  get parentElement(){return this.parent;}
  append(...xs){for(const x of xs){if(x instanceof Node){x.parent=this;}this.children.push(x);}}
  replaceChildren(...xs){this.children=[];this.append(...xs);}
  addEventListener(k,f){(this.listeners[k]??=[]).push(f);}
  dispatchEvent(e){e.target??=this;this["on"+e.type]?.(e);for(const f of this.listeners[e.type]||[])f(e);if(e.bubbles)this.parent?.dispatchEvent(e);}
  click(){this.dispatchEvent({type:"click",target:this});}
  setAttribute(k,v){this[k]=v;}
  closest(tag){return this.tagName===tag.toUpperCase()?this:this.parent?.closest(tag);}
  after(){}
  querySelectorAll(){return [];}
}
const ids=Object.fromEntries(["es-temas","es-compositor","es-afinar"].map(x=>[x,new Node("div")]));
const nodes=(n)=>[n,...n.children.filter(x=>x instanceof Node).flatMap(nodes)];
const find=(fn)=>{const n=nodes(ids["es-temas"]).find(fn);assert.ok(n,"Falta control");return n;};
const click=(txt)=>find(n=>n.tagName==="BUTTON"&&n.textContent===txt).click();
const attr=(name)=>find(n=>n["aria-label"]===name);
const set=(node,value,type="input")=>{node.value=value;node.dispatchEvent({type,bubbles:true});};
const seed=()=>find(n=>n.tagName==="LABEL"&&n.children[0]==="Semilla").children[1];
const E={arreglo:{pistas:[{id:"sec0",salida:"Synth",canal:1,tipo:"notas"},{id:"bajo",salida:"Bass",canal:3,tipo:"notas"}],clips:{original:{}}},motores:[],salidas:["Synth","Bass"],estado:{}};
let almacen=[],ultimo;
const ctx={$:id=>ids[id],el:(t,p,c)=>new Node(t,p,c),E,FILAS_KIT:[{nombre:"Crash",nota:49,papel:"capa"}],
  aviso:()=>{},confirm:()=>true,localStorage:{getItem:()=>null},setTimeout,crypto:require("node:crypto").webcrypto,
  api:async(url,d)=>{
    assert.equal(url,"/api/estudio/presets");
    if(d.accion==="guardar"){
      ultimo=JSON.parse(JSON.stringify(d.preset));
      const p=JSON.parse(JSON.stringify(ultimo));
      if(p.tipo==="formacion")for(const k of ["seed","bpm","tonica","secciones"])delete p.datos[k];
      almacen=almacen.filter(x=>x.nombre!==p.nombre).concat(p);
    }else if(d.accion==="borrar")almacen=almacen.filter(x=>x.nombre!==d.preset.nombre);
    return {ok:true,presets:JSON.parse(JSON.stringify(almacen))};
  }};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync("goa/web/compositor.js","utf8"),ctx);
const wait=()=>new Promise(r=>setImmediate(r));
(async()=>{
  ids["es-compositor"].click();await wait();
  assert.equal(attr("Tipo de preset").value,"proyecto");
  set(attr("Tipo de preset"),"formacion","change");
  set(seed(),"A");set(attr("Nombre del preset"),"Mi formación");click("Guardar como / reemplazar");await wait();
  assert.equal(almacen.length,1);
  set(seed(),"B");set(attr("Preset guardado"),"0","change");click("Cargar");await wait();
  assert.equal(seed().value,"B");assert.deepEqual(E.arreglo.clips,{original:{}});
  set(attr("Tipo de preset"),"instrumento","change");
  set(attr("Nombre del preset"),"Pulso ácido");click("Guardar como / reemplazar");await wait();
  assert.equal(ultimo.pista,"sec0");assert.equal(ultimo.datos.ruta.salida,"Synth");
  set(attr("Tipo de preset"),"proyecto","change");
  set(attr("Nombre del preset"),"Proyecto A");set(seed(),"PROYECTO");
  click("Guardar como / reemplazar");await wait();
  assert.equal(ultimo.datos.seed,"PROYECTO");
  set(seed(),"CAMBIO");set(attr("Preset guardado"),"0","change");click("Cargar");await wait();
  assert.equal(seed().value,"PROYECTO");
  const style=()=>find(n=>n.tagName==="LABEL"&&n.children[0]==="Estilo").children[1];
  const bpm=()=>find(n=>n.tagName==="LABEL"&&n.children[0]==="BPM").children[1];
  set(style(),"chillgressive","change");await wait();
  assert.equal(style().value,"chillgressive");assert.equal(Number(bpm().value),120);
  assert.equal(seed().value,"PROYECTO");assert.deepEqual(E.arreglo.clips,{original:{}});
  set(style(),"dark_minimal","change");await wait();
  assert.equal(style().value,"dark_minimal");
  set(style(),"zenon","change");await wait();
  assert.equal(style().value,"zenon");assert.equal(Number(bpm().value),138);
  assert.equal(seed().value,"PROYECTO");
  set(style(),"modern","change");await wait();
  assert.equal(Number(bpm().value),148);
  set(style(),"zenon","change");await wait();
  assert.equal(seed().value,"PROYECTO");
  set(attr("Tipo de preset"),"proyecto","change");
  set(attr("Nombre del preset"),"Minimal Zen");click("Guardar como / reemplazar");await wait();
  assert.equal(ultimo.datos.estilo,"zenon");
  set(style(),"new_goa","change");await wait();
  assert.equal(style().value,"new_goa");assert.equal(Number(bpm().value),145);
  click("Penumbra · 140 BPM · Mi");await wait();
  assert.equal(style().value,"goa");assert.equal(Number(bpm().value),140);
  console.log("Compositor: guardar formación, cargar sin seed, guardar instrumento y recuperar proyecto OK");
})().catch(e=>{console.error(e);process.exitCode=1;});
