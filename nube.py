#!/usr/bin/env python3
"""nube.py — agenda hospedada con túnel Cloudflare y estado publicado en GitHub.

Motivo: la agenda necesita un proceso con SQLite corriendo. Este VPS no puede abrir
puertos (todo el tráfico entra por Dokploy), así que el alta de la app + túnel se hace
en la PC Ryzen y este script mantiene el archivo que la tarjeta pública lee:

    agenda_estado.json   { "api": "<url pública o null>", "actualizado": "ISO", "nota": "..." }

Uso:  python nube.py                 # lee la URL del túnel y publica el estado
      python nube.py <url>           # fija la URL a mano (p. ej. la de Dokploy)
      python nube.py --off           # marca la agenda como no disponible (fallback WhatsApp)
"""
import json, os, re, sys, subprocess, base64
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
REPO = 'wisdommdk/visage'
ESTADO = os.path.join(BASE, 'agenda_estado.json')
CRED = '/opt/data/home/.git-credentials'
RYZEN = os.environ.get('RYZEN_SSH', '')   # usuario@host de la PC Ryzen si se quiere sondear


def token():
    s = open(CRED).read()
    m = re.search(r'https://[^:]+:([^@]+)@github\.com', s)
    if not m:
        raise SystemExit('no encontré el token de GitHub en ' + CRED)
    return m.group(1)


def leer_url_tunel():
    """Busca la URL del quick tunnel en el log del servicio de la Ryzen."""
    if not RYZEN:
        return None
    try:
        r = subprocess.run(['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=8', RYZEN,
                            'journalctl -u visage-agenda --no-pager -n 200 2>/dev/null '
                            '|| tail -n 200 ~/visage_agenda.log 2>/dev/null'],
                           capture_output=True, text=True, timeout=30)
        m = re.findall(r'https://[a-z0-9-]+\.trycloudflare\.com', r.stdout)
        return m[-1] if m else None
    except Exception:
        return None


def vivo(url, timeout=8):
    import urllib.request
    try:
        with urllib.request.urlopen(url.rstrip('/') + '/api/agenda/visagenaturel/ocupados',
                                    timeout=timeout) as r:
            return r.status == 200
    except Exception:
        return False


def publicar(url, nota):
    import urllib.request
    estado = {'api': url, 'actualizado': datetime.now(timezone.utc).isoformat(timespec='seconds'),
              'nota': nota}
    json.dump(estado, open(ESTADO, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    h = {'Authorization': 'token ' + token(), 'Accept': 'application/vnd.github+json',
         'User-Agent': 'hermes'}
    cuerpo = base64.b64encode(open(ESTADO, 'rb').read()).decode()
    for br in ('gh-pages', 'main'):
        req = urllib.request.Request(
            f'https://api.github.com/repos/{REPO}/contents/agenda_estado.json?ref={br}', headers=h)
        sha = None
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                sha = json.load(r)['sha']
        except Exception:
            pass
        body = {'message': 'Estado de la agenda: ' + ('en línea' if url else 'sin conexión'),
                'content': cuerpo, 'branch': br}
        if sha:
            body['sha'] = sha
        req = urllib.request.Request(f'https://api.github.com/repos/{REPO}/contents/agenda_estado.json',
                                     data=json.dumps(body).encode(), headers=h, method='PUT')
        try:
            urllib.request.urlopen(req, timeout=60)
            print(f'  publicado en {br}')
        except Exception as ex:
            print(f'  fallo en {br}: {ex}')
    print('estado ->', json.dumps(estado, ensure_ascii=False))


def main():
    args = sys.argv[1:]
    if '--off' in args:
        return publicar(None, 'Agenda sin conexión: reservas por WhatsApp')
    url = args[0] if args else leer_url_tunel()
    if url and not vivo(url):
        print('la URL no responde, se marca sin conexión:', url)
        return publicar(None, 'Agenda sin conexión: reservas por WhatsApp')
    publicar(url, 'Agenda en línea' if url else 'Agenda sin conexión: reservas por WhatsApp')


if __name__ == '__main__':
    main()
