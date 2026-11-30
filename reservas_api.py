"""reservas_api.py — backend de agenda propio (firma compatible con mitarjeta.mx).

GET  /api/agenda/<slug>/slots?sv=<servicio>&dur=<min>&desde=YYYY-MM-DD&hasta=YYYY-MM-DD
POST /api/agenda/<slug>/reservar   {nombre, telefono, servicio, dur, fecha, hora, nota}
GET  /api/agenda/<slug>/ocupados   (debug: bloqueos activos)
GET  /admin?clave=...              (lista de reservas)

Diseño: los bloqueos viven en SQLite (fuente de verdad) y el correo es solo aviso.
"""
import json, os, re, sqlite3, smtplib, ssl, sys, time, uuid, html
from datetime import date, datetime, timedelta
from email.message import EmailMessage
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, unquote

BASE = os.path.dirname(os.path.abspath(__file__))
BD = os.environ.get('RESERVAS_BD', os.path.join(BASE, 'reservas.db'))
CONF = os.path.join(BASE, 'negocio.json')
DUR_DEFECTO = 60
ANTICIPO_HORAS = 2          # no aceptar citas con menos de 2 h de anticipación
DIAS_VISTA = 45
CLAVE_ADMIN = os.environ.get('RESERVAS_CLAVE', 'moni2026')


def conf():
    return json.load(open(CONF, encoding='utf-8'))


def correo_conf():
    """Credenciales SMTP desde config_correo.txt del usuario."""
    u = p = None
    try:
        for l in open('/opt/data/config_correo.txt', encoding='utf-8'):
            if l.startswith('GMAIL_USER='): u = l.split('=', 1)[1].strip().strip('"')
            if l.startswith('GMAIL_APP_PASSWORD='): p = l.split('=', 1)[1].strip().strip('"')
    except FileNotFoundError:
        pass
    return u, (p or '').replace(' ', '')


def bd():
    c = sqlite3.connect(BD, timeout=10)
    c.execute('''CREATE TABLE IF NOT EXISTS reservas(
        id TEXT PRIMARY KEY, fecha TEXT NOT NULL, hora TEXT NOT NULL, minutos INTEGER NOT NULL,
        servicio TEXT NOT NULL, nombre TEXT NOT NULL, telefono TEXT, nota TEXT,
        estado TEXT NOT NULL DEFAULT 'confirmada', creada TEXT NOT NULL)''')
    c.execute('CREATE INDEX IF NOT EXISTS i_fh ON reservas(fecha, hora)')
    c.commit()
    return c


def minu(hhmm):
    h, m = hhmm.split(':'); return int(h) * 60 + int(m)


