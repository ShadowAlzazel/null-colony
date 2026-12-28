#!/usr/bin/env bash
# Usage: scripts/check.sh    the tests. The window is built by Vercel, or by: npm run build --prefix client
set -uo pipefail
cd "$(dirname "$0")/.."
if python3 -W ignore::ResourceWarning -m unittest discover -s nullcolony -t . -p "test_*.py"; then echo "RESULT PASS"; else echo "RESULT FAIL (tests)"; exit 1; fi
