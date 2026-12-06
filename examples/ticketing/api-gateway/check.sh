#!/bin/sh
# Render and check the Flexible Configuration for every environment, as the image build does. Needs Docker.
# Each environment is config/settings/shared plus config/settings/<env>; the rendered result is kept in
# .rendered/<env>/krakend.json (git-ignored) for reading.
set -e
cd "$(dirname "$0")"
rm -rf .rendered
for dir in config/settings/*/; do
  env="$(basename "$dir")"
  [ "$env" = shared ] && continue
  mkdir -p ".rendered/$env/settings"
  cp config/settings/shared/*.json "$dir"*.json ".rendered/$env/settings/"
  echo "== $env"
  # Run as the caller, past the image's entrypoint (it drops to its own user), so krakend can write FC_OUT here.
  docker run --rm --user "$(id -u):$(id -g)" --entrypoint krakend -v "$PWD":/etc/krakend \
    -e FC_ENABLE=1 \
    -e FC_SETTINGS="/etc/krakend/.rendered/$env/settings" \
    -e FC_TEMPLATES=/etc/krakend/config/templates \
    -e FC_PARTIALS=/etc/krakend/config/partials \
    -e FC_OUT="/etc/krakend/.rendered/$env/krakend.json" \
    krakend:3.0.6 check -t -c /etc/krakend/krakend.tmpl
done
