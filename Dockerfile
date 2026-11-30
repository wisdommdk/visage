FROM python:3.12-slim

# TZ y certificados: el aviso por correo va por SMTP con TLS
RUN apt-get update \
 && apt-get install -y --no-install-recommends tzdata ca-certificates \
 && rm -rf /var/lib/apt/lists/* \
 && ln -snf /usr/share/zoneinfo/America/Mexico_City /etc/localtime \
 && echo America/Mexico_City > /etc/timezone

WORKDIR /app

# Sin dependencias externas: el proyecto usa solo la biblioteca estándar.
COPY . /app

# El SQLite y las credenciales de Google viven en el volumen /datos
ENV PUERTO=8790 \
    RESERVAS_BD=/datos/reservas.db \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

RUN mkdir -p /datos && useradd -m -u 10001 visage && chown -R visage:visage /app /datos
USER visage

EXPOSE 8790

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python3 -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8790/',timeout=4).status==200 else 1)"

CMD ["python3", "servidor.py"]
