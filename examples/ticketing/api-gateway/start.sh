#!/bin/sh
# APP_ENV picks the settings folder the image built for that environment (see Dockerfile).
set -eu
export FC_SETTINGS="/etc/krakend/settings/${APP_ENV:-docker}"
if [ ! -d "$FC_SETTINGS" ]; then
  echo "api-gateway: unknown APP_ENV '${APP_ENV:-}': no $FC_SETTINGS" >&2
  exit 1
fi
exec docker-entrypoint.sh krakend run -c /etc/krakend/krakend.tmpl
