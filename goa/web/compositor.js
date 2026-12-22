/* Yantra Estudio: compositor determinista y afinación MIDI por pista. */
(() => {
  "use strict";
  const modal = $("es-temas");
  const node = (tag, props = {}, children = []) => el(tag, props, children);
  const button = (txt, fn, primary = false) => node("button", {type:"button", textContent:txt, onclick:fn, className:primary?"es-primario":""});
  const field = (txt, input) => node("label", {className:"ed-grupo"}, [txt,input]);
  const choice = (values, current, fn) => {
    const s = node("select", {}, values.map(([v,t]) => node("option",{value:v,textContent:t})));
    s.value = current;
    s.addEventListener("change", () => fn(s.value));
    return s;
  };
  const input = (value, props, fn) => {
    const i = node("input", {...props,value});
    i.addEventListener("input", () => fn(i.value));
    return i;
  };
  const sec = (...children) => node("section",{className:"t-sec"},children);
  const fields = (...children) => node("div",{className:"ed-campos"},children);
  const heading = (t, close) => node("header",{className:"x-top"},[node("b",{textContent:t}),button("Cerrar",close)]);
  const show = (...children) => {
    modal.replaceChildren(node("div",{className:"t-caja",style:{maxWidth:"960px",width:"min(96vw,960px)",overflowY:"auto"}},children));
    modal.hidden=false;
  };
  const harmonies = [["solo_pad","Solo cambia el pad"],["pad_guia","Pad guía secuencias"],["viaje","Viaje · bajo guía"]];
  const basses = [["none","Sin bajo"],["rolling","Rolling"],["offbeat","Offbeat"],["fullon","Full-on"],["galope","Galope"],["saltado","Saltado"],["tresillo","Tresillo"],["sincopado","Sincopado"],["trote","Trote 3-3-2"],["chillgressive","Chillgressive · acento móvil"],["zenon","Zenon · notas largas"]];
  const transChoices=[["auto","Automática"],["none","Sin transición"],["redoble_crash","Redoble"],["corte_seco","Corte seco"],["rise_largo","Rise largo"],["drop","Drop / silencio"],["respiro","Respiro"]];
  const fills=[["","Automático"],["sombra","Sombra suave"],["sombra_larga","Sombra larga"],["caja","Caja"],["baterista","Baterista (caja/toms si están asignados)"],["mezcla","Mezcla caja/toms"],["redoble","Rise"],["bombo_caja","Bombo y caja"],["corte","Corte con hats"]];
  const progresiones=["pedal_sa","i_bII","pedal_iv","pedal_VII","i_bVI_bVII","i_v","drone_modal","i_iv_bII_i","andaluza","i_bVII_bVI_bVII","i_bII_bVII_i","i_bII_bIII_bII","i_bIII_bII_i","i_iv_bVI_bIII","i_v_bVI_iv","i_v_bVI_bVII","i_bVI_bVII_v","i_IV_i_bVII","i_bVI_iv_v"];
  const familias=["auto","pedal","ciclo","acordes","riff","rafaga","octavas","arpegio","espacio","mantra","tresillo","puntillo","descenso","melodia","acido"];
  const check=(v,fn)=>node("input",{type:"checkbox",checked:!!v,onchange:e=>fn(e.target.checked)});
  const dice=()=> "YN-"+crypto.getRandomValues(new Uint32Array(1))[0].toString(36).toUpperCase();
  const row=(...children)=>node("div",{className:"x-chips"},children);
  function changeValue(i,v){
    i.value=v;
    i.dispatchEvent(new Event(i.tagName==="SELECT"?"change":"input",{bubbles:true}));
  }
  function seedControl(i){
    return row(i,button("🎲 Variar",()=>changeValue(i,dice())),button("Heredar",()=>changeValue(i,"")));
  }
  function openComposer(draft=null) {
    if (!E.arreglo) return aviso("Espera que cargue Estudio",true);
    const defaults = {narrativa:E.arreglo.compositor?"anterior":"auto",seed_riff:"",remates_frase:true,nombre:"Yantra generativo",estilo:"goa",perfil_goa:"clasico",color_tonal:"auto",bajo_definido:true,registro_cuidado:!E.arreglo.compositor,contexto:false,lead_hibrido:true,rejilla_recta:true,entradas_preparadas:true,intro_compases:24,preservar_frases:true,obertura_tipo:"motivo",obertura_forma:"auto",obertura_seed:"",obertura_percusion:"auto",seed:"",tonica:"D#",bpm:145,compases:240,
      minimal_situaciones:true,roles_equilibrados:true,direccion_estable:true,calibracion_midi:true,pads_cohesivos:true,pads_contextuales:false,psicodelia:80,hipnosis:85,motivo_comun:0,ciclos:0,fractal:0,complejidad:60,evolucion:75,dialogo:70,desarrollo:75,memoria_motivos:70,viaje_climax:"",curvas_desarrollo:{},acompanamiento:65,transiciones:75,usar_transiciones:true,ambientacion:35,armonia_variada:true,fraseo_musical:true,inspiracion_biblioteca:false,peso_biblioteca:25,voz_biblioteca:"auto",impactos:true,usar_kit_impacto:true,impacto_nota:49,raga:"",raga_narrativa:true,ornamentos:65,variacion_bombo:12,nivel_redoble:95,nivel_crash:95,nivel_ride:40,nivel_bombo:105,nivel_caja:100,remates:true,climax:2,secciones:{}};
    const options = {...defaults, ...(draft || E.arreglo.compositor?.opciones || {})};
    if(!draft && E.arreglo.compositor && !("color_tonal" in (E.arreglo.compositor.opciones||{}))){options.color_tonal="anterior";options.bajo_definido=false;}
    if(!draft && E.arreglo.compositor && !("lead_hibrido" in (E.arreglo.compositor.opciones||{}))){options.lead_hibrido=false;options.rejilla_recta=false;options.entradas_preparadas=false;options.intro_compases=0;}
    if(!draft && E.arreglo.compositor && E.arreglo.compositor.version<13 && !("pads_cohesivos" in (E.arreglo.compositor.opciones||{})))options.pads_cohesivos=false;
    if(!draft && E.arreglo.compositor && E.arreglo.compositor.version<12 && !("minimal_situaciones" in (E.arreglo.compositor.opciones||{})))options.minimal_situaciones=false;
    options.secciones=JSON.parse(JSON.stringify(options.secciones));
    options.curvas_desarrollo=JSON.parse(JSON.stringify(options.curvas_desarrollo||{}));
    options.afinacion={...(draft?.afinacion || Object.fromEntries(E.arreglo.pistas.filter(p=>p.tipo==="notas").map(p=>[p.id,p.afinacion||0])))};
    let plan=null, busy=false;
    const status=node("p",{textContent:"Previsualiza la estructura antes de generar. La generación sustituye el arreglo abierto."});
    const result=node("div");
    const controls=[];
    const invalidate=()=>{if(plan)status.textContent="Cambios pendientes · vuelve a planificar.";plan=null;result.replaceChildren();generate.disabled=true;};
    const put=(k,v)=>{options[k]=v;invalidate();};
    const byLabel=new Map();
    const ctl=(label, i)=>{byLabel.set(label,i);controls.push(i);return field(label,i);};
    const n=(k,min,max,step=1)=>input(options[k],{type:"number",min,max,step},v=>put(k,Number(v)));
    const rutas=[...new Set(E.salidas.filter(Boolean))];
    const dongles=rutas.filter(x=>/ch[ -]?345/i.test(x));
    const kits=E.arreglo.pistas.filter(p=>p.tipo==="kit");
    const kit=kits.find(p=>p.canal===8&&/ch[ -]?345/i.test(p.salida))||
      kits.find(p=>p.id==="impacto")||(kits.length===1?kits[0]:null);
    const dest=dongles.length===1?dongles[0]:kit?.salida||"";
    if(!draft && !options.kit_salida){
      options.kit_salida=dest;
      options.kit_canal=dongles.length===1?8:kit?.canal||8;
      options.kit_fills=!!dest;
    }
    // La pista de Estudio es la fuente del mapa. No crear otro editor de kit.
    const filasKit=JSON.parse(JSON.stringify(draft?.junto?.filas?.length?draft.junto.filas:kit?.filas?.length?kit.filas:FILAS_KIT));
    const crashKit=filasKit.find(f=>/crash/i.test(f.nombre)&&!/invers/i.test(f.nombre));
    if(!draft) options.impacto_nota=E.arreglo.compositor?.opciones?.remates&&filasKit.some(f=>f.nota===options.impacto_nota)?options.impacto_nota:crashKit?.nota??-1;
    if(!draft) options.kit_caja=filasKit.find(f=>f.papel==="caja")?.nota??38;
    if(!draft) options.kit_tom=filasKit.find(f=>f.papel==="tom")?.nota??-1;
    function prepararKit(){
      options.junto={filas:options.kit_fills?filasKit:[],solo_capas:true};
      if(options.kit_fills&&!options.kit_salida)throw Error("Elige la salida del kit MC-101");
    }
    const lista=(v,fn)=>choice([...new Set(["",...rutas,v])].map(x=>[x,x||"Sin asignar"]),v,fn);
    const formas=[["auto","Según seed"],["penumbra","Penumbra · tres arcos"],["umbral","Umbral de Sombra"],["paralaje","Paralaje · dos velocidades"],["trenza","Entrelazamiento"],["dialogo","Pregunta y respuesta"],["hipnosis","Hipnosis"],["riff","Riff progresivo"],["anterior","Compositor anterior"]];
    const roles=["Pulso","Contrapunto","Arpegio","Lead","Ácido","Eco","Stabs","Espiral"];
    const total=node("p");
    const reparto={};
    const roleIds=roles.map((_,i)=>"sec"+i);
    const baseRoles=[["bajo","Bajo"],["pads","Pads"],["bateria","Batería Circuit"],["llamada","Llamada"],["respuesta","Respuesta"],["fx","FX"],["texturas","Texturas"]];
    const roleNames=Object.fromEntries([...roleIds.map((id,i)=>[id,roles[i]]),...baseRoles]);
    const curveNames=["pulso","contra","arp","lead","acido","eco","stabs","espiral"];
    const curveId=id=>curveNames[roleIds.indexOf(id)]||id;
    const previousRoutes=draft?.reparto;
    const baseRoutes={};
    options.rutas_base=baseRoutes;
    options.adaptar=options.adaptar??true;
    options.patches_roles={...(options.patches_roles||{})};
    const programas={};
    const filas=roles.map((nombre,i)=>{
      const id="sec"+i;
      const original=E.arreglo.pistas.find(p=>p.id===id);
      const m=original||E.motores.find(p=>p.id===id);
      const saved=previousRoutes?.[id];
      const ruta={salida:previousRoutes?(saved?.salida||""):m?.salida||"",canal:previousRoutes?(saved?.canal||1):m?.canal||1};
      const activo=check(!!ruta.salida&&(previousRoutes||!m?.mute),()=>refrescar());
      function refrescar(){
        if(activo.checked&&ruta.salida)reparto[id]=ruta;else delete reparto[id];
        const r=Object.values(reparto);
        for(const [k,campo] of Object.entries(programas)){
          const z=reparto[k];
          campo.disabled=!z||r.filter(y=>y.salida===z.salida&&y.canal===z.canal).length<2;
        }
        total.textContent=r.length+" roles · "+new Set(r.map(x=>JSON.stringify([x.salida,x.canal]))).size+(new Set(r.map(x=>JSON.stringify([x.salida,x.canal]))).size===1?" instrumento asignado":" instrumentos asignados");
      }
      programas[id]=input(options.patches_roles[id]||"",{type:"number",min:1,max:128,placeholder:"Sin cambio"},v=>{
        if(v==="")delete options.patches_roles[id];else options.patches_roles[id]=Number(v);
        invalidate();
      });
      refrescar();
      return fields(ctl(nombre,activo),ctl("Salida",lista(ruta.salida,v=>{ruta.salida=v;activo.checked=!!v;refrescar();invalidate();})),
        ctl("Canal",input(ruta.canal,{type:"number",min:1,max:16},v=>{ruta.canal=Number(v);refrescar();invalidate();})),field("Patch 1–128",programas[id]),field("Semitonos",input(options.afinacion[id]||0,{type:"number",min:-48,max:48},v=>{options.afinacion[id]=Number(v);invalidate();})));
    });
    filas.forEach(f=>f.addEventListener("change",invalidate));
    options.reparto=reparto;
    const baseRows=baseRoles.map(([id,nombre])=>{
      const p=E.arreglo.pistas.find(x=>x.id===id)||E.motores.find(x=>x.id===id);
      const r=draft?.rutas_base?.[id]||{salida:p?.mute?"":p?.salida||"",canal:p?.canal||1};
      if(!draft?.rutas_base?.[id] && !["bajo","pads","bateria"].includes(id) &&
        [...Object.values(reparto),...Object.values(baseRoutes)].some(x=>x.salida===r.salida&&x.canal===r.canal))r.salida="";
      baseRoutes[id]={...r};
      return fields(node("b",{textContent:nombre}),field("Salida",lista(r.salida,v=>{baseRoutes[id].salida=v;invalidate();})),
        field("Canal",input(r.canal,{type:"number",min:1,max:16},v=>{baseRoutes[id].canal=Number(v);invalidate();})),
        ...(id==="bateria"?[]:[field("Semitonos",input(options.afinacion[id]||0,{type:"number",min:-48,max:48},v=>{options.afinacion[id]=Number(v);invalidate();}))]));
    });
    function snapshot(){
      options.junto={filas:filasKit,solo_capas:true};
      return JSON.parse(JSON.stringify(options));
    }
    function applyPreset(p){
      const d=snapshot();
      if(p.tipo==="instrumento"){
        const id=p.pista,x=p.datos, routes=roleIds.includes(id)?d.reparto:d.rutas_base;
        if(roleIds.includes(id)&&!x.ruta.salida)delete routes[id];else routes[id]=x.ruta;
        d.afinacion[id]=x.afinacion;
        if(x.patch==null)delete d.patches_roles[id];else d.patches_roles[id]=x.patch;
        if(x.curva)d.curvas_desarrollo[curveId(id)]=x.curva;else delete d.curvas_desarrollo[curveId(id)];
      }else if(p.tipo==="formacion"){
        for(const k of ["adaptar","reparto","rutas_base","patches_roles","afinacion","curvas_desarrollo","junto","kit_fills","kit_salida","kit_canal","kit_caja","kit_tom","impacto_nota","usar_kit_impacto","nivel_ride","nivel_caja","nivel_bombo","nivel_redoble","nivel_crash"])
          if(k in p.datos)d[k]=p.datos[k];
      }
      else Object.assign(d,p.datos);
      openComposer(d);
      aviso("Preset «"+p.nombre+"» cargado en el borrador. Planifica antes de generar.");
    }
    function presetPanel(){
      let items=[],working=false;
      const message=node("p",{textContent:"Cargando presets…"});
      const select=node("select",{"aria-label":"Preset guardado"});
      const category=choice([["formacion","Formación completa"],["instrumento","Instrumento / rol"],["proyecto","Proyecto de composición"]],"proyecto",render);
      const role=choice(Object.entries(roleNames),"sec0",render);
      category.setAttribute("aria-label","Tipo de preset");role.setAttribute("aria-label","Rol del instrumento");
      const name=input("",{type:"text",maxLength:64,placeholder:"Nombre personalizado","aria-label":"Nombre del preset"},()=>{});
      const file=node("input",{type:"file",accept:".json,application/json",hidden:true});
      const visible=()=>items.filter(p=>p.tipo===category.value&&(p.tipo!=="instrumento"||p.pista===role.value));
      const chosen=()=>visible()[Number(select.value)];
      function render(){
        role.hidden=category.value!=="instrumento";
        select.replaceChildren(node("option",{value:"-1",textContent:"Elige un preset…"}),...visible().map((p,i)=>node("option",{value:String(i),textContent:p.nombre})));
        select.value="-1";
        name.value="";
      }
      select.onchange=()=>{name.value=chosen()?.nombre||"";};
      const call=async d=>{
        const r=await api("/api/estudio/presets",d);
        items=r.presets;render();message.textContent=["proyecto","formacion","instrumento"].map((tipo,i)=>items.filter(p=>p.tipo===tipo).length+" "+["proyectos","formaciones","instrumentos"][i]).join(" · ");
      };
      async function run(fn){
        if(working||busy)return;
        working=true;container.inert=true;
        try{await fn();}catch(e){message.textContent=e.message;}
        finally{working=false;container.inert=false;}
      }
      function capture(){
        const d=snapshot(),tipo=category.value;
        let datos=d;
        if(tipo==="instrumento"){
          const id=role.value,r=(roleIds.includes(id)?d.reparto:d.rutas_base)[id]||{salida:"",canal:1};
          datos={ruta:r,afinacion:d.afinacion[id]||0,patch:d.patches_roles[id]??null,curva:d.curvas_desarrollo[curveId(id)]||null};
        }
        return {version:1,tipo,nombre:name.value.trim(),...(tipo==="instrumento"?{pista:role.value}:{}),datos};
      }
      async function save(p){
        const exists=items.some(q=>q.tipo===p.tipo&&q.pista===p.pista&&q.nombre.toLowerCase()===p.nombre.toLowerCase());
        if(exists&&!confirm("¿Reemplazar «"+p.nombre+"»?"))return;
        await call({accion:"guardar",preset:p,reemplazar:exists});
      }
      file.onchange=()=>run(async()=>{
        const f=file.files[0];file.value="";
        if(!f)return;
        if(f.size>256000)throw Error("Preset demasiado grande");
        const p=JSON.parse(await f.text());
        if(!p||typeof p.nombre!=="string")throw Error("Archivo de preset inválido");
        await save(p);
      });
      const container=sec(node("b",{textContent:"Presets"}),fields(category,role,select,name),
        row(button("Cargar",()=>run(async()=>{const p=chosen();if(!p)throw Error("Elige un preset");
          if(p.tipo==="proyecto"&&!confirm("¿Sustituir todos los ajustes del borrador? El arreglo abierto se conserva."))return;
          applyPreset(p);
        })),
        button("Guardar como / reemplazar",()=>run(()=>save(capture()))),
        button("Duplicar",()=>run(async()=>{const p=chosen();if(!p)throw Error("Elige un preset");
          const n=name.value.trim();if(!n||n.toLowerCase()===p.nombre.toLowerCase())throw Error("Escribe un nombre nuevo para la copia.");
          await save({...p,nombre:n});
        })),
        button("Borrar",()=>run(async()=>{const p=chosen();if(!p)throw Error("Elige un preset");
          if(confirm("¿Borrar «"+p.nombre+"»?"))await call({accion:"borrar",preset:p});
        })),
        button("Exportar JSON",()=>run(async()=>{const p=chosen();if(!p)throw Error("Elige un preset");
          const url=URL.createObjectURL(new Blob([JSON.stringify(p,null,2)],{type:"application/json"}));
          const a=node("a",{href:url,download:(p.nombre.replace(/[^\p{L}\p{N} _-]/gu,"_")||"preset")+".json"});a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
        })),
        button("Importar JSON",()=>file.click())),file,
        node("p",{textContent:"Formación: rutas, roles, afinación, curvas y kit sin cambiar seed, BPM ni tonalidad. Proyecto: todo el borrador, no los clips editados. Usa Temas para guardar el arreglo."}),message);
      run(()=>call({accion:"listar"}));
      return container;
    }
    const reparar=button("Aplicar kit a las transiciones actuales",()=>{
      const a=E.arreglo;
      if(busy||E.estado?.corriendo||E.estado?.reloj)return aviso("Detén la reproducción",true);
      if(!a.transiciones?.length)return aviso("El tema no tiene transiciones",true);
      const {kit_salida:salida,kit_canal:canal,kit_caja:caja,kit_tom:tom,impacto_nota:crash}=options;
      const destino=kit||a.pistas.find(p=>p.id==="impacto");
      if(!destino||!salida||!Number.isInteger(canal)||canal<1||canal>16)
        return aviso("Revisa la pista de kit, salida y canal",true);
      if(a.pistas.some(p=>p!==destino&&!p.mute&&p.salida===salida&&p.canal===canal))
        return aviso("Canal ocupado por otra pista",true);
      if(!confirm("¿Enviar redobles y crashes al kit sin regenerar clips? Se desmarca el refuerzo de bombo en las transiciones reasignadas."))return;
      cambio(x=>{
        const k=x.pistas.find(p=>p.id===destino.id);
        Object.assign(k,{tipo:"kit",salida,canal,mute:false,afinacion:0,filas:filasKit});
        for(const t of x.transiciones){
          if(!["bateria","impacto",k.id].includes(t.bateria.pista))continue;
          Object.assign(t.bateria,{pista:k.id,bombo:false});
          if(t.hueco?.includes("bateria")&&!t.hueco.includes(k.id))t.hueco.push(k.id);
          if(t.fx?.on&&t.fx.pista==="impacto"&&t.fx.cuando==="uno"&&crash>=0){
            t.bateria.crash=crash;t.bateria.nivel_crash=t.fx.nivel??100;t.fx.on=false;
          }
        }
        if(x.compositor)Object.assign(x.compositor.opciones,{kit_fills:true,kit_salida:salida,kit_canal:canal,kit_caja:caja,kit_tom:tom,impacto_nota:crash,junto:{filas:filasKit,solo_capas:true}});
      });
      modal.hidden=true;aviso("Kit aplicado. Revisa las transiciones antes de tocar.");
    });
    const seed=input(options.seed,{type:"text",maxLength:64,placeholder:"Automática si está vacía"},v=>put("seed",v));
    const range=(k,label)=>{
      const val=node("span",{textContent:options[k]+"%"});
      const i=input(options[k],{type:"range",min:0,max:100,step:5},v=>{val.textContent=v+"%";put(k,Number(v));});
      controls.push(i);
      return field(label,node("div",{},[i,val]));
    };
    function curva(rol) {
      const m=options.curvas_desarrollo[rol]||{cc:"",min:25,max:95};
      const update=(k,v)=>{
        if(k==="cc"&&v===""){m.cc="";delete options.curvas_desarrollo[rol];}
        else {m[k]=Number(v);if(m.cc!=="")options.curvas_desarrollo[rol]={...m};}
        invalidate();
      };
      return fields(ctl(rol+" · CC",input(m.cc,{type:"number",min:1,max:119,placeholder:"Sin CC"},v=>update("cc",v))),
        ctl("Desde",input(m.min,{type:"number",min:0,max:127},v=>update("min",v))),
        ctl("Hasta",input(m.max,{type:"number",min:0,max:127},v=>update("max",v))),
        ctl("LFO %",input(m.lfo||0,{type:"number",min:0,max:100},v=>update("lfo",v))),
        ctl("Periodo (compases)",input(m.periodo||8,{type:"number",min:1,max:64},v=>update("periodo",v))));
    }
    function locked(v) {
      modal.firstElementChild.inert=v;
      busy=v;controls.forEach(c=>c.disabled=v);
      result.querySelectorAll("input,select,button").forEach(c=>c.disabled=v);
      preview.disabled=v;generate.disabled=v||!plan;
    }
    function draw() {
      result.replaceChildren();
      result.append(node("h3",{textContent:plan.secciones.length+" secciones · "+plan.opciones.compases+" compases"}));
      result.append(node("p",{textContent:"Escala: "+plan.opciones.escala+(plan.opciones.raga?" · raga "+plan.opciones.raga:" · sin raga")}));
      if(plan.obertura)result.append(node("p",{textContent:"Obertura: "+plan.obertura.tipo+" · "+plan.obertura.forma+" · "+plan.obertura.compases+" compases"}));
      if(plan.motivo_dark)result.append(node("p",{textContent:"Microevolución · ciclo de "+plan.motivo_dark.ciclo+" pasos, variantes de bajo por sección y relevos por frase. Espiral de fondo en "+(plan.secciones.filter(s=>s.espiral_fondo?.length).map(s=>s.nombre).join(", ")||"sin espacio libre")+"."}));
      if(plan.motivos_chillgressive)result.append(node("p",{textContent:"Chillgressive · motivo A/B con respuesta melódica, groove estable y acordes amplios."}));
      if(plan.motivos_goa)result.append(node("p",{textContent:"Perfil Goa "+(plan.opciones.perfil_goa==="new"?"New Goa":"clásico")+": motivos A/B originales y contrapunto modal."}));
      if(plan.motivos_raga)result.append(node("p",{textContent:"Narrativa modal: dos motivos relacionados, A y B; exposición, desarrollo, clímax y retorno."}));
      const refs=Object.values(plan.opciones.perfil_biblioteca||{}).reduce((a,x)=>a+x[0],0);
      result.append(node("p",{textContent:plan.opciones.inspiracion_biblioteca?
        (refs?"Inspiración rítmica: "+refs+" clips analizados · voz: "+(plan.voz_biblioteca||"ninguna")+" (perfil guardado).":"Biblioteca vacía: se usan los perfiles nativos."):"Inspiración de biblioteca desactivada."}));
      const timeline=node("div",{style:{display:"flex",gap:"3px",height:"84px",alignItems:"end"}});
      result.append(timeline);
      for (const s of plan.secciones) {
        const update=(k,v)=>{
          status.textContent="Cambios de escena guardados en el borrador. Planifica otra vez para actualizar el mapa.";
          const obj=options.secciones[s.id] ||= {};
          if (v==="") delete obj[k]; else obj[k]=v;
        };
        const fraseo = (s.frases || []).map(f=>f.foco+(f.respuesta?" → "+f.respuesta:"")+(f.aliento?" · pausa":"")).join(" | ");
        const desarrollo=(s.desarrollo||[]).map(x=>x.arco+" / "+x.operacion+" · "+(x.foco||"—")+(x.respuesta?" → "+x.respuesta:"")).join(" | ");
        const salida=plan.transiciones?.find(t=>t.hasta===(s.desde+s.compases)*16);
        const tramoBajo=(s.bajo_paginas||[]).map((b,i)=>i===0||b!==s.bajo_paginas[i-1]?((i*4+1)+"c: "+(Object.fromEntries(basses)[b]||b)):"").filter(Boolean).join(" → ");
        const title=clock(s.desde)+" · "+s.nombre+" · "+s.compases+" compases · "+(Object.fromEntries(basses)[s.bajo]||s.bajo)+" · "+Object.fromEntries(harmonies)[s.armonia];
        const scene=panel(title,
          ...(tramoBajo?[node("p",{textContent:"Bajo · "+tramoBajo})]:[]),
          fields(field("Seed sección",seedControl(input(options.secciones[s.id]?.seed||"",{type:"text",placeholder:s.seed,maxLength:64},v=>update("seed",v)))),
            field("Armonía",choice(harmonies,s.armonia,v=>update("armonia",v))),
            field("Bajo",choice(options.rejilla_recta?basses.filter(x=>x[0]!=="tresillo"):basses,s.bajo,v=>update("bajo",v))),field("Variación de bombo %",input(options.secciones[s.id]?.variacion_bombo??"",{type:"number",min:0,max:100,placeholder:String(options.variacion_bombo)},v=>update("variacion_bombo",v===""?"":Number(v))))),
          fields(field("Progresión pad",choice(progresiones.map(x=>[x,x]),s.progresion,v=>update("progresion",v))),
            field("Viaje · grados",input(s.viaje,{type:"text",maxLength:60},v=>update("viaje",v))),
            field("Desarrollo %",input(options.secciones[s.id]?.desarrollo??"",{type:"number",min:0,max:100,placeholder:String(options.desarrollo)},v=>update("desarrollo",v===""?"":Number(v)))),
            field("Compases por acorde",input(s.cada,{type:"number",min:1,max:16},v=>update("cada",Number(v))))),
          fields(field("Transición de salida",choice(transChoices,options.secciones[s.id]?.transicion||"auto",v=>update("transicion",v))),
            field("Redoble",choice(fills,options.secciones[s.id]?.fill||"",v=>update("fill",v))),
            field("Duración (pasos de 1/16)",input(options.secciones[s.id]?.pasos||salida?.hasta-salida?.desde||16,{type:"number",min:2,max:64},v=>update("pasos",Number(v)))),
            field("Bombo en el uno",check(options.secciones[s.id]?.bombo??salida?.bateria?.bombo??false,v=>update("bombo",v))),
            field("Silencio del redoble antes del uno (pasos)",input(options.secciones[s.id]?.respiro_fill??0,{type:"number",min:0,max:4},v=>update("respiro_fill",Number(v))))),
          ...(salida?[node("p",{textContent:"Salida prevista: "+salida.receta+" · "+(salida.hasta-salida.desde)+" pasos"})]:[]),
            ...(s.arco?[node("p",{textContent:(Object.fromEntries(formas)[s.arco.forma]||"Base y descanso")+(s.arco.recurso?" · "+s.arco.recurso:"")+" · "+s.arco.voces.concat(s.arco.fijas).join(" + ")+(s.arco.solista?" · Solista "+s.arco.solista:"")})]:[]),
          ...(!s.arco&&desarrollo?[node("p",{textContent:desarrollo,title:"Desarrollo previsto cada 4 compases"})]:[]),
            ...(!s.arco&&fraseo?[node("p",{textContent:fraseo,title:"Foco y respuesta cada 4 compases"})]:[]));
        const bar=button(String(plan.secciones.indexOf(s)+1),()=>{
          scene.open=true;
          scene.scrollIntoView({block:"nearest"});
        });
        Object.assign(bar.style,{flex:String(s.compases),minWidth:"0",padding:"0",fontSize:"11px",
          height:Math.max(26,Math.round(80*s.energia))+"px",background:s.tipo==="climax"?"#a04060":"#18615f",color:"white"});
        bar.title=title+" · "+Math.round(100*s.energia)+"%";
        bar.setAttribute("aria-label",bar.title);
        timeline.append(bar);
        result.append(scene);
      }
    }
    const preview=button("Planificar",async()=>{
      if(busy)return;locked(true);plan=null;
      try{
        prepararKit();
        const r=await api("/api/estudio/compositor/plan",options); plan=r.plan;
        options.seed=plan.opciones.seed;options.perfil_biblioteca=plan.opciones.perfil_biblioteca;seed.value=options.seed;remember();draw();
        status.textContent="Puedes modificar seed, armonía y bajo de cada sección antes de generar.";
      }catch(e){result.replaceChildren();status.textContent=e.message;}
      finally{locked(false);}
    });
    const generate=button("Generar tema",async()=>{
      if(!plan||busy||!confirm("¿Sustituir el arreglo abierto? Guarda primero el tema si quieres conservarlo."))return;
      locked(true);status.textContent="Generando con el motor Yantra…";
      try{
        clearTimeout(E.guardando);
        const r=await api("/api/estudio/compositor/generar",options);
        E.arreglo=r.arreglo;E.historia=[];elegir([]);E.rango=null;E.armSel=0;E.parteSel=0;E.tab="estructura";
        pintar();plan=r.plan;draw();
        const missing=r.diagnostico.sin_ruta;
        const m=r.diagnostico.fraseo;
        const info=m ? " Lead en "+m.lead_compases+" compases; "+(100*m.ataques_compartidos/Math.max(1,m.celdas_acompanamiento)).toFixed(1)+"% de celdas de acompañamiento con ataques compartidos. " : "";
        status.textContent=r.diagnostico.clips+" clips generados. "+info+(missing.length?"Asigna salida MIDI a: "+missing.join(", ")+".":"Todas las pistas tienen ruta.");
        if(r.diagnostico.roles_sin_notas?.length)status.textContent+=" Roles seleccionados sin notas: "+r.diagnostico.roles_sin_notas.join(", ")+". ";
        if(r.diagnostico.huecos_roles?.length)status.textContent+=" Secciones sin voces musicales asignadas: "+r.diagnostico.huecos_roles.join(", ")+". Revisa el reparto.";
        aviso("Tema generado. Revisa las rutas MIDI antes de tocar.");
      }catch(e){status.textContent=e.message;}
      finally{locked(false);}
    },true);
    generate.disabled=true;

    const clock=bars=>{
      const t=Math.round(bars*240/(options.bpm||145));
      return Math.floor(t/60)+":"+String(t%60).padStart(2,"0");
    };
    const duration=node("b");
    const panel=(title,...children)=>node("details",{className:"t-sec"},[
      node("summary",{textContent:title,style:{cursor:"pointer",fontWeight:"bold",padding:"8px 0"}}),...children]);
    const recent=row(),variants=row();
    const history=[];
    const favorites=row();
    const storageKey="yantra.compositor.semillas.v1";
    function readFavorites(){
      const data=JSON.parse(localStorage.getItem(storageKey)||"[]");
      return Array.isArray(data)?data.filter(v=>typeof v==="string"&&v.length<=64):[];
    }
    function showFavorites(values){
      favorites.replaceChildren();
      if(values.length)favorites.append("Favoritas",...values.map(x=>button(x,()=>changeValue(seed,x))));
    }
    try{showFavorites(readFavorites());}catch{/* Navegador sin almacenamiento local. */}
    const star=button("☆ Favorita",()=>{
      if(!seed.value.trim())fresh.click();
      const x=seed.value.trim();
      try{
        const saved=readFavorites();
        const remove=saved.includes(x);
        const values=remove?saved.filter(y=>y!==x):[x,...saved];
        localStorage.setItem(storageKey,JSON.stringify(values));
        showFavorites(values);
        status.textContent=remove?"Semilla quitada de favoritas.":"Semilla guardada en este navegador. Pulsa ☆ de nuevo para quitarla.";
      }catch{status.textContent="No se pudo guardar en este navegador. Usa Copiar.";}
    });
    star.title="Guarda o quita la semilla actual. Los ajustes musicales se guardan con el tema.";
    function remember(){
      const value=seed.value.trim();
      if(!value)return;
      if(history.includes(value))history.splice(history.indexOf(value),1);
      history.unshift(value);history.length=Math.min(history.length,6);
      recent.replaceChildren("Recientes",...history.map(x=>button(x,()=>changeValue(seed,x))));
    }
    const fresh=button("🎲 Nueva semilla",()=>{
      remember();changeValue(seed,dice());remember();
    });
    const three=button("Crear 3 semillas",()=>{
      remember();
      variants.replaceChildren(...["A","B","C"].map(letter=>{
        const value=dice();
        return button(letter+" · "+value,()=>{
          changeValue(seed,value);preview.click();
        });
      }));
      status.textContent="Elige A, B o C para planificar con los mismos ajustes. El arreglo sigue intacto.";
    });
    const copy=button("Copiar",async()=>{
      if(!seed.value.trim())fresh.click();
      try{await navigator.clipboard.writeText(seed.value);status.textContent="Semilla copiada.";}
      catch{seed.focus();seed.select();status.textContent="Semilla seleccionada. Usa Copiar en tu dispositivo.";}
    });
    const esMinimal=()=>["zenon","dark_minimal"].includes(options.estilo);
    const generoElegido=()=>options.estilo==="goa"?(options.perfil_goa==="new"?"new_goa":options.perfil_goa==="clasico"?"goa":"goa_anterior"):options.estilo;
    function estiloElegido(v){
      if(v===generoElegido())return;
      const perfil=v==="new_goa"?"new":v==="goa_anterior"?"":v==="goa"?"clasico":"";
      if(v==="new_goa"||v==="goa_anterior")v="goa";
      const previo=snapshot();
      if(Object.keys(previo.secciones).length&&!confirm("¿Cambiar estilo y limpiar los ajustes particulares de escenas?"))return;
      const d={...defaults};
      for(const k of ["nombre","seed","tonica","compases","climax","reparto","rutas_base","afinacion","patches_roles","adaptar","curvas_desarrollo","junto","kit_salida","kit_canal","kit_fills","kit_caja","kit_tom","impacto_nota","pads_cohesivos","pads_contextuales"])
        if(k in previo)d[k]=previo[k];
      Object.assign(d,{estilo:v,perfil_goa:perfil,narrativa:"auto",
        registro_cuidado:true,contexto:false,
        bpm:({goa:145,classic:142,modern:148,chillgressive:120,dark_minimal:140,zenon:138})[v]});
      if(["dark_minimal","zenon"].includes(v)){
        Object.assign(d,{raga:"",viaje_climax:"",intro_compases:0,obertura_tipo:"anterior",minimal_situaciones:true,lead_hibrido:false,
          registro_cuidado:false,contexto:false,preservar_frases:true,rejilla_recta:true,
          fraseo_musical:true,usar_transiciones:true,entradas_preparadas:false,remates:true,
          impactos:false,ornamentos:0,fractal:0,psicodelia:70,hipnosis:90,complejidad:v==="zenon"?65:30,
          desarrollo:40,dialogo:30,acompanamiento:15,ambientacion:65,transiciones:80,variacion_bombo:0,nivel_redoble:80,nivel_caja:75,
          inspiracion_biblioteca:false,armonia_variada:true});
      }else if(v==="chillgressive"){
        Object.assign(d,{raga:"",viaje_climax:"",intro_compases:24,obertura_tipo:"motivo",
          lead_hibrido:false,registro_cuidado:true,contexto:false,preservar_frases:true,
          rejilla_recta:true,fraseo_musical:true,usar_transiciones:true,entradas_preparadas:false,
          remates:false,impactos:false,ornamentos:0,fractal:0,psicodelia:65,hipnosis:80,
          complejidad:50,desarrollo:45,dialogo:55,acompanamiento:35,ambientacion:60,
          transiciones:45,variacion_bombo:5,inspiracion_biblioteca:false,armonia_variada:true});
      }
      openComposer(d);
      aviso("Estilo aplicado. Formación y seed conservadas.");
    }
    const preset=button("Penumbra · 140 BPM · Mi",()=>{
      if(Object.keys(options.secciones).length && !confirm("¿Restablecer los ajustes de escenas del borrador para usar Penumbra?"))return;
      const d=snapshot();
      if(options.estilo!=="goa"){
        const mantener=["nombre","seed","reparto","rutas_base","afinacion","patches_roles","adaptar","curvas_desarrollo","junto","kit_salida","kit_canal","kit_fills","kit_caja","kit_tom","impacto_nota","pads_cohesivos","pads_contextuales"];
        for(const k of Object.keys(d))if(!mantener.includes(k))delete d[k];
        for(const [k,v] of Object.entries(defaults))if(!(k in d))d[k]=v;
      }
      Object.assign(d,{secciones:{},estilo:"goa",perfil_goa:"clasico",narrativa:"penumbra",direccion_estable:false,
        tonica:"E",bpm:140,compases:240,climax:2,color_tonal:"auto",raga:"",intro_compases:16,
        obertura_tipo:"motivo",viaje_climax:"pico2",seed_riff:"",rejilla_recta:true,usar_transiciones:true,fraseo_musical:true});
      openComposer(d);
      aviso("Estructura Penumbra aplicada. Se conservan la semilla y los instrumentos.");
    });
    const caracteres=choice([["","Elegir carácter…"],["equilibrado","Equilibrado · según género"],["hipnotico","Hipnótico"],["misterioso","Misterioso"],["epico","Épico"],["acido","Ácido"],["atmosferico","Atmosférico"]],"",v=>{
      if(!v)return;
      const d=snapshot();
      if(Object.keys(d.secciones).length&&!confirm("¿Aplicar carácter sin los ajustes de escenas personalizados?"))return;
      const minimal=esMinimal(),chill=options.estilo==="chillgressive";
      const paletas={
        equilibrado:[75,85,55,50,45,30],hipnotico:[70,95,45,40,30,35],
        misterioso:[85,85,55,55,45,35],epico:[80,75,65,70,50,30],
        acido:[90,85,55,55,35,20],atmosferico:[65,85,40,35,25,55]};
      const [psicodelia,hipnosis,complejidad,desarrollo,dialogo,ambientacion]=paletas[v];
      Object.assign(d,{direccion_estable:true,contexto:false,registro_cuidado:true,
        inspiracion_biblioteca:false,fractal:0,psicodelia,hipnosis,
        complejidad:minimal?Math.min(complejidad,50):complejidad,
        desarrollo,dialogo,ambientacion,acompanamiento:minimal?15:chill?35:45,
        narrativa:minimal||chill?"auto":v==="hipnotico"?"hipnosis":"auto",secciones:{}});
      openComposer(d);
      aviso("Carácter aplicado. El género mantiene su lenguaje y se conservan seed e instrumentos.");
    });
    const expand=button("Mostrar todos los ajustes",()=>{
      const open=expand.textContent.startsWith("Mostrar");
      modal.querySelectorAll("details").forEach(d=>d.open=open);
      expand.textContent=open?"Plegar ajustes":"Mostrar todos los ajustes";
    });
    show(heading("Yantra Estudio · Componer",()=>{if(!busy)modal.hidden=true;}),
      sec(node("b",{textContent:"01   Instrumentos"}),total,
        panel("Roles, rutas y cambios de patch",
        ctl("Adaptar composición al número de instrumentos",check(options.adaptar,v=>put("adaptar",v))),
        ctl("Dar espacio a roles seleccionados",check(options.roles_equilibrados,v=>put("roles_equilibrados",v))),
        ctl("Usar octava por máquina de Conexiones",check(options.calibracion_midi,v=>put("calibracion_midi",v))),
        node("p",{textContent:"Patch opcional por rol compartido. Deja todos vacíos para mantener el sonido o indica un programa por cada rol del canal. Se puede editar después en el carril de patches."}),
        node("p",{textContent:"Las voces en una misma salida y canal se alternan. La base utiliza canales propios."}),...filas),
        panel("Base, batería y auxiliares",...baseRows)),
      sec(row(node("b",{textContent:"02   Tema"}),duration),presetPanel(),row(node("b",{textContent:"Preset compositivo"}),preset),
      fields(ctl("Nombre",input(options.nombre,{type:"text",maxLength:48},v=>put("nombre",v))),
        ctl("Estilo",choice([["goa","Goa clásico"],["new_goa","New Goa"],["goa_anterior","Goa anterior"],["classic","Psytrance clásico"],["modern","Psytrance moderno"],["chillgressive","Chillgressive"],["dark_minimal","Minimal Dark"],["zenon","Minimal Zen"]],generoElegido(),estiloElegido)),
        ctl("Forma Minimal",choice([["true","Situaciones sostenidas"],["false","Anterior · relevos cortos"]],String(options.minimal_situaciones),v=>put("minimal_situaciones",v==="true"))),
        ctl("Tónica",choice(["C","C#","D","D#","E","F","F#","G","G#","A","A#","B"].map(v=>[v,v]),options.tonica,v=>put("tonica",v))),
        ctl("BPM",n("bpm",100,180)),ctl("Compases",n("compases",64,384,4)),
        ctl("Clímax",choice([["1","1"],["2","2"]],String(options.climax),v=>put("climax",Number(v))))),
        fields(field("Aplicar carácter",caracteres),ctl("Dirección musical",choice([["true","Coherente · género y registro"],["false","Anterior · compatibilidad"]],String(options.direccion_estable),v=>put("direccion_estable",v==="true")))),
        panel("Narrativa y controles finos",fields(ctl("Narrativa",choice(formas,options.narrativa,v=>put("narrativa",v)))),fields(range("psicodelia","Profundidad psicodélica"),range("hipnosis","Hipnosis"),range("complejidad","Complejidad"))),
        node("p",{textContent:options.estilo==="chillgressive"?"Forma Chillgressive: dos mareas, descanso armónico y retorno melódico. Planifica para editar cada escena.":""}),
        panel("Solista y remates",fields(
          ctl("Remates de sintes y bajo",check(options.remates_frase,v=>put("remates_frase",v))),
          ctl("Seed del riff",input(options.seed_riff,{type:"text",maxLength:64,placeholder:"Seed del tema"},v=>put("seed_riff",v))))),
        row(ctl("Semilla",seed),fresh,copy,star,three),variants,recent,favorites),
      sec(row(node("b",{textContent:"03   Ajustes opcionales"}),expand),
        panel("Tonalidad, raga y bombo",
        fields(ctl("Color tonal (sin raga)",choice([["auto","Variado según seed"],["anterior","Anterior por estilo"],["menor","Menor natural"],["dorico","Dórico"],["frigio","Frigio"],["menor_armonica","Menor armónica"],["frigio_dominante","Frigio dominante"],["hungara_menor","Húngara menor"],["doble_armonica","Doble armónica"]],options.color_tonal,v=>put("color_tonal",v))),ctl("Bajo con articulación definida",check(options.bajo_definido,v=>put("bajo_definido",v)))),
        fields(ctl("Raga / color modal",choice([["","Sin raga"],["bhairav","Bhairav · doble armónica"],["bhairavi","Bhairavi · frigia"],["todi","Todi"],["marwa","Marwa"],["hijaz","Hijaz"]],options.raga,v=>put("raga",v))),ctl("Narrativa melódica de raga",check(options.raga_narrativa,v=>put("raga_narrativa",v))),range("ornamentos","Adornos de raga"),range("variacion_bombo","Variación de bombo"))),
        panel("Fraseo, registro e introducción",
        fields(range("fractal","Acentos fractales · 1/16 recto")),
        fields(range("motivo_comun","Motivo común"),range("ciclos","Ciclos entrelazados")),
        fields(ctl("Moderar agudos por frase",check(options.registro_cuidado,v=>put("registro_cuidado",v))),ctl("Contexto de frases (experimental)",check(options.contexto,v=>put("contexto",v))),ctl("Lead riff / melódico",check(options.lead_hibrido,v=>put("lead_hibrido",v))),ctl("Rejilla 1/16 sin tresillos",check(options.rejilla_recta,v=>put("rejilla_recta",v))),ctl("Preparar entradas importantes",check(options.entradas_preparadas,v=>put("entradas_preparadas",v))),ctl("Intro (compases; 0 automática)",n("intro_compases",0,64,4))),
        fields(ctl("Preservar secuencias completas",check(options.preservar_frases,v=>put("preservar_frases",v))),ctl("Obertura",choice([["motivo","Motivo de la segunda escena"],["anterior","Anterior"],["auto","Según seed"],["atmosferica","Atmosférica"],["ritual","Ritual"],["espacial","Espacial"],["cinematica","Cinemática"]],options.obertura_tipo,v=>put("obertura_tipo",v))),
          ctl("Forma obertura",choice([["auto","Según seed"],["crece","Creciente"],["golpe","Golpe"],["ola","Ola"],["respiro","Respiro"]],options.obertura_forma,v=>put("obertura_forma",v)))),
        fields(ctl("Seed obertura",input(options.obertura_seed,{type:"text",maxLength:64,placeholder:"Seed de sección"},v=>put("obertura_seed",v))),ctl("Percusión obertura",choice([["auto","Según paleta"],["ninguna","Ninguna"],["ritual","Ritual suave"]],options.obertura_percusion,v=>put("obertura_percusion",v))))),
        panel("Evolución, armonía y diálogo",
        fields(range("desarrollo","Desarrollo de motivos"),range("memoria_motivos","Retorno de motivos"),ctl("Viaje automático",choice([["","Según perfil / manual"],["pico1","Clímax I"],["pico2","Clímax II"]],options.viaje_climax,v=>put("viaje_climax",v)))),
        fields(range("evolucion","Evolución de frases"),range("dialogo","Diálogo entre voces"),range("acompanamiento","Variación de acompañamientos")),
        node("p",{textContent:"Umbral de Sombra usa un lead con apoyos en negras en el tramo lento. Con color automático pasa de menor a frigio durante Viaje. Paralaje reserva el riff para el último clímax, hasta 16 compases. Según seed combina desarrollos distintos. El riff puede quedar fuera del tema. Las ragas conservan su propio desarrollo. Previsualiza para ver el reparto."})),
        panel("Transiciones y ambiente",
        fields(ctl("Generar transiciones",check(options.usar_transiciones,v=>put("usar_transiciones",v))),range("transiciones","Frecuencia de transiciones"),range("ambientacion","FX y texturas")),
        fields(ctl("Crash en llegadas importantes",check(options.impactos,v=>put("impactos",v)))),
        panel("MC-101 · rutas, beat, fills y niveles",
        fields(ctl("MC-101 · beat, redobles y crash",check(options.kit_fills,v=>put("kit_fills",v))),
          ctl("Salida del kit",lista(options.kit_salida,v=>put("kit_salida",v))),ctl("Canal",n("kit_canal",1,16))),
        node("p",{textContent:"Beat conjunto · solo capas sobre la Circuit. Edita los sonidos en las filas del kit de Estudio. "+filasKit.map(f=>f.nombre+" "+f.nota).join(" · ")}),
        fields(ctl("Fills completos con remate",check(options.remates,v=>put("remates",v))),
          ctl("Crash MC-101",choice([["-1","Sin crash"],...filasKit.map(f=>[String(f.nota),f.nombre+" · "+f.nota])],String(options.impacto_nota),v=>put("impacto_nota",Number(v))))),
        fields(range("nivel_ride","Ride MC-101"),ctl("Bombo del fill %",n("nivel_bombo",0,150)),ctl("Caja del fill %",n("nivel_caja",0,150))),
        fields(range("nivel_redoble","Fuerza MIDI de redobles"),range("nivel_crash","Fuerza MIDI del crash")),
        reparar,node("p",{textContent:"El bombo del uno es un refuerzo del kit, desactivado por defecto. Los perfiles oscuros también admiten fills suaves en la pista de batería principal."})),
        panel("Armonía, contexto y biblioteca",
        fields(ctl("Armonía variada",check(options.armonia_variada,v=>put("armonia_variada",v))),
               ctl("Acompañamiento del pad",choice([["original","Original"],["cohesivo","Cohesivo · conserva acordes"],["contextual","Contextual · ajuste de notas (experimental)"]],options.pads_cohesivos?(options.pads_contextuales?"contextual":"cohesivo"):"original",v=>{options.pads_cohesivos=v!=="original";put("pads_contextuales",v==="contextual");})),
        ctl("Fraseo musical y transiciones contextuales",check(options.fraseo_musical,v=>put("fraseo_musical",v))),
        ctl("Inspiración de mi biblioteca",check(options.inspiracion_biblioteca,v=>{delete options.perfil_biblioteca;put("inspiracion_biblioteca",v);}))),
        fields(range("peso_biblioteca","Influencia de la biblioteca"),ctl("Voz inspirada",choice([["auto","Una voz según seed"],["lead","Lead"],["arp","Arpegio"],["contra","Contrapunto"],["acido","Ácido"],["eco","Respuesta"],["stabs","Stabs"],["espiral","Espiral"]],options.voz_biblioteca,v=>put("voz_biblioteca",v)))),
        button("Actualizar perfil de biblioteca",()=>{delete options.perfil_biblioteca;invalidate();})),
        node("details",{},[node("summary",{textContent:"Curvas de energía MIDI (opcional, verifica el mapa de tu sintetizador)"}),
          node("p",{textContent:"Sin CC no se envía automatización nueva. Rango editable. Puedes asignar el envío de delay/reverb o release si tu sinte lo admite. Para capas Goa/Psy: delay 1/4 sincronizado, realimentación moderada y colas envolventes; no hace falta recortar las notas. El filtro / matriz / LFO siguen disponibles. Verifica el mapa MIDI de cada máquina."}),
          ...["pulso","contra","arp","lead","acido","eco","stabs","espiral","pads","fx","texturas"].map(curva)]))),
      sec(row(preview,generate,button("Regenerar sección / voz",()=>{if(!busy)openRegenerar();})),status),result);
    function refresh(){
      duration.textContent=clock(options.compases)+" · "+options.compases+" compases";
      byLabel.get("Forma Minimal").closest("label").hidden=!esMinimal();
      byLabel.get("Narrativa").closest("label").hidden=["chillgressive","zenon","dark_minimal"].includes(options.estilo);
    }
    modal.firstElementChild.addEventListener("input",refresh);
    modal.firstElementChild.addEventListener("change",refresh);
    for(const label of ["Seed del riff","Seed obertura"]){
      const i=byLabel.get(label),parent=i.parentElement;
      parent.append(seedControl(i));
    }
    refresh();remember();
  }
  function openRegenerar(){
    const meta=E.arreglo?.compositor;
    if(!meta){aviso("Genera un tema antes de regenerar",true);return;}
    const data={seccion:meta.secciones[0].id,pista:"todas",seed:"",familia:"auto"};
    const status=node("p",{textContent:"Solo se sustituye el material de la sección o voz elegida. Conserva rutas, afinación y transiciones."});
    let busy=false;
    const run=button("Regenerar selección",async()=>{
      if(busy||!confirm("¿Reemplazar los clips seleccionados?"))return;
      busy=true;run.disabled=true;
      try{
        clearTimeout(E.guardando);
        const saved=await api("/api/estudio",{arreglo:E.arreglo});
        if(!saved.ok)throw new Error(saved.error||"No se pudo guardar la edición actual");
        const r=await api("/api/estudio/compositor/regenerar",data);
        E.arreglo=r.arreglo;E.historia=[];elegir([]);E.rango=null;pintar();
        modal.hidden=true;aviso("Selección regenerada");
      }catch(e){status.textContent=e.message;}
      finally{busy=false;run.disabled=false;}
    },true);
    show(heading("Regenerar material",()=>{if(!busy)openComposer();}),
      sec(fields(field("Sección",choice(meta.secciones.map(s=>[s.id,s.nombre]),data.seccion,v=>data.seccion=v)),
      field("Voz",choice([["todas","Toda la sección"],...Object.entries(meta.roles)],data.pista,v=>data.pista=v)),
      field("Seed nueva (vacía = automática)",seedControl(input("",{type:"text",maxLength:64},v=>data.seed=v))),
      field("Familia (solo voz individual)",choice(familias.filter(v=>v!=="tresillo"||!E.arreglo.compositor?.opciones?.rejilla_recta).map(v=>[v,v]),data.familia,v=>data.familia=v))),status,run));
  }
  function openTuning(){
    if(!E.arreglo)return;
    if(E.estado?.corriendo||E.estado?.reloj)return aviso("Detén la reproducción antes de cambiar rutas o afinación",true);
    const original=E.arreglo;
    const tracks=original.pistas.filter(p=>["notas","bateria","kit"].includes(p.tipo)).map(p=>({...p}));
    const stats=node("p",{textContent:"Afinación en semitonos (−12 = una octava abajo). Las secuencias pueden compartir instrumento. Los CC afectan a todo el canal."});
    const rows=tracks.map(p=>sec(node("b",{textContent:p.nombre}),fields(
      field("Salida",choice([...new Set(["",...E.salidas,p.salida])].map(v=>[v,v||"Sin salida"]),p.salida,v=>{p.salida=v;})),
      field("Canal",input(p.canal,{type:"number",min:1,max:16},v=>{p.canal=Number(v);})),
      ...(p.tipo!=="notas"?[]:[field("Semitonos",input(p.afinacion||0,{type:"number",min:-48,max:48,step:1},v=>{p.afinacion=Number(v);}))]),
      field("Silencio",choice([["0","No"],["1","Sí"]],p.mute?"1":"0",v=>{p.mute=v==="1";}))
    )));
    show(heading("Afinación y rutas MIDI",()=>{modal.hidden=true;}),sec(stats,button("Aplicar",async()=>{
      if(E.arreglo!==original||E.estado?.corriendo||E.estado?.reloj){stats.textContent="El estado cambió. Cierra y vuelve a abrir.";return;}
      const used=new Map();
      for(const p of tracks){
        if(!p.salida)p.mute=true;
        if(!Number.isInteger(p.canal)||p.canal<1||p.canal>16||
          (p.tipo==="notas"&&(!Number.isInteger(p.afinacion??0)||Math.abs(p.afinacion??0)>48))){stats.textContent="Canal o afinación fuera del rango.";return;}
        const k=JSON.stringify([p.salida,p.canal]);
        if(!p.mute){const seq=/^sec[0-7]$/.test(p.id);
          if(used.has(k)&&!(used.get(k)&&seq)){stats.textContent="Ruta reservada por otra pista: "+p.nombre;return;}used.set(k,seq);}
      }
      cambio(a=>{for(const p of tracks){const dest=a.pistas.find(t=>t.id===p.id);Object.assign(dest,{salida:p.salida,canal:p.canal,mute:p.mute,afinacion:p.afinacion||0});}
        const kit=tracks.find(p=>p.id==="impacto"&&p.tipo==="kit");
        if(kit&&a.compositor?.opciones.kit_fills)Object.assign(a.compositor.opciones,{kit_salida:kit.salida,kit_canal:kit.canal});
        if(a.compositor?.opciones.reparto){
          const asignadas=tracks.filter(p=>/^sec[0-7]$/.test(p.id)&&p.salida&&!p.mute);
          if(asignadas.length)a.compositor.opciones.reparto=Object.fromEntries(asignadas.map(p=>[p.id,{salida:p.salida,canal:p.canal}]));
        }
        if(a.compositor?.opciones.rutas_base)for(const p of tracks)if(p.id in a.compositor.opciones.rutas_base)a.compositor.opciones.rutas_base[p.id]={salida:p.mute?"":p.salida,canal:p.canal};
        if(a.compositor)a.compositor.opciones.afinacion=Object.fromEntries(tracks.filter(p=>p.tipo==="notas").map(p=>[p.id,p.afinacion||0]));});
      modal.hidden=true;aviso("Afinación y rutas actualizadas");
    },true)),...rows);
  }
  $("es-compositor").addEventListener("click",()=>openComposer());
  $("es-afinar").addEventListener("click",openTuning);
  function openMixer(){
    const tracks=E.arreglo?.pistas||[], rows=[], edits=new Map();
    for(const p of tracks){
      if(!["kit","bateria"].includes(p.tipo))continue;
      const kit=p.tipo==="kit", levels={...p.mezcla_drum};
      const title=node("b",{textContent:[p.nombre||p.id,p.salida||"Sin salida","Canal "+p.canal].join(" · ")});
      const shared=p.salida&&tracks.some(t=>t!==p&&!t.mute&&t.salida===p.salida&&t.canal===p.canal);
      if(shared&&!p.mute){
        rows.push(sec(title,"Ruta compartida. Separá las salidas o silenciá la otra pista para mezclar."));
        continue;
      }
      edits.set(p.id,levels);
      const sounds=kit?p.filas||[]:[60,62,64,65].map((nota,i)=>({nota,nombre:"Drum "+(i+1),cc:[12,23,45,53][i]}));
      const seen=new Set(), controls=[];
      for(const {nombre,nota,cc} of sounds){
        if(seen.has(nota))continue;
        seen.add(nota);
        const name=(nombre||"Nota")+" · "+nota+(kit?"":" · CC "+cc);
        if(!kit&&(p.auto?.[cc]?.length||p.mod?.filas?.some(f=>f.on&&+f.cc===cc))){
          controls.push(field(name,"Automatizado"));
          continue;
        }
        const out=node("output");
        const refresh=()=>{out.textContent=kit?(levels[nota]??100)+" %":String(levels[nota]??"Manual")};
        const slider=input(levels[nota]??100,{type:"range",min:0,max:kit?150:127,step:1,"aria-label":name},v=>{
          levels[nota]=Number(v);refresh();
        });
        refresh();
        controls.push(field(name,fields(slider,out,button(kit?"100 %":"Manual",()=>{
          delete levels[nota];slider.value=100;refresh();
        }))));
      }
      rows.push(sec(title,node("p",{textContent:kit?"Velocidad por nota, incluidos fills y crash. 100 % conserva la interpretación. 0 silencia.":"Circuit Tracks · Nivel de 0 a 127. Manual deja de enviar el CC y conserva el último nivel en la máquina."}),fields(...controls)));
    }
    if(!rows.length)return aviso("Agregá una pista de batería o kit para mezclar");
    show(heading("Mixer de batería",()=>modal.hidden=true),...rows,fields(button("Aplicar",()=>{
      cambio(a=>{
        for(const p of a.pistas){
          const levels=edits.get(p.id);
          if(!levels)continue;
          if(Object.keys(levels).length)p.mezcla_drum={...levels};
          else delete p.mezcla_drum;
        }
      });
      modal.hidden=true;aviso("Mezcla aplicada al arreglo");
    },true)));
  }
  $("es-afinar").after(button("Mixer batería",openMixer));
})();
