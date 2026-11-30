#!/usr/bin/env python3
"""calendario_google.py — agenda de Visage Naturel respaldada por Google Calendar.

Dos modos:
  * Sin credenciales  → calendario local (SQLite). Sirve para probar y como respaldo.
  * Con credenciales  → lee free/busy y crea eventos en el calendario de Moni.
    Archivo esperado: /opt/data/visage/gcal_credenciales.json
      {"client_id": "...", "client_secret": "...", "refresh_token": "...",
       "calendar_id": "primary"}

API que expone (misma firma que reservas_api.py, para no tocar citas.html):
  GET  /api/agenda/<slug>/slots?sv=&dur=&desde=&hasta=
  POST /api/agenda/<slug>/reservar
  GET  /api/agenda/<slug>/ocupados
  GET  /admin?clave=...

Regla clave: Google es la fuente de verdad de los ocupados **y** el destino del evento;
la tabla local solo guarda lo que nosotros creamos (para folio y panel).
"""
import json, os, re, sqlite3, smtplib, ssl, sys, time, uuid, html, urllib.request, urllib.error, urllib.parse
from urllib.parse import urlparse, parse_qs
from datetime import date, datetime, timedelta, timezone
from email.message import EmailMessage
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE = os.path.dirname(os.path.abspath(__file__))
BD = os.environ.get('RESERVAS_BD', os.path.join(BASE, 'reservas.db'))
CONF = os.path.join(BASE, 'negocio.json')
CRED_GOOGLE = os.environ.get('GCAL_CREDENCIALES', os.path.join(BASE, 'gcal_credenciales.json'))
ZONA = 'America/Mexico_City'
BASE_OAUTH = os.environ.get('G_OAUTH', 'https://oauth2.googleapis.com')
BASE_API = os.environ.get('G_API', 'https://www.googleapis.com')
TZ = timezone(timedelta(hours=-6))
ANTICIPO_HORAS = 2
DIAS_VISTA = 45
CLAVE_ADMIN = os.environ.get('RESERVAS_CLAVE', 'moni2026')


def conf():
    return json.load(open(CONF, encoding='utf-8'))


# ---------------------------------------------------------------- Google
class Google:
    def __init__(self):
        self.cred = None
        self.token = None
        self.vence = 0
        ruta = CRED_GOOGLE
        if not os.path.exists(ruta) and os.path.exists('/datos/gcal_credenciales.json'):
            ruta = '/datos/gcal_credenciales.json'
        if os.path.exists(ruta):
            try:
                self.cred = json.load(open(ruta, encoding='utf-8'))
            except Exception as ex:
                print('credenciales de Google ilegibles:', ex, flush=True)

    @property
    def activo(self):
        return bool(self.cred and self.cred.get('refresh_token'))

    def _auth(self):
        if self.token and time.time() < self.vence - 60:
            return self.token
        cred = self.cred or {}
        datos = urllib.parse.urlencode({
            'client_id': cred.get('client_id', ''),
            'client_secret': cred.get('client_secret', ''),
            'refresh_token': cred.get('refresh_token', ''),
            'grant_type': 'refresh_token'}).encode()
        with urllib.request.urlopen(
                urllib.request.Request(BASE_OAUTH + '/token', data=datos), timeout=30) as r:
            j = json.load(r)
        self.token = j['access_token']
        self.vence = time.time() + j.get('expires_in', 3600)
        return self.token

    def _api(self, url, payload=None, metodo=None):
        cuerpo = json.dumps(payload).encode() if payload is not None else None
        cab = {'Authorization': 'Bearer ' + self._auth(), 'Content-Type': 'application/json'}
        req = urllib.request.Request(url, data=cuerpo,
                                     method=metodo or ('POST' if cuerpo else 'GET'), headers=cab)
        with urllib.request.urlopen(req, timeout=30) as r:
            txt = r.read().decode()
            return json.loads(txt) if txt else {}

    def ocupados(self, desde_iso, hasta_iso):
        """Intervalos ocupados en el rango, en minutos desde medianoche por fecha."""
        cal = (self.cred or {}).get('calendar_id', 'primary')
        cuerpo = {'timeMin': desde_iso + 'T00:00:00-06:00',
                  'timeMax': hasta_iso + 'T23:59:59-06:00',
                  'timeZone': ZONA,
                  'items': [{'id': cal}]}
        r = self._api(BASE_API + '/calendar/v3/freeBusy', cuerpo)
        salida = {}
        for b in r.get('calendars', {}).get(cal, {}).get('busy', []):
            ini = datetime.fromisoformat(b['start'].replace('Z', '+00:00')).astimezone(TZ)
            fin = datetime.fromisoformat(b['end'].replace('Z', '+00:00')).astimezone(TZ)
            d = ini.date()
            while d <= fin.date():
                a = 0 if d > ini.date() else ini.hour * 60 + ini.minute
                z = 24 * 60 if d < fin.date() else fin.hour * 60 + fin.minute
                if z > a:
                    salida.setdefault(d.isoformat(), []).append((a, z))
                d += timedelta(days=1)
        return salida

    def crear_evento(self, datos, minutos):
        cal = (self.cred or {}).get('calendar_id', 'primary')
        n = conf()
        ini = datetime.fromisoformat(datos['fecha'] + 'T' + datos['hora'] + ':00').replace(tzinfo=TZ)
        fin = ini + timedelta(minutes=minutos)
        evento = {
            'summary': 'Spa: ' + datos['servicio'] + ' — ' + datos['nombre'],
            'description': ('Reserva desde la tarjeta digital.\n'
                            'Cliente: %s\nTel: %s\nNota: %s\n'
                            % (datos['nombre'], datos.get('telefono', ''), datos.get('nota', '') or '—')),
            'start': {'dateTime': ini.isoformat(), 'timeZone': ZONA},
            'end': {'dateTime': fin.isoformat(), 'timeZone': ZONA},
            'reminders': {'useDefault': False,
                          'overrides': [{'method': 'popup', 'minutes': 60}]},
        }
        return self._api(BASE_API + '/calendar/v3/calendars/%s/events'
                         % urllib.parse.quote(cal), evento)


