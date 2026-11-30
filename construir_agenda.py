#!/usr/bin/env python3
"""construir_agenda.py — genera citas.html: agenda propia del negocio.

Firma compatible con la API de mitarjeta.mx, para que el reemplazo sea trivial:
  GET  /api/agenda/<slug>/slots?sv=&dur=&desde=&hasta=
  POST /api/agenda/<slug>/reservar

Uso:  python construir_agenda.py <carpeta> [url_api]
"""
import json, os, sys, html

def e(t):
    return html.escape(str(t), quote=True)

def construir(carpeta, api=None):
    n = json.load(open(os.path.join(carpeta, 'negocio.json'), encoding='utf-8'))
    p = n['paleta']
    api = api or n.get('api_agenda') or 'http://127.0.0.1:8790'

    servicios = []
    for g in n['servicios']:
        for it in g['items']:
            servicios.append({
                'n': it['n'], 'min': it.get('min', 60), 'p': it.get('p'),
                'img': it.get('img', ''), 'g': g['grupo'], 'd': it.get('d', ''),
            })
    datos = json.dumps(servicios, ensure_ascii=False)

    marca = e(n['marca']); tagline = e(n['tagline']); telefono = e(n['telefono'])
    slug = json.dumps(n['slug']); wa = json.dumps(n['whatsapp'])
    api_js = json.dumps(api)

    doc = f"""<!DOCTYPE html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Agendar · {marca}</title>
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Playfair+Display:wght@600;700&family=Raleway:wght@400;500;600;700&family=JetBrains+Mono:wght@500&display=swap" rel="stylesheet">
<style>
:root{{--verde-900:{p['verde_900']};--verde-700:{p['verde_700']};--crema:{p['crema']};--tinta:{p['tinta']};--linea:#d4c3b9}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--crema);color:var(--tinta);font-family:'Raleway',system-ui,sans-serif}}
.top{{background:linear-gradient(165deg,#14281c,#193622 60%,#233f2c);color:#fff;padding:22px 18px 26px;text-align:center}}
.top h1{{font-family:'Playfair Display',serif;font-size:1.7rem;margin:0 0 4px}}
.top p{{margin:0;font-size:.78rem;letter-spacing:.22em;text-transform:uppercase;color:#c6e8ca}}
.volver{{display:inline-block;margin-top:10px;color:#c6e8ca;font-size:.85rem;text-decoration:none}}
.paso{{background:#fff;margin:14px;border-radius:20px;border:1px solid var(--linea);padding:18px;box-shadow:0 6px 22px rgba(28,28,24,.06)}}
.paso h2{{font-family:'Playfair Display',serif;font-size:1.2rem;margin:0 0 12px;display:flex;align-items:center;gap:10px}}
.num{{flex:0 0 auto;width:26px;height:26px;border-radius:50%;background:var(--verde-700);color:#fff;display:grid;place-items:center;font-size:.85rem;font-weight:700}}
#buscar,#nombre,#tel,#nota{{width:100%;padding:13px 14px;border-radius:12px;border:1.5px solid var(--linea);font:inherit;font-size:1rem;background:#fffdf8;color:var(--tinta)}}
#buscar:focus,#nombre:focus,#tel:focus,#nota:focus{{outline:none;border-color:var(--verde-700);box-shadow:0 0 0 3px rgba(71,101,78,.14)}}
#buscar::placeholder,#nombre::placeholder,#tel::placeholder,#nota::placeholder{{color:#7a6a60;opacity:1}}
.resumen{{position:sticky;bottom:0;z-index:5;margin:0 14px 16px;display:none;align-items:center;gap:12px;
  background:rgba(255,253,248,.98);border:1px solid var(--linea);border-radius:16px;padding:12px 14px;
  box-shadow:0 -4px 22px rgba(28,28,24,.12)}}
.resumen.on{{display:flex}}
.resumen .r1{{flex:1;min-width:0}}
.resumen .rn{{font-weight:700;font-size:.92rem;display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.resumen .rm{{font-family:'JetBrains Mono',monospace;font-size:.75rem;color:#50443d}}
.resumen button{{flex:0 0 auto;border:0;background:var(--verde-700);color:#fff;border-radius:999px;padding:11px 18px;font:inherit;font-weight:700;cursor:pointer}}
.dias{{scroll-snap-type:x mandatory;-webkit-overflow-scrolling:touch}}
.dia{{scroll-snap-align:start}}
.lista{{margin:12px 0 0;max-height:340px;overflow:auto}}
.op{{display:flex;align-items:center;gap:12px;width:100%;text-align:left;background:#fff;border:1.5px solid var(--linea);border-radius:14px;padding:11px;margin-bottom:9px;cursor:pointer;font:inherit}}
.op img{{width:52px;height:52px;border-radius:10px;object-fit:cover;flex:0 0 auto;background:#f1ede7}}
.op .txt{{flex:1;min-width:0}}
.op .nom{{font-weight:700;display:block;line-height:1.25}}
.op .sub{{font-family:'JetBrains Mono',monospace;font-size:.76rem;color:#50443d}}
.op .pr{{font-family:'JetBrains Mono',monospace;font-size:.86rem;font-weight:600;white-space:nowrap}}
.op[aria-pressed="true"]{{border-color:var(--verde-700);border-width:2px;background:#f2f9f4}}
.oculto{{display:none!important}}
.dias{{display:flex;gap:8px;overflow-x:auto;padding-bottom:6px}}
.dia{{flex:0 0 auto;min-width:64px;padding:10px 6px;border-radius:12px;border:1.5px solid var(--linea);background:#fff;cursor:pointer;font:inherit;text-align:center}}
.dia .d{{display:block;font-size:.7rem;text-transform:uppercase;letter-spacing:.08em;color:#50443d}}
.dia .n{{font-family:'JetBrains Mono',monospace;font-size:1.1rem;font-weight:600}}
.dia[aria-pressed="true"]{{background:var(--verde-700);border-color:var(--verde-700);color:#fff}}
.dia[aria-pressed="true"] .d{{color:#c6e8ca}}
.horas{{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-top:12px}}
.hora{{padding:12px 4px;border-radius:10px;border:1.5px solid var(--linea);background:#fff;cursor:pointer;font-family:'JetBrains Mono',monospace;font-size:.9rem}}
.hora[aria-pressed="true"]{{background:var(--tinta);border-color:var(--tinta);color:#fff;font-weight:600}}
.btn{{width:100%;padding:16px;border-radius:999px;border:0;background:var(--verde-700);color:#fff;font-weight:700;font-size:1.02rem;font-family:'Raleway';cursor:pointer;margin-top:8px}}
.btn:disabled{{opacity:.45;cursor:not-allowed}}
.nota{{margin:10px 0 0;font-size:.86rem;color:#50443d;line-height:1.5}}
.aviso{{margin:10px 0 0;font-size:.9rem;padding:12px;border-radius:12px;background:#fff3d6;border:1px solid #e8cd8a}}
.ok{{text-align:center;padding:8px 0}}
.ok .cir{{width:64px;height:64px;display:grid;place-items:center;border-radius:50%;background:#c6e8ca;color:#193622;display:grid;place-items:center;margin:0 auto 12px;font-size:30px}}
.ok h3{{font-family:'Playfair Display',serif;font-size:1.4rem;margin:0 0 6px}}
.folio{{font-family:'JetBrains Mono',monospace;font-size:.8rem;color:#50443d}}
@media(prefers-reduced-motion:reduce){{*{{transition:none!important;animation:none!important}}}}
</style></head><body>
<div class="top"><h1>{marca}</h1><p>{tagline}</p><a class="volver" href="./">← Volver a la tarjeta</a></div>
<form id="f">
<section class="paso"><h2><span class="num">1</span>Elige tu servicio</h2>
<input id="buscar" type="search" placeholder="Buscar servicio…" autocomplete="off"><div class="lista" id="lista"></div></section>
<section class="paso"><h2><span class="num">2</span>Elige el día</h2><div class="dias" id="dias"></div>
<div class="aviso oculto" id="sinfechas">No hay horarios libres esas semanas.</div></section>
<section class="paso"><h2><span class="num">3</span>Elige la hora</h2><div class="horas" id="horas"></div>
<p class="nota" id="nota-horas">Primero elige un servicio.</p></section>
<section class="paso"><h2><span class="num">4</span>Tus datos</h2>
<input id="nombre" placeholder="Tu nombre" autocomplete="name">
<input id="tel" placeholder="WhatsApp (10 dígitos)" inputmode="tel" autocomplete="tel" style="margin-top:10px">
<input id="nota" placeholder="Algo que Moni deba saber (opcional)" style="margin-top:10px">
<p class="nota">Al reservar se aparta tu lugar. Moni te confirma por WhatsApp.</p>
<p class="nota" id="fuente" style="font-size:.78rem"></p>
<button class="btn" id="enviar" type="submit" disabled>Confirmar cita</button>
<div class="aviso oculto" id="error"></div></section>
</form>
<div class="resumen" id="resumen-barra" aria-live="polite">
  <div class="r1"><span class="rn" id="rb-nom">—</span><span class="rm" id="rb-meta"></span></div>
  <button type="button" id="rb-btn">Ir a mis datos</button>
</div>
<section class="paso oculto" id="modo-wa">
<div class="ok"><div class="cir" style="background:#c6e8ca"><svg viewBox="0 0 24 24" width="30" height="30" fill="none" stroke="#193622" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 11.5a8.4 8.4 0 0 1-9 8.4 9 9 0 0 1-4.2-1L3 20l1.2-4.4A8.4 8.4 0 0 1 12 3a8.4 8.4 0 0 1 9 8.5z"/></svg></div>
<h3>Aparta por WhatsApp</h3>
<p class="nota" id="mw-msg">La agenda automática no está disponible ahora.</p>
</div>
<a class="btn" style="display:block;text-align:center;text-decoration:none" id="mw-btn" href="#">Escribirle a Moni</a>
</section>
<section class="paso oculto" id="exito"><div class="ok"><div class="cir">✓</div>
<h3>¡Cita apartada!</h3><p id="resumen"></p><p class="folio" id="folio"></p>
<p class="nota">Moni te confirma por WhatsApp. Para cambios: {telefono}.</p></div>
<a class="btn" style="display:block;text-align:center;text-decoration:none" id="wa" href="#">Escribir por WhatsApp</a></section>
<script>
var SERVICIOS = {datos};
var API = {api_js}; var SLUG = {slug}; var WA = {wa};
var sel = {{servicio:null, dia:null, hora:null}}; var API_LISTA=false;
var elLista=document.getElementById('lista'), elDias=document.getElementById('dias'), elHoras=document.getElementById('horas');
var elNota=document.getElementById('nota-horas'), elBtn=document.getElementById('enviar'), elBuscar=document.getElementById('buscar');
var elError=document.getElementById('error');
function pre(q){{[].forEach.call(document.querySelectorAll(q),function(b){{b.setAttribute('aria-pressed','false')}})}}
function dinero(p){{return p?'$'+p.toLocaleString('es-MX'):'Cotiza'}}
function pintarLista(filtro){{
  filtro=(filtro||'').toLowerCase(); elLista.innerHTML='';
  SERVICIOS.filter(function(s){{return s.n.toLowerCase().indexOf(filtro)>=0}}).forEach(function(s){{
    var b=document.createElement('button'); b.type='button'; b.className='op';
    b.setAttribute('aria-pressed', sel.servicio && sel.servicio.n===s.n ? 'true':'false');
    b.innerHTML=(s.img?'<img src="'+s.img+'" alt="" loading="lazy">':'')+
      '<span class="txt"><span class="nom">'+s.n+'</span><span class="sub">'+s.min+' min · '+s.g+'</span></span>'+
      '<span class="pr">'+dinero(s.p)+'</span>';
    b.onclick=function(){{sel.servicio=s; sel.dia=null; sel.hora=null; pintarLista(elBuscar.value); cargarDias();}};
    elLista.appendChild(b);
  }});
  if(!elLista.children.length) elLista.innerHTML='<p class="nota">Sin resultados</p>';
}}
function hoyISO(off){{var d=new Date(); d.setDate(d.getDate()+off);
  return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0')}}
function cargarDias(){{
  elDias.innerHTML=''; elHoras.innerHTML=''; sel.dia=null; sel.hora=null; actualizar();
  if(!sel.servicio){{elNota.textContent='Primero elige un servicio.'; return}}
  elNota.textContent='Buscando horarios…';
  fetch(API+'/api/agenda/'+SLUG+'/slots?dur='+sel.servicio.min+'&desde='+hoyISO(0)+'&hasta='+hoyISO(60))
   .then(function(r){{return r.json()}}).then(function(d){{
     if(!d.dias || !d.dias.length){{document.getElementById('sinfechas').classList.remove('oculto');
       elNota.textContent='Sin horarios disponibles.'; return}}
     document.getElementById('sinfechas').classList.add('oculto');
     var ft=document.getElementById('fuente');
     if(ft) ft.textContent=(d.fuente==='google'?'Disponibilidad sincronizada con el calendario de Moni.':'Disponibilidad actualizada hace unos minutos.');
     d.dias.forEach(function(x){{var dt=new Date(x.fecha+'T12:00:00');
       var b=document.createElement('button'); b.type='button'; b.className='dia'; b.dataset.fecha=x.fecha;
       b.innerHTML='<span class="d">'+dt.toLocaleDateString('es-MX',{{weekday:'short'}})+'</span><span class="n">'+dt.getDate()+'</span>';
       b.onclick=function(){{pre('.dia'); b.setAttribute('aria-pressed','true'); sel.dia=x; sel.hora=null; pintarHoras();}};
       elDias.appendChild(b);}});
     elNota.textContent='Elige el día y la hora.';
   }}).catch(function(){{elNota.textContent='No pude leer la agenda. Escríbele por WhatsApp.';}});
}}
function pintarHoras(){{
  elHoras.innerHTML='';
  (sel.dia?sel.dia.slots:[]).forEach(function(h){{
    var b=document.createElement('button'); b.type='button'; b.className='hora'; b.textContent=h;
    b.setAttribute('aria-pressed', sel.hora===h?'true':'false');
    b.onclick=function(){{pre('.hora'); b.setAttribute('aria-pressed','true'); sel.hora=h; actualizar();}};
    elHoras.appendChild(b);
  }});
  elNota.textContent=sel.dia?(sel.dia.slots.length+(sel.dia.slots.length===1?' horario libre':' horarios libres')):'Elige un día.';
  actualizar();
}}
function listo(){{return !!(sel.servicio && sel.dia && sel.hora &&
  document.getElementById('nombre').value.trim() &&
  document.getElementById('tel').value.replace(/\\D/g,'').length>=10)}}
function actualizar(){{
  elBtn.disabled=!listo();
  var rb=document.getElementById('resumen-barra');
  if(sel.servicio||sel.dia||sel.hora){{
    rb.classList.add('on');
    document.getElementById('rb-nom').textContent=sel.servicio?sel.servicio.n:'Elige un servicio';
    var partes=[];
    if(sel.dia){{var dt=new Date(sel.dia.fecha+'T12:00:00');
      partes.push(dt.toLocaleDateString('es-MX',{{weekday:'short',day:'numeric',month:'short'}}));}}
    if(sel.hora)partes.push(sel.hora);
    document.getElementById('rb-meta').textContent=partes.join(' · ')||(sel.servicio?sel.servicio.min+' min':'');
  }} else rb.classList.remove('on');
}}
document.getElementById('rb-btn').addEventListener('click',function(){{
  var obj=document.getElementById('nombre');
  obj.scrollIntoView({{behavior:'smooth',block:'center'}}); obj.focus({{preventScroll:true}});
}});
['nombre','tel'].forEach(function(id){{document.getElementById(id).addEventListener('input',actualizar)}});
document.getElementById('f').addEventListener('submit',function(ev){{
  ev.preventDefault(); elError.classList.add('oculto');
  var cuerpo={{nombre:document.getElementById('nombre').value.trim(),
    telefono:document.getElementById('tel').value.trim(),
    servicio:sel.servicio.n, dur:sel.servicio.min,
    fecha:sel.dia.fecha, hora:sel.hora,
    nota:document.getElementById('nota').value.trim()}};
  elBtn.disabled=true; elBtn.textContent='Apartando…';
  fetch(API+'/api/agenda/'+SLUG+'/reservar',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify(cuerpo)}})
   .then(function(r){{return r.json()}}).then(function(d){{
     if(!d.ok){{elError.textContent=d.error||'No se pudo apartar.'; elError.classList.remove('oculto');
       elBtn.textContent='Confirmar cita'; elBtn.disabled=false; cargarDias(); return}}
     var dt=new Date(sel.dia.fecha+'T12:00:00');
     document.getElementById('resumen').textContent=sel.servicio.n+' · '+
       dt.toLocaleDateString('es-MX',{{weekday:'long',day:'numeric',month:'long'}})+' a las '+sel.hora;
     document.getElementById('folio').textContent='Folio '+d.folio;
     document.getElementById('wa').href='https://wa.me/'+WA+'?text='+
       encodeURIComponent('Hola Moni, aparté cita: '+cuerpo.servicio+' el '+cuerpo.fecha+' a las '+cuerpo.hora+'.');
     document.getElementById('f').classList.add('oculto');
     document.getElementById('modo-wa').classList.add('oculto');
     document.getElementById('resumen-barra').classList.remove('on');
     document.getElementById('exito').classList.remove('oculto');
     window.scrollTo(0,0);
   }}).catch(function(){{elError.textContent='Sin conexión con la agenda. Escríbele por WhatsApp.';
     elError.classList.remove('oculto'); elBtn.textContent='Confirmar cita'; elBtn.disabled=false;}});
}});
// La URL del backend se lee de agenda_estado.json (publicado por nube.py).
// Si no hay backend en línea, la agenda ofrece reservar por WhatsApp con todo prellenado.
function activarModoWa(motivo){{
  document.getElementById('f').classList.add('oculto');
  document.getElementById('sinfechas').classList.add('oculto');
  var box=document.getElementById('modo-wa');
  box.classList.remove('oculto');
  document.getElementById('mw-msg').textContent=motivo||'La agenda automática no está disponible ahora.';
  document.getElementById('mw-btn').href='https://wa.me/'+WA+'?text='+encodeURIComponent('Hola Moni, quiero agendar una cita. Servicio que me interesa: '+((sel.servicio&&sel.servicio.n)||'por definir')+'.');
}}
fetch('agenda_estado.json?t='+Date.now(),{{cache:'no-store'}})
  .then(function(r){{return r.ok?r.json():null}})
  .then(function(est){{
    if(est && est.api){{ API=est.api; API_LISTA=true; }}
    else {{ API_LISTA=false; activarModoWa('La agenda en línea está en pausa; aparta por WhatsApp y Moni te confirma.'); }}
    arrancar();
  }})
  .catch(function(){{ API_LISTA=false; activarModoWa('No pude consultar la agenda en línea.'); arrancar(); }});
function arrancar(){{
var qs=new URLSearchParams(location.search), pedido=qs.get('sv');
if(pedido){{var f=SERVICIOS.filter(function(s){{return s.n.toLowerCase()===pedido.toLowerCase()}})[0];
  if(f) sel.servicio=f;}}
pintarLista('');
if(sel.servicio) cargarDias();
}}
</script></body></html>"""

    open(os.path.join(carpeta, 'citas.html'), 'w', encoding='utf-8').write(doc)
    print('OK  citas.html  %d bytes' % len(doc))


if __name__ == '__main__':
    construir(sys.argv[1] if len(sys.argv) > 1 else '.', sys.argv[2] if len(sys.argv) > 2 else None)
