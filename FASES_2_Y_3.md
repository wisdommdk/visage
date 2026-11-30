# Fases 2 y 3 — agenda en línea y paquete imprimible

Estado: **código completo y probado en local**. La agenda automática queda en pausa en
producción hasta que exista un backend con URL pública (ver «Pendiente»).

## Arquitectura

```
negocio.json ──► construir.py ─────────► index.html   (tarjeta)
             └─► construir_agenda.py ──► citas.html   (agenda, 4 pasos)
             └─► generar_qr.py ────────► qr.png / qr.svg / tarjeta.pdf (A6)

reservas_api.py   (SQLite + correo)  ◄── citas.html por fetch
nube.py           publica agenda_estado.json con la URL del backend
```

Firma de la API, idéntica a mitarjeta.mx para que el reemplazo sea trivial:

- `GET  /api/agenda/<slug>/slots?sv=&dur=&desde=&hasta=` → `{dias:[{fecha, slots:[...]}]}`
- `POST /api/agenda/<slug>/reservar` → `{ok, folio, aviso_enviado}`
- `GET  /admin?clave=...` → tabla de próximas reservas

## Reglas de negocio ya implementadas

- Bloques de 30 min entre apertura y cierre del **horario real del negocio** (lun-vie 8-17, sáb-dom 10-20).
- Un servicio **solo se ofrece si cabe completo** antes del cierre (90 min, 150 min, 180 min…).
- **Anticipo mínimo de 2 h**; no se muestran horas pasadas del día en curso.
- **Sin empalmes**: se consultan los intervalos ocupados, no solo la hora de inicio
  (una cita de 90 min bloquea las 3 medias horas que ocupa).
- Doble reserva del mismo bloque → `409` con «Ese horario ya no está disponible».
- El correo es **aviso**, no fuente de verdad: si SMTP falla, la reserva igual queda.
- Sin backend disponible → `citas.html` cae a **modo WhatsApp** con mensaje prellenado.

## Pitfalls encontrados (no repetir)

- `fecha.strftime('%B')` devuelve el mes **en inglés** («December»). Usar lista propia de meses.
- Emoji 💬 en un `<div>` sale como caja vacía en Chromium sin fuentes emoji → **SVG inline**.
- Cadena gigante con `'''` y llaves CSS: cada `{{` y cada `'''` dentro del JS rompe el
  generador. Escribir `construir_agenda.py` con `write_file` y `{{` solo en CSS, nunca en JS.
- `segno` con `border=2` deja zona de silencio insuficiente para impresión → `border=4`,
  y verificar decodificando con `cv2.QRCodeDetector`.
- El HTML dice «no hay framework»; la red dice la verdad. Copiar la **firma del endpoint**
  del competidor, no solo su diseño.
- `opencv-python-headless` puede arrastrar extras pesados en este venv; sirve solo para
  verificar el QR una vez.

## Pendiente para activar la agenda en producción

El backend necesita un proceso vivo con SQLite y una URL https pública. Este VPS no puede
abrir puertos (todo el tráfico entra por Dokploy), y abrir un puerto ahí significaría
exponer el contenedor de Hermes. Camino previsto:

1. En la PC Ryzen: `python reservas_api.py 8790` + `cloudflared tunnel --url http://localhost:8790`.
2. `python nube.py` en el VPS (o cron) → escribe `agenda_estado.json` con la URL y la publica.
3. `citas.html` la lee en cada visita; si responde, muestra la agenda real.

Dokploy con volumen persistente para `reservas.db` es la alternativa estable (sin túnel efímero).
