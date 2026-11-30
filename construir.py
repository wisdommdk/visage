#!/usr/bin/env python3
"""construir.py — genera la tarjeta digital de un negocio desde negocio.json.

Un JSON por negocio -> un index.html autocontenido (CSS inline, sin JS de terceros),
más contacto.vcf, link de WhatsApp y bloque JSON-LD LocalBusiness para Google.

Uso:  python construir.py <carpeta>      (lee <carpeta>/negocio.json, escribe <carpeta>/index.html y <carpeta>/contacto.vcf)
"""
import json, sys, os, html, re
from datetime import datetime

MESES = ['enero','febrero','marzo','abril','mayo','junio','julio','agosto','septiembre','octubre','noviembre','diciembre']
DIAS = ['lunes','martes','miércoles','jueves','viernes','sábado','domingo']


def e(t):
    return html.escape(str(t), quote=True)


def precio(p):
    return f"${p:,}" if isinstance(p, int) else "Cotiza"


def vcf(n):
    tel = re.sub(r'[^\d+]', '', n['telefono'])
    return "\n".join([
        "BEGIN:VCARD", "VERSION:3.0",
        f"N:{e(n['marca'])};;;;", f"FN:{e(n['marca'])}",
        f"ORG:{e(n['marca'])} · {e(n['tagline'])}",
        f"TITLE:{e(n.get('principal',''))}",
        f"TEL;TYPE=CELL:{tel}",
        f"ADR;TYPE=WORK:;;{e(n['direccion'])};{e(n['colonia'])};{e['ciudad'] if False else e(n['ciudad'])};;{e(n['cp'])};México",
        f"URL:{e(n.get('redes',[{}])[0].get('url',''))}",
        "END:VCARD", ""])


