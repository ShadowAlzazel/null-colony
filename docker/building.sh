#!/bin/sh
# Start one building in this container: hotel, office, exchange, workshop or register.
set -eu
kind="${1:-hotel}"
[ "$#" -gt 0 ] && shift
case "$kind" in
  hotel) exec python serve.py "$@" ;;
  office) exec python office.py "$@" ;;
  exchange) exec python exchange.py "$@" ;;
  workshop) exec python workshop.py "$@" ;;
  register) exec python register.py "$@" ;;
  check) exec python colony.py --check --only "${1:-hotel,office,exchange}" ;;
  *) echo "Which building? hotel, office, exchange, workshop or register (or check)." >&2; exit 2 ;;
esac
