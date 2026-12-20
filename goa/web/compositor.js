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
  const basses = [["none","Sin bajo"],["rolling","Rolling"],["offbeat","Offbeat"]];
  function openComposer() {
    if (!E.arreglo) return aviso("Espera que cargue Estudio",true);
    const options = {nombre:"Yantra generativo",estilo:"goa",seed:"",tonica:"D#",bpm:145,compases:240,
      psicodelia:80,hipnosis:85,complejidad:60,evolucion:75,dialogo:70,climax:2,secciones:{},
      ...(E.arreglo.compositor?.opciones || {})};
    options.secciones=JSON.parse(JSON.stringify(options.secciones));
    options.afinacion=Object.fromEntries(E.arreglo.pistas.filter(p=>p.tipo==="notas").map(p=>[p.id,p.afinacion||0]));
    let plan=null, busy=false;
    const status=node("p",{textContent:"Previsualiza la estructura antes de generar. La generación sustituye el arreglo abierto."});
    const result=node("div");
    const controls=[];
    const invalidate=()=>{plan=null;result.replaceChildren();generate.disabled=true;};
    const put=(k,v)=>{options[k]=v;invalidate();};
    const ctl=(label, i)=>{controls.push(i);return field(label,i);};
    const n=(k,min,max,step=1)=>input(options[k],{type:"number",min,max,step},v=>put(k,Number(v)));
    const seed=input(options.seed,{type:"text",maxLength:64,placeholder:"Automática si está vacía"},v=>put("seed",v));
    const range=(k,label)=>{
      const val=node("span",{textContent:options[k]+"%"});
      const i=input(options[k],{type:"range",min:0,max:100,step:5},v=>{val.textContent=v+"%";put(k,Number(v));});
      controls.push(i);
      return field(label,node("div",{},[i,val]));
    };
    function locked(v) {
      busy=v;controls.forEach(c=>c.disabled=v);
      result.querySelectorAll("input,select,button").forEach(c=>c.disabled=v);
      preview.disabled=v;generate.disabled=v||!plan;
    }
    function draw() {
      result.replaceChildren();
      result.append(node("h3",{textContent:plan.secciones.length+" secciones · "+plan.opciones.compases+" compases"}));
      for (const s of plan.secciones) {
        const update=(k,v)=>{
          const obj=options.secciones[s.id] ||= {};
          if (v==="") delete obj[k]; else obj[k]=v;
        };
        const fraseo = (s.frases || []).map(f=>f.foco+(f.respuesta?" → "+f.respuesta:"")+(f.aliento?" · pausa":"")).join(" | ");
        result.append(sec(node("b",{textContent:(s.desde+1)+"–"+(s.desde+s.compases)+" · "+s.nombre+" · "+Math.round(s.energia*100)+"%"}),
          fields(field("Seed sección",input(options.secciones[s.id]?.seed||"",{type:"text",placeholder:s.seed,maxLength:64},v=>update("seed",v))),
            field("Armonía",choice(harmonies,s.armonia,v=>update("armonia",v))),
            field("Bajo",choice(basses,s.bajo,v=>update("bajo",v)))),
            ...(fraseo?[node("p",{textContent:fraseo,title:"Foco y respuesta cada 4 compases"})]:[])));
      }
    }
    const preview=button("Previsualizar",async()=>{
      if(busy)return;locked(true);plan=null;
      try{
        const r=await api("/api/estudio/compositor/plan",options); plan=r.plan;
        options.seed=plan.opciones.seed;seed.value=options.seed;draw();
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
        aviso("Tema generado. Revisa las rutas MIDI antes de tocar.");
      }catch(e){status.textContent=e.message;}
      finally{locked(false);}
    },true);
    generate.disabled=true;
    show(heading("Compositor · Yantra 2",()=>{if(!busy)modal.hidden=true;}),
      sec(fields(ctl("Nombre",input(options.nombre,{type:"text",maxLength:48},v=>put("nombre",v))),
        ctl("Estilo",choice([["goa","Goa"],["classic","Psytrance clásico"],["modern","Psytrance moderno"]],options.estilo,v=>put("estilo",v))),
        ctl("Seed del tema",seed),ctl("Tónica",choice(["C","C#","D","D#","E","F","F#","G","G#","A","A#","B"].map(v=>[v,v]),options.tonica,v=>put("tonica",v))),
        ctl("BPM",n("bpm",100,180)),ctl("Compases",n("compases",64,384,4)),
        ctl("Clímax",choice([["1","1"],["2","2"]],String(options.climax),v=>put("climax",Number(v))))),
        fields(range("psicodelia","Profundidad psicodélica"),range("hipnosis","Hipnosis"),range("complejidad","Complejidad")),
        fields(range("evolucion","Evolución de frases"),range("dialogo","Diálogo entre voces")),
        node("div",{className:"x-chips"},[preview,generate]),status),result);
  }
  function openTuning(){
    if(!E.arreglo)return;
    if(E.estado?.corriendo||E.estado?.reloj)return aviso("Detén la reproducción antes de cambiar rutas o afinación",true);
    const original=E.arreglo;
    const tracks=original.pistas.filter(p=>["notas","bateria"].includes(p.tipo)).map(p=>({...p}));
    const stats=node("p",{textContent:"Afinación en semitonos (−12 = una octava abajo). Asigna canales exclusivos a cada voz."});
    const rows=tracks.map(p=>sec(node("b",{textContent:p.nombre}),fields(
      field("Salida",choice([...new Set(["",...E.salidas,p.salida])].map(v=>[v,v||"Sin salida"]),p.salida,v=>{p.salida=v;})),
      field("Canal",input(p.canal,{type:"number",min:1,max:16},v=>{p.canal=Number(v);})),
      ...(p.tipo==="bateria"?[]:[field("Semitonos",input(p.afinacion||0,{type:"number",min:-48,max:48,step:1},v=>{p.afinacion=Number(v);}))]),
      field("Silencio",choice([["0","No"],["1","Sí"]],p.mute?"1":"0",v=>{p.mute=v==="1";}))
    )));
    show(heading("Afinación y rutas MIDI",()=>{modal.hidden=true;}),sec(stats,button("Aplicar",async()=>{
      if(E.arreglo!==original||E.estado?.corriendo||E.estado?.reloj){stats.textContent="El estado cambió. Cierra y vuelve a abrir.";return;}
      const used=new Set();
      for(const p of tracks){
        if(!p.salida)p.mute=true;
        if(!Number.isInteger(p.canal)||p.canal<1||p.canal>16||
          (p.tipo!=="bateria"&&(!Number.isInteger(p.afinacion??0)||Math.abs(p.afinacion??0)>48))){stats.textContent="Canal o afinación fuera del rango.";return;}
        const k=JSON.stringify([p.salida,p.canal]);
        if(!p.mute){if(used.has(k)){stats.textContent="Ruta MIDI repetida: "+p.nombre;return;}used.add(k);}
      }
      cambio(a=>{for(const p of tracks){const dest=a.pistas.find(t=>t.id===p.id);Object.assign(dest,{salida:p.salida,canal:p.canal,mute:p.mute,afinacion:p.afinacion||0});}
        if(a.compositor)a.compositor.opciones.afinacion=Object.fromEntries(tracks.filter(p=>p.tipo!=="bateria").map(p=>[p.id,p.afinacion||0]));});
      modal.hidden=true;aviso("Afinación y rutas actualizadas");
    },true)),...rows);
  }
  $("es-compositor").addEventListener("click",openComposer);
  $("es-afinar").addEventListener("click",openTuning);
})();