def construir(carpeta):
    n = json.load(open(os.path.join(carpeta, 'negocio.json'), encoding='utf-8'))
    p = n['paleta']
    hoy = datetime.now().weekday()

    # horario con el día de hoy marcado
    filas_horario = []
    for i, (dia, h) in enumerate(n['horario']):
        cls = ' class="hoy"' if i == hoy else ''
        filas_horario.append(f'<tr{cls}><td>{e(dia)}</td><td>{e(h)}</td></tr>')

    # servicios agrupados
    bloques = []
    for g in n['servicios']:
        items = []
        for it in g['items']:
            precio_html = (f'<span class="precio">{precio(it["p"])}</span>'
                           if it['p'] else '<span class="precio cotiza">Cotiza</span>')
            items.append(
                f'<li class="serv"><div class="serv-txt"><h4>{e(it["n"])}</h4>'
                f'<p>{e(it["d"])}</p></div>'
                f'<div class="serv-meta"><span class="tiempo">{e(it["t"])}</span>{precio_html}'
                f'<a class="mini" href="https://wa.me/{e(n["whatsapp"])}?text={e("Hola Moni, quiero agendar: " + it["n"])}" '
                f'target="_blank" rel="noopener">Agendar</a></div></li>')
        bloques.append(f'<section class="grupo"><h3>{e(g["grupo"])}</h3><ul>{"".join(items)}</ul></section>')

    promos = "".join(
        f'<div class="promo"><strong>{e(x["titulo"])}</strong><p>{e(x["texto"])}</p>'
        f'<span class="nota">{e(x["nota"])}</span></div>' for x in n.get('promos', []))

    galeria = "".join(
        f'<figure><img src="{e(g["img"])}" alt="{e(g["alt"])}" loading="lazy" decoding="async"></figure>'
        for g in n.get('galeria', []))

    redes = "".join(
        f'<a class="chip" href="{e(r["url"])}" target="_blank" rel="noopener">{e(r["tipo"])} · {e(r["handle"])}</a>'
        for r in n.get('redes', []))

    wa = (f'https://wa.me/{e(n["whatsapp"])}?text='
          + e(n['whatsapp_msg']).replace('+', '%2B').replace(' ', '%20'))

    jsonld = {
        "@context": "https://schema.org", "@type": "BeautySalon",
        "name": n['marca'], "description": n['descripcion'],
        "telephone": n['telefono'], "url": n.get('url', ''),
        "address": {"@type": "PostalAddress", "streetAddress": n['direccion'],
                    "addressLocality": n['alcaldia'], "addressRegion": "CDMX",
                    "postalCode": n['cp'], "addressCountry": "MX"},
        "openingHoursSpecification": [
            {"@type": "OpeningHoursSpecification", "dayOfWeek": d, "opens": h.split('–')[0].strip(),
             "closes": h.split('–')[1].strip()} for d, h in n['horario']],
        "makesOffer": [{"@type": "Offer", "itemOffered": {"@type": "Service", "name": it['n']},
                        **({"price": it['p'], "priceCurrency": "MXN"} if it['p'] else {})}
                       for g in n['servicios'] for it in g['items']],
    }

    html_doc = f"""<!DOCTYPE html>
<html lang="es-MX">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(n['marca'])} — {e(n['tagline'])}</title>
<meta name="description" content="{e(n['descripcion'])}">
<meta property="og:title" content="{e(n['marca'])} — {e(n['tagline'])}">
<meta property="og:description" content="{e(n['descripcion'])}">
<meta property="og:image" content="img/hero.jpg">
<meta property="og:type" content="business.business">
<meta name="theme-color" content="{p['verde_900']}">
<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><rect width='100' height='100' rx='22' fill='%231b4332'/><text x='50' y='68' font-size='52' text-anchor='middle' fill='%23fdfaf4' font-family='Georgia'>V</text></svg>">
<script type="application/ld+json">{json.dumps(jsonld, ensure_ascii=False)}</script>
<style>
:root {{
  --verde-900: {p['verde_900']}; --verde-700: {p['verde_700']}; --verde-500: {p['verde_500']};
  --verde-100: {p['verde_100']}; --crema: {p['crema']}; --dorado: {p['dorado']}; --tinta: {p['tinta']};
}}
* {{ box-sizing: border-box; }}
html {{ -webkit-text-size-adjust: 100%; }}
body {{
  margin: 0; background: var(--crema); color: var(--tinta);
  font-family: "Poppins", -apple-system, "Segoe UI", Roboto, sans-serif;
  font-size: 17px; line-height: 1.6;
}}
h1, h2, h3, h4 {{ font-family: "Bodoni Moda", Georgia, serif; margin: 0 0 .4em; line-height: 1.15; }}
a {{ color: var(--verde-700); }}
.wrap {{ max-width: 620px; margin: 0 auto; padding: 0 20px 64px; }}

/* Portada */
.hero {{ position: relative; background: linear-gradient(160deg, var(--verde-900), var(--verde-700)); color: #fff; padding: 44px 20px 34px; text-align: center; }}
.hero .avatar {{ width: 118px; height: 118px; border-radius: 50%; margin: 0 auto 18px; display: grid; place-items: center;
  background: var(--crema); color: var(--verde-900); font-family: "Bodoni Moda", Georgia, serif; font-size: 52px;
  box-shadow: 0 8px 26px rgba(0,0,0,.28); overflow: hidden; }}
.hero .avatar img {{ width: 100%; height: 100%; object-fit: cover; }}
.hero h1 {{ font-size: 2.55rem; letter-spacing: .01em; color: #fff; }}
.hero .tag {{ font-size: .82rem; letter-spacing: .22em; text-transform: uppercase; color: var(--verde-100); margin-bottom: 6px; }}
.hero .estado {{ display: inline-flex; align-items: center; gap: 8px; margin-top: 12px; padding: 7px 16px; border-radius: 999px;
  background: rgba(255,255,255,.14); font-size: .92rem; }}
.hero .estado .dot {{ width: 9px; height: 9px; border-radius: 50%; background: #7cf0a4; }}
.hero .estado.cerrado .dot {{ background: #f0b37c; }}

/* Botones */
.acciones {{ display: grid; gap: 12px; margin: 26px 0 8px; }}
.btn {{ display: flex; align-items: center; justify-content: center; gap: 10px; min-height: 56px; padding: 14px 22px;
  border-radius: 14px; text-decoration: none; font-weight: 600; font-size: 1.02rem; border: 2px solid transparent; }}
.btn-primario {{ background: var(--verde-700); color: #fff; box-shadow: 0 6px 18px rgba(27,67,50,.25); }}
.btn-secundario {{ background: #fff; color: var(--verde-900); border-color: var(--verde-500); }}
.btn-wa {{ background: #25D366; color: #08321a; }}

/* Secciones */
section.bloque {{ background: #fff; border-radius: 18px; padding: 26px 22px; margin: 22px 0;
  box-shadow: 0 2px 14px rgba(20,38,28,.07); }}
.bloque > h2 {{ font-size: 1.6rem; color: var(--verde-900); }}
.bloque > h2 .filete {{ display: block; width: 52px; height: 3px; background: var(--dorado); margin-top: 10px; border-radius: 2px; }}

/* Servicios */
.grupo {{ margin-top: 26px; }}
.grupo:first-of-type {{ margin-top: 12px; }}
.grupo h3 {{ font-size: .84rem; letter-spacing: .18em; text-transform: uppercase; color: var(--verde-700);
  border-bottom: 1px solid var(--verde-100); padding-bottom: 8px; }}
.grupo ul {{ list-style: none; margin: 0; padding: 0; }}
.serv {{ display: flex; gap: 16px; justify-content: space-between; align-items: flex-start; padding: 16px 0;
  border-bottom: 1px solid #f0ece2; }}
.serv:last-child {{ border-bottom: 0; }}
.serv-txt h4 {{ font-family: "Poppins", sans-serif; font-size: 1.02rem; font-weight: 600; margin: 0 0 3px; color: var(--tinta); }}
.serv-txt p {{ margin: 0; font-size: .92rem; color: #4a5a50; }}
.serv-meta {{ display: flex; flex-direction: column; align-items: flex-end; gap: 4px; flex: 0 0 auto; }}
.tiempo {{ font-size: .78rem; color: #6b7a71; white-space: nowrap; }}
.precio {{ font-weight: 700; font-size: 1.1rem; color: var(--verde-900); white-space: nowrap; }}
.precio.cotiza {{ font-size: .92rem; color: var(--verde-700); font-weight: 600; }}
.mini {{ font-size: .8rem; padding: 6px 12px; border-radius: 8px; background: var(--verde-100);
  color: var(--verde-900); text-decoration: none; font-weight: 600; }}

/* Promos */
.promo {{ border-left: 4px solid var(--dorado); padding: 4px 0 4px 16px; margin-bottom: 18px; }}
.promo strong {{ display: block; font-size: 1.08rem; }}
.promo p {{ margin: 4px 0; font-size: .95rem; }}
.promo .nota {{ font-size: .8rem; text-transform: uppercase; letter-spacing: .1em; color: var(--verde-700); }}

/* Horario */
table.horario {{ width: 100%; border-collapse: collapse; font-size: .95rem; }}
table.horario td {{ padding: 9px 0; border-bottom: 1px solid #f2eee4; }}
table.horario td:last-child {{ text-align: right; white-space: nowrap; }}
table.horario tr.hoy td {{ font-weight: 700; color: var(--verde-700); }}
table.horario tr.hoy td:first-child::after {{ content: " · hoy"; font-size: .78rem; }}

/* Galería */
.galeria {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }}
.galeria figure {{ margin: 0; aspect-ratio: 3/4; overflow: hidden; border-radius: 12px; background: var(--verde-100); }}
.galeria img {{ width: 100%; height: 100%; object-fit: cover; display: block; }}
.galeria figure:first-child {{ grid-column: span 3; aspect-ratio: 16/10; }}

.chips {{ display: flex; flex-wrap: wrap; gap: 8px; margin-top: 14px; }}
.chip {{ font-size: .88rem; padding: 9px 14px; border-radius: 999px; background: var(--verde-100);
  color: var(--verde-900); text-decoration: none; font-weight: 500; }}
.dato {{ display: flex; gap: 12px; padding: 12px 0; border-bottom: 1px solid #f2eee4; font-size: .96rem; }}
.dato:last-child {{ border-bottom: 0; }}
.dato .ico {{ flex: 0 0 26px; font-size: 1.15rem; }}
.footer {{ text-align: center; font-size: .8rem; color: #7b8a81; margin-top: 34px; }}
.footer a {{ color: #7b8a81; }}
@media (max-width: 420px) {{
  body {{ font-size: 16px; }}
  .hero h1 {{ font-size: 2.1rem; }}
  .serv {{ flex-direction: column; gap: 8px; }}
  .serv-meta {{ flex-direction: row; align-items: center; width: 100%; justify-content: flex-start; }}
}}
</style>
</head>
<body>
<header class="hero">
  <div class="avatar" aria-hidden="true">V</div>
  <div class="tag">{e(n['tagline'])}</div>
  <h1>{e(n['marca'])}</h1>
  <p style="margin:6px auto 0;max-width:400px;color:#e7f6ec">{e(n['descripcion'])}</p>
  <div class="estado" id="estado"><span class="dot"></span><span id="estado-txt">Cargando horario…</span></div>
</header>

<div class="wrap">
  <div class="acciones">
    <a class="btn btn-primario" href="{wa}" target="_blank" rel="noopener">Agendar por WhatsApp</a>
    <a class="btn btn-secundario" href="contacto.vcf" download="Visage-Naturel.vcf">Guardar contacto</a>
    <a class="btn btn-wa" href="{e(n['maps'])}" target="_blank" rel="noopener">Cómo llegar</a>
  </div>

  <section class="bloque">
    <h2>Servicios y precios<span class="filete"></span></h2>
    <p style="margin:0;color:#4a5a50;font-size:.95rem">Toca <strong>Agendar</strong> en el servicio que te interesa y te llegamos con todo listo.</p>
    {''.join(bloques)}
  </section>

  <section class="bloque">
    <h2>Promociones<span class="filete"></span></h2>
    {promos}
  </section>

  <section class="bloque">
    <h2>Horario<span class="filete"></span></h2>
    <table class="horario">{''.join(filas_horario)}</table>
    <p style="margin:14px 0 0;font-size:.88rem;color:#6b7a71">Sábados y domingos abrimos — cuando casi todo está cerrado.</p>
  </section>

  <section class="bloque">
    <h2>El espacio<span class="filete"></span></h2>
    <div class="galeria">{galeria}</div>
  </section>

  <section class="bloque">
    <h2>Dónde y cómo contactarme<span class="filete"></span></h2>
    <div class="dato"><span class="ico">📍</span><span>{e(n['direccion'])}<br>{e(n['colonia'])}, {e(n['alcaldia'])}, CP {e(n['cp'])}<br><small style="color:#6b7a71">{e(n['referencia'])}</small></span></div>
    <div class="dato"><span class="ico">📱</span><span><a href="tel:{e(n['telefono']).replace(' ','')}">{e(n['telefono'])}</a></span></div>
    <div class="dato"><span class="ico">🌿</span><span>{e(n['principal'])}</span></div>
    <div class="chips">{redes}</div>
  </section>

  <p class="footer">{e(n['marca'])} · {e(n['tagline'])}<br>
  <a href="https://wa.me/{e(n['whatsapp'])}">WhatsApp {e(n['telefono'])}</a></p>
</div>

<script>
// Estado abierto/cerrado calculado en el navegador con el horario del negocio.
(function(){{
  var horario = {json.dumps([[d, h] for d, h in n['horario']], ensure_ascii=False)};
  var a = horario[new Date().getDay() === 0 ? 6 : new Date().getDay() - 1];
  var m = a[1].match(/(\\d+):(\\d+)\\s*(am|pm).*?(\\d+):(\\d+)\\s*(am|pm)/i);
  function min(h, mm, ap) {{ h = +h % 12; if (ap.toLowerCase() === 'pm') h += 12; return h * 60 + +mm; }}
  var ahora = new Date(), hoy = ahora.getHours() * 60 + ahora.getMinutes();
  var abre = m ? min(m[1], m[2], m[3]) : 0, cierra = m ? min(m[4], m[5], m[6]) : 0;
  var txt = document.getElementById('estado-txt'), box = document.getElementById('estado');
  if (hoy >= abre && hoy < cierra) {{ txt.textContent = 'Abierto ahora · cierra ' + m[4] + ':' + m[5] + ' ' + m[6]; }}
  else {{ box.classList.add('cerrado'); txt.textContent = 'Cerrado ahora · abre ' + a[1].split('–')[0].trim(); }}
}})();
</script>
</body>
</html>"""
    open(os.path.join(carpeta, 'index.html'), 'w', encoding='utf-8').write(html_doc)
    open(os.path.join(carpeta, 'contacto.vcf'), 'w', encoding='utf-8').write(vcf(n))
    print(f"OK  {carpeta}/index.html  {len(html_doc):,} bytes")
    print(f"OK  {carpeta}/contacto.vcf")


if __name__ == '__main__':
    construir(sys.argv[1] if len(sys.argv) > 1 else '.')
