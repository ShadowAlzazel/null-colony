#!/bin/sh
# Start one building in this container: hotel, office, exchange, workshop or register.
set -eu

# Started as root only to give /data to the building's own user: a cloud volume (Fly.io's, for one)
# is mounted owned by root, and files copied in with docker compose cp arrive owned by root. Then the
# building runs unprivileged, as colony, and never as root.
if [ "$(id -u)" = "0" ]; then
  chown -R colony:colony /data
  exec setpriv --reuid=colony --regid=colony --init-groups -- "$0" "$@"
fi

cd /colony
kind="${1:-hotel}"
[ "$#" -gt 0 ] && shift
case "$kind" in
  hotel) exec python serve.py "$@" ;;
  office) exec python office.py "$@" ;;
  exchange) exec python exchange.py "$@" ;;
  workshop) exec python workshop.py "$@" ;;
  register) exec python register.py "$@" ;;
  keep) exec python -m nullcolony.building.keep "$@" ;;
  check) exec python colony.py --check --only "${1:-hotel,office,exchange}" ;;
  *) echo "Which building? hotel, office, exchange, workshop or register (or check, or keep)." >&2; exit 2 ;;
esac
