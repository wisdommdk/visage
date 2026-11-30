#!/usr/bin/env python3
"""Servidor único de Visage Naturel: tarjeta, agenda, panel y API en un solo contenedor.

Sirve los archivos del directorio y atiende `/api/agenda/...` y `/admin` en el mismo puerto,
reutilizando el handler de `calendario_google.py`.

    PUERTO=8790 python3 servidor.py
"""
import os
import sys
import http.server

BASE = os.path.dirname(os.path.abspath(__file__))


class Mixto(http.server.SimpleHTTPRequestHandler):
    """Archivos estáticos del sitio con los MIME que usa la tarjeta."""

    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        '.vcf': 'text/vcard',
        '.webp': 'image/webp',
        '.json': 'application/json',
        '.js': 'text/javascript',
        '.svg': 'image/svg+xml',
    }

    def __init__(self, *a, **kw):
        super().__init__(*a, directory=BASE, **kw)

    def _responder(self, txt, code=200):
        b = txt.encode()
        self.send_response(code)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def guess_type(self, path):
        tipo = super().guess_type(path)
        if tipo == 'text/html':
            return 'text/html; charset=utf-8'
        return tipo


def main():
    sys.path.insert(0, BASE)
    from calendario_google import Handler as Agenda

    class Handler(Mixto):
        """API y panel van a la agenda; todo lo demás es sitio estático."""

        def do_GET(self):
            if self.path.startswith(('/api/', '/admin')):
                self._html = lambda txt, code=200: Mixto._responder(self, txt, code)
                return Agenda.do_GET(self)
            return super().do_GET()

        def do_POST(self):
            if self.path.startswith('/api/'):
                return Agenda.do_POST(self)
            self.send_error(405)

        def do_OPTIONS(self):
            return Agenda.do_OPTIONS(self)

        def log_message(self, fmt, *a):
            sys.stderr.write('%s %s\n' % (self.address_string(), fmt % a))

    puerto = int(os.environ.get('PUERTO', sys.argv[1] if len(sys.argv) > 1 else 8790))
    print('Visage Naturel escuchando en :%d' % puerto, flush=True)
    http.server.ThreadingHTTPServer(('0.0.0.0', puerto), Handler).serve_forever()


if __name__ == '__main__':
    main()