G = Google()


# ---------------------------------------------------------------- reglas
def bd():
    c = sqlite3.connect(BD, timeout=10)
    c.execute('''CREATE TABLE IF NOT EXISTS reservas (
        id TEXT PRIMARY KEY, fecha TEXT NOT NULL, hora TEXT NOT NULL, minutos INTEGER NOT NULL,
        servicio TEXT NOT NULL, nombre TEXT NOT NULL, telefono TEXT, nota TEXT,
        estado TEXT NOT NULL DEFAULT 'confirmada', creada TEXT NOT NULL, evento TEXT)''')
    c.commit()
    return c


def minu(hhmm):
    h, m = hhmm.split(':')
    return int(h) * 60 + int(m)


def hhmm(m):
    return '%02d:%02d' % (m // 60, m % 60)


def bloques(fecha_iso):
    n = conf()
    d = date.fromisoformat(fecha_iso).weekday()
    txt = n['horario'][d][1]
    m = re.search(r'(\d+):(\d+)\s*(am|pm).*?(\d+):(\d+)\s*(am|pm)', txt, re.I)
    if not m:
        return []
    def a24(h, mm, ap):
        h = int(h) % 12
        if ap.lower() == 'pm':
            h += 12
        return h * 60 + int(mm)
    abre, cierra = a24(*m.groups()[:3]), a24(*m.groups()[3:])
    return list(range(abre, cierra - 29, 30))


_CACHE = {'t': 0, 'v': {}}


def ocupados(fecha_iso):
    """Local + Google. Google manda para lo que no creamos nosotros."""
    if G.activo:
        if time.time() - _CACHE['t'] > 120:
            _CACHE['t'], _CACHE['v'] = time.time(), G.ocupados(
                date.today().isoformat(), (date.today() + timedelta(days=DIAS_VISTA)).isoformat())
        return _CACHE['v'].get(fecha_iso, [])
    c = bd()
    filas = c.execute("SELECT hora, minutos FROM reservas WHERE fecha=? AND estado='confirmada'",
                      (fecha_iso,)).fetchall()
    c.close()
    return [(minu(h), minu(h) + int(mm)) for h, mm in filas]


def slots(fecha_iso, dur):
    hoy = datetime.now(TZ)
    occ = ocupados(fecha_iso)
    rango = bloques(fecha_iso)
    if not rango:
        return []
    out = []
    for ini in rango:
        fin = ini + dur
        if fin > rango[-1] + 30:
            continue
        if date.fromisoformat(fecha_iso) == hoy.date() and ini < hoy.hour * 60 + hoy.minute + ANTICIPO_HORAS * 60:
            continue
        if any(ini < f and fin > i for i, f in occ):
            continue
        out.append(hhmm(ini))
    return out


def guardar(datos):
    for c in ('nombre', 'telefono', 'servicio', 'fecha', 'hora'):
        if not str(datos.get(c, '')).strip():
            return None, 'Faltan datos: ' + c
    try:
        date.fromisoformat(datos['fecha'])
    except Exception:
        return None, 'Fecha inválida'
    dur = int(datos.get('dur') or 60)
    if datos['hora'] not in slots(datos['fecha'], dur):
        return None, 'Ese horario ya no está disponible'
    rid = uuid.uuid4().hex[:12]
    evento = None
    if G.activo:
        try:
            ev = G.crear_evento(datos, dur)
            evento = ev.get('id')
        except Exception as ex:
            print('no se pudo crear el evento:', ex, flush=True)
            return None, 'No pude agendar en el calendario, intenta de nuevo'
    c = bd()
    c.execute('INSERT INTO reservas (id,fecha,hora,minutos,servicio,nombre,telefono,nota,estado,creada,evento)'
              ' VALUES (?,?,?,?,?,?,?,?,?,?,?)',
              (rid, datos['fecha'], datos['hora'], dur, datos['servicio'], datos['nombre'],
               datos.get('telefono', ''), datos.get('nota', ''), 'confirmada',
               datetime.now(TZ).isoformat(timespec='seconds'), evento))
    c.commit()
    c.close()
    _CACHE['t'] = 0
    return rid, None


def avisar(datos, rid):
    # En el contenedor vienen del entorno; en la PC, del archivo de siempre.
    u = os.environ.get('GMAIL_USER')
    p = (os.environ.get('GMAIL_APP_PASSWORD') or '').replace(' ', '') or None
    if not (u and p):
        try:
            for l in open(os.environ.get('CONFIG_CORREO', '/opt/data/config_correo.txt'), encoding='utf-8'):
                if l.startswith('GMAIL_USER='):
                    u = l.split('=', 1)[1].strip().strip('"')
                if l.startswith('GMAIL_APP_PASSWORD='):
                    p = l.split('=', 1)[1].strip().strip('"').replace(' ', '')
        except FileNotFoundError:
            pass
    if not (u and p):
        return False
    n = conf()
    MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto',
             'septiembre', 'octubre', 'noviembre', 'diciembre']
    DIAS = ['lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo']
    d = date.fromisoformat(datos['fecha'])
    msg = EmailMessage()
    msg['Subject'] = 'Nueva reserva: %s · %s %s' % (datos['servicio'], datos['fecha'], datos['hora'])
    msg['From'] = u
    msg['To'] = n.get('correo', u)
    msg.set_content(
        'Nueva reserva en %s\n\nServicio: %s\nDuración: %s min\nFecha: %s %d de %s de %d\n'
        'Hora: %s\nCliente: %s\nTeléfono: %s\nNota: %s\n\nFolio: %s\nCalendario: %s\n'
        % (n['marca'], datos['servicio'], datos.get('dur', 60), DIAS[d.weekday()], d.day,
           MESES[d.month - 1], d.year, datos['hora'], datos['nombre'],
           datos.get('telefono', ''), datos.get('nota', '') or '—', rid,
           'Google Calendar' if G.activo else 'local (sin Google)'))
    try:
        with smtplib.SMTP('smtp.gmail.com', 587, timeout=25) as s:
            s.starttls(context=ssl.create_default_context())
            s.login(u, p)
            s.send_message(msg)
        return True
    except Exception as ex:
        print('correo falló:', ex, flush=True)
        return False

