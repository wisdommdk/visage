# Conectar la agenda con Google Calendar

El backend (`calendario_google.py`) ya funciona: sin credenciales usa la tabla local, y en
cuanto exista `gcal_credenciales.json` pasa a leer el calendario y crear los eventos.

## Paso único que solo puede hacer Edgar

Los tokens de Google que había en el servidor están muertos (`invalid_grant`): el proyecto
OAuth `866351766755-…` y el de YouTube ya no emiten tokens. Hay que autorizar una vez.

1. **Google Cloud Console** → el proyecto sirve cualquiera, pero el más limpio es crear uno
   nuevo (no hace falta tarjeta):
   - Habilitar **Google Calendar API**.
   - *Credenciales* → *Crear credenciales* → **ID de cliente de OAuth** → tipo
     **Aplicación web**.
   - En **URI de redirección autorizados** pegar:
     `https://developers.google.com/oauthplayground`
   - Pantalla de consentimiento: tipo **Externo**, y agregar como *usuario de prueba* el
     correo del calendario de Moni (o el de Edgar).

2. **Abrir el OAuth Playground** con estos dos permisos:
   `https://www.googleapis.com/auth/calendar.events`
   `https://www.googleapis.com/auth/calendar.readonly`

   En ⚙️ marcar *Use your own OAuth credentials* y pegar el client_id y client_secret del
   paso 1. Autorizar, *Exchange authorization code for tokens*.

3. Mandar a Hermes: **client_id**, **client_secret** y **refresh_token**. Yo genero
   `gcal_credenciales.json` con permisos 600 y activo el modo Google.

> `calendar.events` deja crear y ver eventos, pero no borrar el calendario ni entrar al
> correo. Es el permiso mínimo que sirve para agendar.

## Cómo queda el flujo

- `citas.html` pide los horarios → el backend consulta **free/busy** del calendario de Moni
  y descuenta también lo que ella ya tenga apuntado a mano (clases, dentista, lo que sea).
- Al confirmar, se crea un evento `Spa: <servicio> — <cliente>` con la nota y un recordatorio
  a 60 min, y se guarda el id del evento en la base local.
- Correo de aviso a `correo` de `negocio.json`.

## Poner el backend en línea

Sin URL pública, `citas.html` cae a modo WhatsApp. Para activar la agenda real:

```bash
# en la PC Ryzen, con el repo copiado
python3 calendario_google.py 8790                     # backend
cloudflared tunnel --url http://localhost:8790        # URL https pública
```

o instalar `visage-agenda.service` (systemd) y usar un túnel nombrado con dominio fijo.
Después, `python3 nube.py` publica la URL en `agenda_estado.json`.

## Pruebas

```bash
python3 probar_agenda.py     # 14 verificaciones de la lógica de slots, sin red
```
