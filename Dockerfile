FROM debian:bookworm-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MESHOP_DATA=/data \
    MESHOP_WEB=/app/web \
    MESHOP_BUNDLED_MAPS=/app/maps \
    MESHOP_PMTILES_BIN=/usr/local/bin/pmtiles

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 python3-pip ca-certificates curl mosquitto \
    && rm -rf /var/lib/apt/lists/*

RUN curl -fsSL -o /tmp/pmtiles.tgz \
      https://github.com/protomaps/go-pmtiles/releases/download/v1.31.2/go-pmtiles_1.31.2_Linux_x86_64.tar.gz \
    && tar -xzf /tmp/pmtiles.tgz -C /usr/local/bin pmtiles \
    && chmod +x /usr/local/bin/pmtiles \
    && rm /tmp/pmtiles.tgz

WORKDIR /app
COPY server/requirements.txt /app/server/requirements.txt
RUN pip3 install --no-cache-dir --break-system-packages -r /app/server/requirements.txt

COPY VERSION /app/VERSION
COPY server /app/server
COPY web /app/web
COPY maps/france-light.pmtiles /app/maps/france-light.pmtiles
COPY docker/entrypoint.sh /entrypoint.sh
RUN sed -i 's/\r$//' /entrypoint.sh && chmod +x /entrypoint.sh && mkdir -p /data

VOLUME ["/data"]
EXPOSE 8080 1883

CMD ["/entrypoint.sh"]
