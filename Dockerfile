# One image for every building: docker run null-colony hotel | office | exchange | workshop | register
#
# The window (client/) is built in a first stage, so the image holds only its built files.
# A building keeps everything it keeps in /data: mount a volume there, one per building.

FROM node:22-slim AS window
WORKDIR /src/client
COPY client/package.json client/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY client/ ./
RUN npm run build

FROM python:3.12-slim
# In a container a building listens on every address inside it (the compose file publishes each port on
# the host's loopback only), counts the host behind its gateway as "this machine" for keeper windows,
# and keeps its files in /data. It reads settings from its environment, or from /data/colony.toml.
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    NULLCOLONY_CONTAINER=1 \
    NULLCOLONY_LISTEN=all \
    NULLCOLONY_DATA=/data \
    NULLCOLONY_CONFIG=/data/colony.toml
WORKDIR /colony
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY colony.py serve.py office.py exchange.py workshop.py register.py ./
COPY nullcolony/ ./nullcolony/
COPY --from=window /src/client/dist ./client/dist
COPY docker/building.sh /usr/local/bin/building
# The entry point starts as root only to give /data to colony (a cloud volume mounts owned by root),
# then runs the building as colony. Nothing runs as root after that.
RUN chmod 0755 /usr/local/bin/building \
    && useradd --system --uid 10001 --home-dir /data colony \
    && mkdir -p /data && chown colony /data
VOLUME /data
ENTRYPOINT ["building"]
CMD ["hotel"]
