# Visage Naturel en Dokploy

Un solo contenedor `visage-app` sirve la tarjeta, la agenda, el panel y la API.
Vive en la red `dokploy-network`, junto al Traefik de Dokploy.

## Dónde está cada cosa en el servidor

| Qué | Ruta |
|---|---|
| Código servido | `/home/hermes/visage-build` |
| Datos persistentes | `/home/hermes/visage/datos/` |
| Base de reservas | `/home/hermes/visage/datos/reservas.db` |
| Credenciales de Google | `/home/hermes/visage/datos/gcal_credenciales.json` |
| Compose | `/home/hermes/visage-build/docker-compose.yml` |
| Variables (correo) | `/home/hermes/visage-build/.env` (chmod 600) |

## Cómo se actualiza

```bash
# desde la máquina con el código, en /opt/data/visage
tar czf /tmp/visage-ctx.tgz --exclude=_prev --exclude=__pycache__ --exclude='*.db' .
scp -F /opt/data/ssh_config_dokploy /tmp/visage-ctx.tgz dokploy:/tmp/
ssh -F /opt/data/ssh_config_dokploy dokploy "
  tar xzf /tmp/visage-ctx.tgz -C /home/hermes/visage-build --overwrite &&
  cd /home/hermes/visage-build &&
  docker build -t visage-app:1.2 . &&
  docker compose up -d"
```

Solo se reconstruye la imagen cuando cambia el código. Si únicamente cambian
`index.html` o `img/`, basta `docker restart visage-app` (los archivos se copian
dentro de la imagen, así que igual hay que reconstruir).

## Reglas que no se deben romper

- **Corre como `user: "1002:1003"`** (hermes en el VPS). El contenedor no puede
  cambiar de dueño la carpeta `/datos` desde adentro: si se levanta con otro usuario,
  el SQLite falla con `unable to open database file`.
- **Sin `ports:`**: el tráfico entra por Traefik/Dokploy desde `dokploy-network`.
- **El nombre del contenedor es fijo** (`visage-app`): Dokploy enruta por nombre de servicio.
- **Nada de fotos de Mónica** en este árbol. El deploy copia todo el directorio.
- Un dominio nuevo necesita su registro DNS **antes** de pedir el certificado.

## Agregar el dominio

Dos caminos, ambos válidos:

1. **Panel de Dokploy** (100.99.174.104:3000, solo por Tailscale) → proyecto
   Visage Naturel → dominio → contenedor `visage-app`, puerto **8790**, HTTPS activo.
2. **Etiquetas Traefik** en el compose, igual que el sitio de Buen Intercambio:

```yaml
    labels:
      - "traefik.enable=true"
      - "traefik.docker.network=dokploy-network"
      - "traefik.http.routers.visage.entrypoints=websecure"
      - "traefik.http.routers.visage.rule=Host(`visage.wisdommdk.com`)"
      - "traefik.http.routers.visage.tls.certresolver=letsencrypt"
      - "traefik.http.services.visage.loadbalancer.server.port=8790"
```

El proyecto Visage Naturel **no se pudo crear desde la API**: la clave de API que se
insertó en la tabla `apikey` fue rechazada por Dokploy (`Invalid API key`), y las llaves
que genera el panel se guardan con otro esquema. Crearlo desde el panel toma un minuto.
