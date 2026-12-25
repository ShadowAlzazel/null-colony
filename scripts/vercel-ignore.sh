#!/bin/sh
# Vercel's Ignored Build Step: exit 0 skips the build, exit 1 builds.
#
# Vercel builds only the website and the register. A push to prod that changes neither, such as a
# change to a hotel, the office or the docs, does not need a build, and does not pay for one.

# Only prod is ever built (vercel.json also says so).
[ "$VERCEL_GIT_COMMIT_REF" = "prod" ] || exit 0

# The last commit Vercel deployed from this branch. Without it, or if this checkout does not hold it,
# build to be safe.
base="${VERCEL_GIT_PREVIOUS_SHA:-}"
[ -n "$base" ] || exit 1
git cat-file -e "$base^{commit}" 2>/dev/null || exit 1

# What the deployment is made of: the website, the register and everything it imports, and the
# deployment's own settings.
if git diff --quiet "$base" HEAD -- \
    client api vercel.json .vercelignore requirements.txt scripts/vercel-ignore.sh \
    nullcolony/__init__.py nullcolony/data.py nullcolony/listen.py nullcolony/pnp.py nullcolony/relay.py \
    nullcolony/register nullcolony/numen nullcolony/hotel/__init__.py nullcolony/hotel/model.py; then
  echo "Nothing the website or the register is made of changed since $base. Skipping the build."
  exit 0
fi
exit 1
