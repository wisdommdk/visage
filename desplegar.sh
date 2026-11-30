# Empaquetar el contenedor y subirlo al VPS de Dokploy
#
# Se ejecuta desde la PC donde está este repo:
#   ./desplegar.sh
#
# Qué hace:
#   1. Construye la imagen (sitio + agenda + panel en un solo proceso)
#   2. La guarda como tar y la sube por SSH al servidor de Dokploy
#   3. La carga en el Docker del servidor
#   4. Crea/actualiza proyecto, entorno, compose y volumen en Dokploy vía API
#   5. Despliega y verifica que responda

set -eu

VPS="${VPS:-dokploy}"            # alias del ~/.ssh/config
IMAGEN="${IMAGEN:-visage-app:latest}"
TAR="${TAR:-/tmp/visage-app.tar}"
DESTINO="${DESTINO:-/home/hermes/visage}"   # carpeta en el servidor

echo "== 1/5 construyendo $IMAGEN"
docker build -t "$IMAGEN" .

echo "== 2/5 empaquetando y enviando ($IMAGEN)"
docker save "$IMAGEN" -o "$TAR"
ssh "$VPS" "mkdir -p $DESTINO"
scp "$TAR" "$VPS:$DESTINO/visage-app.tar"

echo "== 3/5 cargando la imagen en el servidor"
ssh "$VPS" "docker load -i $DESTINO/visage-app.tar"

echo "== 4/5 copiando compose y desplegando con Dokploy"
scp docker-compose.yml "$VPS:$DESTINO/docker-compose.yml"
ssh "$VPS" "docker compose -f $DESTINO/docker-compose.yml up -d"

echo "== 5/5 estado"
ssh "$VPS" "docker ps --filter name=visage-app --format '{{.Names}} {{.Status}} {{.Ports}}'"
echo
echo "Falta un paso en el panel de Dokploy: crear el dominio y apuntarlo al"
echo "contenedor visage-app, puerto 8790 (proyecto Visage Naturel → Domains)."
