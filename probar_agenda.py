#!/usr/bin/env python3
"""Prueba la lógica de slots con un Google simulado (sin red, sin credenciales).

Verifica que los bloqueos que vienen de Google Calendar recortan la oferta igual que
las reservas locales: un evento de 10:00-12:00 debe quitar los slots que se encimen.
"""
import os, sys, json
os.environ['RESERVAS_BD'] = '/opt/data/cache/scratch/test_logica.db'
sys.path.insert(0, '/opt/data/visage')
import calendario_google as cg

ok = fallos = 0
def check(nombre, cond):
    global ok, fallos
    if cond:
        ok += 1
        print('  OK   ', nombre)
    else:
        fallos += 1
        print('  FALLA', nombre)

# --- 1. Google devuelve ocupado 10:00-12:00 el 2026-12-03
cg.G = cg.Google.__new__(cg.Google)
cg.G.cred = {'calendar_id': 'primary', 'refresh_token': 'x'}
cg.G.token, cg.G.vence = 'tok', 9e18
cg.G.ocupados = lambda desde_iso, hasta_iso: {'2026-12-03': [(600, 720)]}  # type: ignore[method-assign]

libres = cg.slots('2026-12-03', 60)
check('quita 10:00 (dentro del evento)', '10:00' not in libres)
check('quita 11:00 (dentro del evento)', '11:00' not in libres)
check('quita 11:30 (terminaría 12:30, se encima)', '11:30' not in libres)
check('quita 09:30 (60 min acabaría 10:30, se encima)', '09:30' not in libres)
check('conserva 09:00 (termina justo a las 10:00)', '09:00' in libres)
check('conserva 12:00 (empieza al terminar el evento)', '12:00' in libres)

# --- 2. Un servicio largo no puede terminar después del cierre
libres180 = cg.slots('2026-12-03', 180)   # cierre 17:00 → última entrada 14:00
check('180 min: última hora es 14:00', libres180[-1] == '14:00')
check('180 min: no ofrece 14:30', '14:30' not in libres180)

# --- 3. Domingo abre 10:00 (no 8:00)
check('domingo 2026-12-06 empieza a las 10:00', cg.slots('2026-12-06', 60)[0] == '10:00')

# --- 4. Modo local (sin Google) usa la tabla
cg.G = cg.Google.__new__(cg.Google)
cg.G.cred = None; cg.G.token = None
cg.bd().close()
rid, err = cg.guardar({'nombre': 'Ana', 'telefono': '5512345678', 'servicio': 'Masaje relajante',
                       'dur': 60, 'fecha': '2026-12-08', 'hora': '09:00'})
check('reserva local guardada', bool(rid) and err is None)
check('09:00 ya no se ofrece', '09:00' not in cg.slots('2026-12-08', 60))
check('09:30 tampoco (se encima)', '09:30' not in cg.slots('2026-12-08', 60))
check('10:00 sigue libre', '10:00' in cg.slots('2026-12-08', 60))
rid2, err2 = cg.guardar({'nombre': 'Beto', 'telefono': '5512345678', 'servicio': 'Masaje relajante',
                         'dur': 60, 'fecha': '2026-12-08', 'hora': '09:00'})
check('doble reserva rechazada', rid2 is None and 'disponible' in (err2 or ''))

print('\n%d OK, %d fallas' % (ok, fallos))
sys.exit(1 if fallos else 0)