def hhmm(m):
    return '%02d:%02d' % (m // 60, m % 60)


def bloques(fecha_iso):
    """Franjas de 30 min del día según el horario del negocio (0=lunes)."""
    n = conf()
    d = date.fromisoformat(fecha_iso).weekday()
    txt = n['horario'][d][1]
    m = re.search(r'(\d+):(\d+)\s*(am|pm).*?(\d+):(\d+)\s*(am|pm)', txt, re.I)
    if not m: return []
    def a24(h, mm, ap):
        h = int(h) % 12
        if ap.lower() == 'pm': h += 12
        return h * 60 + int(mm)
    abre, cierra = a24(*m.groups()[:3]), a24(*m.groups()[3:])
    return list(range(abre, cierra - 29, 30))


def ocupados(fecha_iso):
    c = bd()
    filas = c.execute("SELECT hora, minutos FROM reservas WHERE fecha=? AND estado='confirmada'", (fecha_iso,)).fetchall()
    c.close()
    return [(minu(h), minu(h) + int(mm)) for h, mm in filas]


def slots(fecha_iso, dur):
    """Slots donde el servicio cabe completo sin encimarse."""
    hoy = datetime.now()
    lim = hoy + timedelta(hours=ANTICIPO_HORAS)
    occ = ocupados(fecha_iso)
    out = []
    for ini in bloques(fecha_iso):
        fin = ini + dur
        if fin > bloques(fecha_iso)[-1] + 30:      # no terminar después del cierre
            continue
        if date.fromisoformat(fecha_iso) == hoy.date():
            ahora = hoy.hour * 60 + hoy.minute
            if ini < ahora + ANTICIPO_HORAS * 60:
                continue
        if any(ini < f and fin > i for i, f in occ):
            continue
        out.append(hhmm(ini))
    return out


def guardar(datos):
    campos = ['nombre', 'telefono', 'servicio', 'fecha', 'hora']
    faltan = [c for c in campos if not str(datos.get(c, '')).strip()]
    if faltan:
        return None, 'Faltan datos: ' + ', '.join(faltan)
    try:
        date.fromisoformat(datos['fecha']);
    except Exception:
        return None, 'Fecha inválida'
    dur = int(datos.get('dur') or DUR_DEFECTO)
    if datos['hora'] not in slots(datos['fecha'], dur):
        return None, 'Ese horario ya no está disponible'
    rid = uuid.uuid4().hex[:12]
    c = bd()
    c.execute('INSERT INTO reservas (id,fecha,hora,minutos,servicio,nombre,telefono,nota,estado,creada)'
              ' VALUES (?,?,?,?,?,?,?,?,?,?)',
              (rid, datos['fecha'], datos['hora'], dur, datos['servicio'], datos['nombre'],
               datos.get('telefono', ''), datos.get('nota', ''), 'confirmada', datetime.now().isoformat(timespec='seconds')))
    c.commit(); c.close()
    return rid, None


def avisar(datos, rid):
    u, p = correo_conf()
    if not u or not p:
        return False
    n = conf()
    msg = EmailMessage()
    msg['Subject'] = 'Nueva reserva: %s · %s %s' % (datos['servicio'], datos['fecha'], datos['hora'])
    msg['From'] = u
    msg['To'] = n.get('correo', u)
    d = date.fromisoformat(datos['fecha'])
    dias = ['lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo']
    MESES = ['enero','febrero','marzo','abril','mayo','junio','julio','agosto','septiembre',
             'octubre','noviembre','diciembre']
    msg.set_content(f"""Nueva reserva en {n['marca']}

        Servicio: {datos['servicio']}
        Duración: {datos.get('dur', DUR_DEFECTO)} min
        Fecha:    {dias[d.weekday()]} {d.day} de {MESES[d.month - 1]} de {d.year}
        Hora:     {datos['hora']}
        Cliente:  {datos['nombre']}
        Teléfono: {datos.get('telefono', '')}
        Nota:     {datos.get('nota', '—')}

        Folio: {rid}
        Debes confirmar por WhatsApp al {n['telefono']}.
        """)
    try:
        ctx = ssl.create_default_context()
        with smtplib.SMTP('smtp.gmail.com', 587, timeout=25) as s:
            s.starttls(context=ctx); s.login(u, p); s.send_message(msg)
        return True
    except Exception as ex:
        print('correo falló:', ex, flush=True); return False


class Handler(BaseHTTPRequestHandler):
    server_version = 'VisageAgenda/1.0'

    def _cors(self):
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')

    def _json(self, obj, code=200):
        cuerpo = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(cuerpo)))
        self._cors()
        self.end_headers()
        self.wfile.write(cuerpo)

    def _html(self, txt, code=200):
        b = txt.encode()
        self.send_response(code)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_OPTIONS(self):
        self.send_response(204); self._cors(); self.end_headers()

    def log_message(self, fmt, *a):
        sys.stderr.write('%s - %s\n' % (self.address_string(), fmt % a))

    def do_GET(self):
        u = urlparse(self.path); q = parse_qs(u.query)
        m = re.match(r'^/api/agenda/([\w-]+)/slots$', u.path)
        if m:
            dur = int(q.get('dur', [DUR_DEFECTO])[0])
            desde = q.get('desde', [date.today().isoformat()])[0]
            hasta = q.get('hasta', [(date.today() + timedelta(days=DIAS_VISTA)).isoformat()])[0]
            try:
                d0, d1 = date.fromisoformat(desde), date.fromisoformat(hasta)
            except Exception:
                return self._json({'error': 'fechas inválidas'}, 400)
            dias = []
            d = d0
            while d <= d1 and len(dias) < DIAS_VISTA:
                libres = slots(d.isoformat(), dur)
                if libres:
                    dias.append({'fecha': d.isoformat(), 'slots': libres})
                d += timedelta(days=1)
            return self._json({'slug': m.group(1), 'dur': dur, 'dias': dias})
        m = re.match(r'^/api/agenda/([\w-]+)/ocupados$', u.path)
        if m:
            c = bd()
            filas = c.execute("SELECT fecha,hora,minutos,servicio FROM reservas WHERE estado='confirmada' AND fecha>=? ORDER BY fecha,hora", (date.today().isoformat(),)).fetchall()
            c.close()
            return self._json([{'fecha': f, 'hora': h, 'minutos': mm, 'servicio': s} for f, h, mm, s in filas])
        if u.path.startswith('/admin'):
            if q.get('clave', [''])[0] != CLAVE_ADMIN:
                return self._html('<h1>No autorizado</h1>', 401)
            c = bd()
            filas = c.execute("SELECT fecha,hora,minutos,servicio,nombre,telefono,nota,id FROM reservas WHERE estado='confirmada' AND fecha>=? ORDER BY fecha,hora", (date.today().isoformat(),)).fetchall()
            c.close()
            n = conf()
            rows = ''.join('<tr><td>%s</td><td>%s</td><td>%s min</td><td>%s</td><td>%s</td><td><a href="https://wa.me/52%s">%s</a></td><td>%s</td></tr>' %
                           (f, h, mm, html.escape(s), html.escape(nm), re.sub(r'\D', '', tel or ''), html.escape(tel or ''), html.escape(nt or ''))
                           for f, h, mm, s, nm, tel, nt, _ in filas)
            return self._html('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
                              '<title>Reservas '+html.escape(n['marca'])+'</title>'
                              '<style>body{font:16px system-ui;margin:0;padding:16px;background:#fdf9f3;color:#1c1c18}'
                              'h1{font-size:22px}table{width:100%;border-collapse:collapse;background:#fff;border-radius:12px;overflow:hidden}'
                              'th,td{padding:10px;border-bottom:1px solid #eee;text-align:left;font-size:14px}'
                              'th{background:#47654e;color:#fff}a{color:#47654e}</style>'
                              '<h1>Reservas · '+html.escape(n['marca'])+'</h1>'
                              '<p>'+str(len(filas))+' próximas · hoy '+date.today().strftime('%d/%m/%Y')+'</p>'
                              '<table><tr><th>Fecha</th><th>Hora</th><th>Dur.</th><th>Servicio</th><th>Cliente</th><th>Teléfono</th><th>Nota</th></tr>'
                              +(rows or '<tr><td colspan="7">Sin reservas todavía</td></tr>')+'</table>')
        return self._json({'error': 'ruta no encontrada'}, 404)

    def do_POST(self):
        u = urlparse(self.path)
        if not re.match(r'^/api/agenda/[\w-]+/reservar$', u.path):
            return self._json({'error': 'ruta no encontrada'}, 404)
        largo = int(self.headers.get('Content-Length') or 0)
        if largo > 20000:
            return self._json({'error': 'cuerpo demasiado grande'}, 413)
        try:
            datos = json.loads(self.rfile.read(largo) or b'{}')
        except Exception:
            return self._json({'error': 'JSON inválido'}, 400)
        rid, err = guardar(datos)
        if err:
            return self._json({'ok': False, 'error': err}, 409)
        ok = avisar(datos, rid)
        return self._json({'ok': True, 'folio': rid, 'aviso_enviado': ok})


if __name__ == '__main__':
    puerto = int(os.environ.get('PUERTO', sys.argv[1] if len(sys.argv) > 1 else 8790))
    bd().close()
    print('Agenda escuchando en :%d  (BD %s)' % (puerto, BD), flush=True)
    ThreadingHTTPServer(('0.0.0.0', puerto), Handler).serve_forever()