# ---------------------------------------------------------------- HTTP
def _json(handler, obj, code=200):
    cuerpo = json.dumps(obj, ensure_ascii=False).encode()
    handler.send_response(code)
    handler.send_header('Content-Type', 'application/json; charset=utf-8')
    handler.send_header('Content-Length', str(len(cuerpo)))
    handler.send_header('Access-Control-Allow-Origin', '*')
    handler.end_headers()
    handler.wfile.write(cuerpo)


class Handler(BaseHTTPRequestHandler):
    server_version = 'VisageAgenda/2.0'

    def log_message(self, fmt, *a):
        sys.stderr.write('%s - %s\n' % (self.address_string(), fmt % a))

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        m = re.match(r'^/api/agenda/([\w-]+)/slots$', u.path)
        if m:
            dur = int(q.get('dur', [60])[0])
            desde = q.get('desde', [date.today().isoformat()])[0]
            hasta = q.get('hasta', [(date.today() + timedelta(days=DIAS_VISTA)).isoformat()])[0]
            try:
                d0, d1 = date.fromisoformat(desde), date.fromisoformat(hasta)
            except Exception:
                return _json(self, {'error': 'fechas inválidas'}, 400)
            dias, d = [], d0
            while d <= d1 and len(dias) < DIAS_VISTA:
                libres = slots(d.isoformat(), dur)
                if libres:
                    dias.append({'fecha': d.isoformat(), 'slots': libres})
                d += timedelta(days=1)
            return _json(self, {'slug': m.group(1), 'dur': dur,
                                'fuente': 'google' if G.activo else 'local', 'dias': dias})
        m = re.match(r'^/api/agenda/([\w-]+)/ocupados$', u.path)
        if m:
            salida = []
            hoy = date.today()
            for i in range(DIAS_VISTA):
                f = (hoy + timedelta(days=i)).isoformat()
                for a, z in ocupados(f):
                    salida.append({'fecha': f, 'de': hhmm(a), 'a': hhmm(z)})
            return _json(self, {'fuente': 'google' if G.activo else 'local', 'bloqueos': salida})
        if u.path.startswith('/admin'):
            if q.get('clave', [''])[0] != CLAVE_ADMIN:
                return self._html('<h1>No autorizado</h1>', 401)
            c = bd()
            filas = c.execute("SELECT fecha,hora,minutos,servicio,nombre,telefono,nota,evento FROM reservas "
                              "WHERE estado='confirmada' AND fecha>=? ORDER BY fecha,hora",
                              (date.today().isoformat(),)).fetchall()
            c.close()
            n = conf()
            filas_html = ''.join(
                '<tr><td>%s</td><td>%s</td><td>%s m</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>'
                % (f, h, mm, html.escape(sv), html.escape(nm),
                   '<a href="https://wa.me/52%s">%s</a>' % (re.sub(r'\D', '', tel or ''), html.escape(tel or '')),
                   'sí' if ev else '—')
                for f, h, mm, sv, nm, tel, nt, ev in filas)
            return self._html('<!doctype html><meta charset="utf-8">'
                              '<meta name="viewport" content="width=device-width,initial-scale=1">'
                              '<title>Reservas ' + html.escape(n['marca']) + '</title>'
                              '<style>body{font:16px system-ui;margin:0;padding:16px;background:#fdf9f3}'
                              'table{width:100%;border-collapse:collapse;background:#fff;border-radius:12px}'
                              'th,td{padding:10px;border-bottom:1px solid #eee;font-size:14px;text-align:left}'
                              'th{background:#47654e;color:#fff}a{color:#47654e}</style>'
                              '<h1>Reservas · ' + html.escape(n['marca']) + '</h1>'
                              '<p>' + str(len(filas)) + ' próximas · calendario: '
                              + ('Google Calendar' if G.activo else 'local, sin Google') + '</p>'
                              '<table><tr><th>Fecha</th><th>Hora</th><th>Dur.</th><th>Servicio</th>'
                              '<th>Cliente</th><th>Tel</th><th>En Calendar</th></tr>'
                              + (filas_html or '<tr><td colspan="7">Sin reservas</td></tr>') + '</table>')
        return _json(self, {'error': 'ruta no encontrada'}, 404)

    def _html(self, txt, code=200):
        b = txt.encode()
        self.send_response(code)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_POST(self):
        u = urlparse(self.path)
        if not re.match(r'^/api/agenda/[\w-]+/reservar$', u.path):
            return _json(self, {'error': 'ruta no encontrada'}, 404)
        largo = int(self.headers.get('Content-Length') or 0)
        if largo > 20000:
            return _json(self, {'error': 'cuerpo demasiado grande'}, 413)
        try:
            datos = json.loads(self.rfile.read(largo) or b'{}')
        except Exception:
            return _json(self, {'error': 'JSON inválido'}, 400)
        rid, err = guardar(datos)
        if err:
            return _json(self, {'ok': False, 'error': err}, 409)
        ok = avisar(datos, rid)
        return _json(self, {'ok': True, 'folio': rid, 'aviso_enviado': ok,
                            'calendario': 'google' if G.activo else 'local'})


if __name__ == '__main__':
    puerto = int(os.environ.get('PUERTO', sys.argv[1] if len(sys.argv) > 1 else 8790))
    bd().close()
    print('Agenda escuchando en :%d  | calendario: %s' % (puerto, 'Google Calendar' if G.activo else 'local'),
          flush=True)
    ThreadingHTTPServer(('0.0.0.0', puerto), Handler).serve_forever()
