FROM krakend:3.0.6

# Flexible Configuration: krakend.tmpl is rendered at startup from settings, templates and partials.
ENV FC_ENABLE=1 \
    FC_TEMPLATES=/etc/krakend/config/templates \
    FC_PARTIALS=/etc/krakend/config/partials \
    APP_ENV=docker

COPY krakend.tmpl start.sh /etc/krakend/
COPY config/templates /etc/krakend/config/templates
COPY config/partials /etc/krakend/config/partials
COPY config/settings /tmp/settings

# KrakenD CE reads one settings folder, so build one per environment: the shared files plus that
# environment's own (config/settings/<env>/). Fail the build if any environment doesn't render and check.
RUN set -e; for dir in /tmp/settings/*/; do \
      env="$(basename "$dir")"; [ "$env" = shared ] && continue; \
      mkdir -p "/etc/krakend/settings/$env"; \
      cp /tmp/settings/shared/*.json "$dir"*.json "/etc/krakend/settings/$env/"; \
      FC_SETTINGS="/etc/krakend/settings/$env" krakend check -t -c /etc/krakend/krakend.tmpl; \
    done; rm -rf /tmp/settings

EXPOSE 8000
ENTRYPOINT ["/etc/krakend/start.sh"]
